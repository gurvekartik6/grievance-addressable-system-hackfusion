"""Explicitly approved public summaries; no personal or case identifiers leave this service."""

from uuid import UUID, uuid4, uuid5, NAMESPACE_URL
import re
import base64
import binascii
from datetime import datetime, timedelta
from sqlalchemy import select, func, or_, text, exists
from sqlalchemy.dialects.postgresql import insert
from backend.app.services.public_summary_embeddings import embed_public_text, embed_public_texts, MODEL_NAME
from backend.app.models.registry import (
    Grievance,
    GrievanceCategory,
    GrievanceRelation,
    Department,
    IdempotencyRecord,
    Notification,
    User,
    Citizen,
    OutboxEvent,
    GrievanceDepartment,
    CommunitySupport,
    EvidenceRecord,
)
from backend.app.services.incident_coordination import (
    eligible,
    compatible,
    OPEN_STATES,
    MAX_MEMBERS,
)
from backend.app.services.worker_isolation import case_filter
from backend.app.services.governance import context
from backend.app.services.civic_access import (
    citizen,
    reviewer,
    audit,
    serialize,
    now,
    fail,
    active_citizen,
    active_citizen_ids,
    ordinary,
)
from backend.app.core.rate_limits import take_quota
from hashlib import sha256
from math import radians, sin, cos, asin, sqrt, isfinite
from backend.app.agents.locality_catalog import locality_key, match_locality
from backend.app.agents.active_history import history_rows

PUBLIC = "civic:community_incident"
CONSENT = "civic:community_public_consent:"
SUB = "civic:community_subscription:"
VERIFY = "civic:community_public_verification:"
PUBLIC_VERIFICATION_TRANSITIONS = {
    "pending": {"reviewed", "needs_more_evidence", "not_verified"},
    "reviewed": {"verified", "needs_more_evidence", "not_verified"},
    "needs_more_evidence": {"reviewed", "verified", "not_verified"},
    "not_verified": {"reviewed"},
    "verified": {"reviewed", "needs_more_evidence"},
}

def public_verification_transition_allowed(current, target):
    return target == current or target in PUBLIC_VERIFICATION_TRANSITIONS.get(current, set())
MAX_SUBSCRIBERS = 200
UPDATE_EVENTS = frozenset(
    {
        "execution.order_created",
        "execution.order_updated",
        "execution.started",
        "lifecycle.resolved",
        "lifecycle.closed",
        "lifecycle.reopened",
        "jurisdiction.transferred",
    }
)


async def group(db, root, c):
    if not eligible(root, c) or root.status not in OPEN_STATES or not root.citizen_id:
        return False
    rows = (
        await db.scalars(
            select(Grievance)
            .join(GrievanceRelation, GrievanceRelation.source_grievance_id == Grievance.id)
            .where(
                case_filter(),
                GrievanceRelation.target_grievance_id == root.id,
                GrievanceRelation.relation_type == "related_incident",
                GrievanceRelation.confirmation_status == "confirmed",
                Grievance.category_id == root.category_id,
            )
            .limit(MAX_MEMBERS)
        )
    ).all()
    # At least three different citizen records; multiple complaints by one person are insufficient.
    ids_by_case = {
        root.id: root.citizen_id,
        **{g.id: g.citizen_id for g in rows if g.citizen_id and compatible(g, root, c)},
    }
    routed = set(
        (
            await db.scalars(
                select(GrievanceDepartment.grievance_id).where(
                    GrievanceDepartment.grievance_id.in_(ids_by_case),
                    GrievanceDepartment.department_id == c.responsible_department_id,
                    GrievanceDepartment.involvement_type == "primary",
                )
            )
        ).all()
    )
    if root.id not in routed:
        return False
    ids = {uid for gid, uid in ids_by_case.items() if gid in routed}
    if len(ids) < 3:
        return False
    # Count distinct eligible accounts, even when a citizen has several grants.
    eligible_users = (
        active_citizen_ids()
        .join(Citizen, Citizen.user_id == User.id)
        .where(Citizen.id.in_(ids))
        .distinct()
        .limit(3)
    )
    return len((await db.scalars(eligible_users)).all()) == 3


async def set_public_consent(db, gid, actor, enabled, include_photos=False):
    citizen(actor)
    await take_quota(str(actor.user_id), "community_public_consent", 10)
    async with db.begin():
        g, c, _ = await context(db, gid)
        if not eligible(g, c):
            fail(409, "This grievance is not eligible for public sharing")
        owner = await db.scalar(select(Citizen.user_id).where(Citizen.id == g.citizen_id))
        if owner != actor.user_id:
            fail(404, "Grievance unavailable")
        scope = CONSENT + str(gid)
        row = await db.scalar(
            select(IdempotencyRecord)
            .where(IdempotencyRecord.scope == scope, IdempotencyRecord.resource_id == actor.user_id)
            .with_for_update()
        )
        if enabled:
            snapshot = {"consented_at": now().isoformat(), "consent_version": 2, "photos_consent": bool(include_photos)}
            if row:
                row.status = "consented"
                row.response_snapshot = snapshot
            else:
                db.add(
                    IdempotencyRecord(
                        scope=scope,
                        idempotency_key=str(gid),
                        request_hash=sha256(
                            (str(gid) + ":community-publication-v1").encode()
                        ).hexdigest(),
                        resource_type="grievance",
                        resource_id=actor.user_id,
                        status="consented",
                        response_snapshot=snapshot,
                    )
                )
            audit(db, actor, "community.public_consent_granted", "grievance", gid)
            return {"consented": True, "publication_status": "not_published"}
        if row:
            row.status = "withdrawn"
            row.response_snapshot = {"withdrawn_at": now().isoformat()}
        publication = await db.scalar(
            select(IdempotencyRecord)
            .where(IdempotencyRecord.scope == PUBLIC, IdempotencyRecord.idempotency_key == str(gid))
            .with_for_update()
        )
        if publication and publication.status == "published":
            publication.status = "withdrawn"
            await db.execute(text("UPDATE public_grievance_search_documents SET publication_status='withdrawn', withdrawn_at=now(), summary_embedding=NULL, embedding_model=NULL, updated_at=now() WHERE grievance_id=:gid"), {"gid": gid})
            # Consent withdrawal invalidates the public post and informs active subscribers.
            subscribers = (
                await db.scalars(
                    select(IdempotencyRecord)
                    .where(
                        IdempotencyRecord.scope == SUB + str(publication.id),
                        IdempotencyRecord.status == "subscribed",
                    )
                    .limit(MAX_SUBSCRIBERS)
                )
            ).all()
            for subscriber in subscribers:
                if subscriber.resource_id and await active_citizen(db, subscriber.resource_id):
                    db.add(Notification(
                        recipient_user_id=subscriber.resource_id,
                        channel="in_app",
                        template_key="community.incident_unavailable",
                        status="pending",
                        payload={},
                    ))
        audit(db, actor, "community.public_consent_withdrawn", "grievance", gid)
        return {
            "consented": False,
            "publication_status": "withdrawn" if publication else "not_published",
        }


async def consent_list(db, actor):
    citizen(actor)
    rows = (
        await db.scalars(
            select(Grievance)
            .join(Citizen, Citizen.id == Grievance.citizen_id)
            .where(Citizen.user_id == actor.user_id, case_filter())
            .order_by(Grievance.submitted_at.desc())
            .limit(50)
        )
    ).all()
    result = []
    for g in rows:
        c = await db.get(GrievanceCategory, g.category_id)
        consent = await db.scalar(
            select(IdempotencyRecord)
            .where(
                IdempotencyRecord.scope == CONSENT + str(g.id),
                IdempotencyRecord.resource_id == actor.user_id,
                IdempotencyRecord.status == "consented",
            )
            .limit(1)
        )
        publication = await db.scalar(
            select(IdempotencyRecord.status)
            .where(
                IdempotencyRecord.scope == PUBLIC, IdempotencyRecord.idempotency_key == str(g.id)
            )
            .limit(1)
        )
        result.append(
            {
                "grievance_id": str(g.id),
                "tracking_reference": g.public_reference,
                "status": g.status,
                "eligible": bool(c and eligible(g, c)),
                "consented": bool(consent),
                "photos_consented": bool(consent and isinstance(consent.response_snapshot, dict) and consent.response_snapshot.get("photos_consent") is True),
                "publication_status": publication or "not_published",
            }
        )
    return result


def _distance_km(latitude_a, longitude_a, latitude_b, longitude_b):
    values = (latitude_a, longitude_a, latitude_b, longitude_b)
    if not all(isinstance(value, (int, float)) and isfinite(float(value)) for value in values):
        return None
    if not (-90 <= latitude_a <= 90 and -180 <= longitude_a <= 180 and -90 <= latitude_b <= 90 and -180 <= longitude_b <= 180):
        return None
    lat1, lat2 = radians(latitude_a), radians(latitude_b)
    dlat, dlon = radians(latitude_b - latitude_a), radians(longitude_b - longitude_a)
    value = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 6371.0088 * 2 * asin(sqrt(min(1.0, max(0.0, value))))


async def public_listing(db, offset, locality=None, sort="recent", status="all", latitude=None, longitude=None, radius_km=5):
    query = select(IdempotencyRecord).join(
        Grievance, Grievance.id == IdempotencyRecord.resource_id
    ).where(
        IdempotencyRecord.scope == PUBLIC,
        IdempotencyRecord.status == "published",
        IdempotencyRecord.expires_at > now(),
        case_filter(),
    )
    if locality:
        digest = sha256(locality_key(locality).encode()).hexdigest()
        term = "%" + locality.strip().replace("%", "\\%").replace("_", "\\_") + "%"
        query = query.where(or_(
            IdempotencyRecord.response_snapshot["locality_digest"].astext == digest,
            IdempotencyRecord.response_snapshot["area"].astext.ilike(term, escape="\\"),
            Grievance.locality_code.ilike(term, escape="\\"),
        ))
    nearby = None
    if latitude is not None and longitude is not None:
        lat_sql = "CASE WHEN COALESCE(Grievance.location_data->>'latitude','') ~ '^-?[0-9]+(\\.[0-9]+)?    if sort == "supported":
        supporters = select(func.count()).select_from(CommunitySupport).where(
            CommunitySupport.grievance_id == Grievance.id,
            CommunitySupport.status == "supported",
        ).correlate(Grievance).scalar_subquery()
        query = query.order_by(supporters.desc(), Grievance.created_at.desc(), IdempotencyRecord.id)
    else:
        query = query.order_by(Grievance.created_at.desc(), IdempotencyRecord.id)
    rows = (await db.scalars(query.offset(offset).limit(31))).all()
    result = []
    for row in rows[:30]:
        view = await projection(db, row, nearby=nearby)
        if view:
            result.append(view)
    return {"incidents": result, "has_more": len(rows) > 30}
 THEN (Grievance.location_data->>'latitude')::double precision END"
        lon_sql = "CASE WHEN COALESCE(Grievance.location_data->>'longitude','') ~ '^-?[0-9]+(\\.[0-9]+)?    if sort == "supported":
        supporters = select(func.count()).select_from(CommunitySupport).where(
            CommunitySupport.grievance_id == Grievance.id,
            CommunitySupport.status == "supported",
        ).correlate(Grievance).scalar_subquery()
        query = query.order_by(supporters.desc(), Grievance.created_at.desc(), IdempotencyRecord.id)
    else:
        query = query.order_by(Grievance.created_at.desc(), IdempotencyRecord.id)
    rows = (await db.scalars(query.offset(offset).limit(31))).all()
    result = []
    for row in rows[:30]:
        view = await projection(db, row, nearby=nearby)
        if view:
            result.append(view)
    return {"incidents": result, "has_more": len(rows) > 30}
 THEN (Grievance.location_data->>'longitude')::double precision END"
        distance_sql = f\"\"\"
            {lat_sql} IS NOT NULL AND {lon_sql} IS NOT NULL AND
            (6371.0088 * 2 * asin(sqrt(least(1.0, greatest(0.0,
                power(sin(radians(({lat_sql} - :near_latitude) / 2.0)), 2) +
                cos(radians(:near_latitude)) * cos(radians({lat_sql})) *
                power(sin(radians(({lon_sql} - :near_longitude) / 2.0)), 2)
            ))))) <= :radius_km
        \"\"\"
        query = query.where(Grievance.location_precision == "point", text(distance_sql)).params(
            near_latitude=latitude, near_longitude=longitude, radius_km=radius_km
        )
        nearby = (latitude, longitude)
    if status == "resolved":
        query = query.where(Grievance.status == "resolved")
    if sort == "supported":
        supporters = select(func.count()).select_from(CommunitySupport).where(
            CommunitySupport.grievance_id == Grievance.id,
            CommunitySupport.status == "supported",
        ).correlate(Grievance).scalar_subquery()
        query = query.order_by(supporters.desc(), Grievance.created_at.desc(), IdempotencyRecord.id)
    else:
        query = query.order_by(Grievance.created_at.desc(), IdempotencyRecord.id)
    rows = (await db.scalars(query.offset(offset).limit(31))).all()
    result = []
    for row in rows[:30]:
        view = await projection(db, row, nearby=nearby)
        if view:
            result.append(view)
    return {"incidents": result, "has_more": len(rows) > 30}


async def _public_verification(db, public_id):
    return await db.scalar(select(IdempotencyRecord).where(
        IdempotencyRecord.scope == VERIFY + str(public_id),
        IdempotencyRecord.idempotency_key == str(public_id),
    ))


async def _verified_public_photos(db, grievance_id):
    rows = (await db.scalars(select(EvidenceRecord).where(
        EvidenceRecord.subject_type == "grievance", EvidenceRecord.subject_id == grievance_id,
        EvidenceRecord.evidence_type.in_(["citizen_photo", "resolution_photo"]),
        EvidenceRecord.verification_status == "verified",
    ).order_by(EvidenceRecord.created_at, EvidenceRecord.id).limit(3))).all()
    photos = []
    for evidence in rows:
        provenance = evidence.provenance if isinstance(evidence.provenance, dict) else {}
        encoded = provenance.get("image_base64")
        if not isinstance(encoded, str) or len(encoded) > 200000:
            continue
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            continue
        if not evidence.content_hash or sha256(raw).hexdigest() != evidence.content_hash:
            continue
        phase = provenance.get("phase") if evidence.evidence_type == "resolution_photo" else "reported"
        if phase not in ("before", "after", "reported"):
            phase = "reported"
        photos.append({"data_url": "data:image/jpeg;base64," + encoded, "phase": phase})
    return photos


async def projection(db, row, nearby=None):
    if (
        row.status != "published"
        or not row.resource_id
        or not row.expires_at
        or row.expires_at <= now()
    ):
        return None
    root = await db.scalar(select(Grievance).where(Grievance.id == row.resource_id, case_filter()))
    if not root:
        return None
    c = await db.get(GrievanceCategory, root.category_id)
    owner = await db.scalar(select(Citizen.user_id).where(Citizen.id == root.citizen_id))
    consent = (
        await db.scalar(
            select(IdempotencyRecord.id)
            .where(
                IdempotencyRecord.scope == CONSENT + str(root.id),
                IdempotencyRecord.resource_id == owner,
                IdempotencyRecord.status == "consented",
            )
            .limit(1)
        )
        if owner
        else None
    )
    if not consent:
        return None
    if not c or not eligible(root, c) or not ordinary(root, c):
        return None
    d = await db.get(Department, c.responsible_department_id)
    if not d or not d.is_active:
        return None
    snapshot = row.response_snapshot
    if (
        not isinstance(snapshot, dict)
        or snapshot.get("category_id") != str(c.id)
        or snapshot.get("department_id") != str(d.id)
    ):
        return None
    # Category and department directory names only. Never expose raw locality, coordinates,
    # complaint text, member counts, reference numbers or root IDs.
    area = (
        snapshot.get("area")
        if snapshot.get("locality_digest")
        == sha256(locality_key(root.locality_code).encode()).hexdigest()
        else None
    )
    verification = await _public_verification(db, row.id)
    issue_status = verification.status if verification and verification.status in {"reviewed", "verified", "needs_more_evidence", "not_verified"} else "pending"
    consent_row = await db.scalar(select(IdempotencyRecord).where(
        IdempotencyRecord.scope == CONSENT + str(root.id),
        IdempotencyRecord.resource_id == owner,
        IdempotencyRecord.status == "consented",
    ))
    photos_consent = bool(consent_row and isinstance(consent_row.response_snapshot, dict)
        and consent_row.response_snapshot.get("photos_consent") is True)
    photos = await _verified_public_photos(db, root.id) if photos_consent else []
    public_status = "resolved" if root.status == "resolved" else (
        "in_progress" if root.status in {"assigned", "in_progress", "work_order_created", "execution"} else "open")
    approved_summary = await db.scalar(text("SELECT approved_summary FROM public_grievance_search_documents WHERE grievance_id=:gid AND public_id=:pid AND publication_status='published' LIMIT 1"), {"gid": root.id, "pid": row.id})
    support_count = await db.scalar(
        select(func.count())
        .select_from(CommunitySupport)
        .where(CommunitySupport.grievance_id == root.id, CommunitySupport.status == "supported")
    )
    result = {
        "id": str(row.id),
        "category": c.name,
        "department": d.name,
        "area": area if isinstance(area, str) and len(area) <= 100 else None,
        "status": public_status,
        "published_at": row.updated_at,
        "reported_at": root.created_at,
        "support_count": int(support_count or 0),
        "verification_status": issue_status,
        "summary": approved_summary if isinstance(approved_summary, str) and approved_summary.strip() else f"A public {c.name} issue has been reported.",
        "photos": photos,
    }
    if nearby:
        location = root.location_data if isinstance(root.location_data, dict) else {}
        distance = _distance_km(nearby[0], nearby[1], location.get("latitude"), location.get("longitude"))
        if distance is not None:
            result["distance_km"] = round(distance, 1)
    return result


async def publish(db, gid, actor, enabled, public_summary=None):
    await take_quota(str(actor.user_id), "community_publish", 8)
    async with db.begin():
        g, c, d = await context(db, gid)
        reviewer(actor, d)
        if enabled and (not eligible(g, c) or not ordinary(g, c)):
            fail(409, "This grievance is not eligible for public community publication")
        row = await db.scalar(
            select(IdempotencyRecord)
            .where(IdempotencyRecord.scope == PUBLIC, IdempotencyRecord.idempotency_key == str(gid))
            .with_for_update()
        )
        if not enabled:
            if row and row.status == "published":
                row.status = "withdrawn"
                await db.execute(text("UPDATE public_grievance_search_documents SET publication_status='withdrawn', withdrawn_at=now(), summary_embedding=NULL, updated_at=now() WHERE grievance_id=:gid"), {"gid": gid})
                audit(db, actor, "community.withdrawn", "grievance", gid)
                subs = (
                    await db.scalars(
                        select(IdempotencyRecord)
                        .where(
                            IdempotencyRecord.scope == SUB + str(row.id),
                            IdempotencyRecord.status == "subscribed",
                        )
                        .limit(MAX_SUBSCRIBERS)
                    )
                ).all()
                for sub in subs:
                    if sub.resource_id and await active_citizen(db, sub.resource_id):
                        db.add(
                            Notification(
                                recipient_user_id=sub.resource_id,
                                channel="in_app",
                                template_key="community.incident_unavailable",
                                status="pending",
                                payload={},
                            )
                        )
            return {"status": "withdrawn"}
        owner = await db.scalar(select(Citizen.user_id).where(Citizen.id == g.citizen_id))
        consent = (
            await db.scalar(
                select(IdempotencyRecord.id)
                .where(
                    IdempotencyRecord.scope == CONSENT + str(gid),
                    IdempotencyRecord.resource_id == owner,
                    IdempotencyRecord.status == "consented",
                )
                .limit(1)
            )
            if owner
            else None
        )
        if not consent:
            fail(409, "Citizen public-sharing consent is required")
        dep = await db.get(Department, d)
        if not dep or not dep.is_active:
            fail(409, "Department unavailable")
        # Refresh a publication only by an explicit reviewer action.
        snapshot = {
            "category_id": str(c.id),
            "department_id": str(d),
            "locality_digest": sha256(locality_key(g.locality_code).encode()).hexdigest(),
        }
        # Only a broad taluka from an exact dataset match may be displayed, not raw reported locality.
        if c.source_category_id:
            match = match_locality(g.locality_code, await history_rows(db, c.source_category_id))
            area = match.get("taluka")
            if (
                match.get("status") == "exact_dataset_match"
                and isinstance(area, str)
                and 0 < len(area) <= 100
            ):
                snapshot["area"] = area
        if row:
            row.status = "published"
            row.response_snapshot = snapshot
            row.expires_at = now() + timedelta(days=7)
        else:
            row = IdempotencyRecord(
                id=uuid4(),
                scope=PUBLIC,
                idempotency_key=str(gid),
                request_hash=sha256(str(gid).encode()).hexdigest(),
                resource_type="grievance",
                resource_id=gid,
                status="published",
                response_snapshot=snapshot,
                expires_at=now() + timedelta(days=7),
            )
            db.add(row)
        # Index only the approved public projection. Never copy private title,
        # description, identity, exact address, or coordinates into this table.
        public_area = snapshot.get("area")
        if not isinstance(public_area, str) or not public_area.strip():
            public_area = "District level"
        safe_summary = (public_summary or f"Municipal {c.name} issue reported in {public_area}").strip()
        if len(safe_summary) < 20 or len(safe_summary) > 600:
            fail(422, "A privacy-safe public summary between 20 and 600 characters is required")
        # Keep publication independent of model downloads and CPU inference.
        # The duplicate-check endpoint lazily backfills embeddings later.
        await db.execute(text("""
            INSERT INTO public_grievance_search_documents
              (id,grievance_id,public_id,category,locality,approved_summary,publication_status,reviewed_at,summary_embedding,embedding_model,summary_reviewed_by,created_at,updated_at)
            VALUES (gen_random_uuid(),:gid,:pid,:category,:locality,:summary,'published',now(),NULL,NULL,:reviewer,now(),now())
            ON CONFLICT (grievance_id) DO UPDATE SET public_id=EXCLUDED.public_id,category=EXCLUDED.category,locality=EXCLUDED.locality,approved_summary=EXCLUDED.approved_summary,publication_status='published',reviewed_at=now(),withdrawn_at=NULL,summary_embedding=NULL,embedding_model=NULL,summary_reviewed_by=EXCLUDED.summary_reviewed_by,updated_at=now()
        """), {"gid":gid,"pid":row.id,"category":c.name[:120],"locality":public_area[:160],"summary":safe_summary,"reviewer":actor.user_id})
        audit(db, actor, "community.published", "grievance", gid, after={"public_id": str(row.id)})
        return {"status": "published", "id": str(row.id)}


def _duplicate_tokens(value):
    """Unicode-aware tokens; works with Devanagari, Latin and mixed-script text."""
    return {token for token in re.findall(r"[^\W_]+", (value or "").casefold(), flags=re.UNICODE) if len(token) > 1}


def _lexical_similarity(left, right):
    left_tokens, right_tokens = _duplicate_tokens(left), _duplicate_tokens(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


async def possible_duplicates(db, actor, description, locality, category):
    """Hybrid-rank department-approved summaries with embeddings and Unicode lexical overlap."""
    citizen(actor)
    if not await active_citizen(db, actor.user_id): fail(403, "Active citizen account required")
    area = " ".join(locality.casefold().split())
    rows = (await db.execute(text("SELECT grievance_id,public_id,category,locality,approved_summary,summary_embedding,embedding_model FROM public_grievance_search_documents WHERE publication_status='published' AND lower(category)=lower(:category) AND (lower(:area)=lower(locality) OR lower(:area) LIKE '%'||lower(locality)||'%' OR lower(locality) LIKE '%'||lower(:area)||'%') ORDER BY reviewed_at DESC LIMIT 100"), {"category":category,"area":area})).mappings().all()
    if not rows: return {"matches":[],"matching_basis":"multilingual_embedding_plus_lexical_category_locality","semantic_search":True}
    try:
        query_vector=await embed_public_text(description)
        pending=[row for row in rows if (not isinstance(row["summary_embedding"],list) or row["embedding_model"] != MODEL_NAME) and isinstance(row["approved_summary"],str) and row["approved_summary"].strip()]
        generated=await embed_public_texts([row["approved_summary"] for row in pending]) if pending else []
        generated_by_public_id={}
        for row,vector in zip(pending,generated):
            generated_by_public_id[str(row["public_id"])]=vector
            await db.execute(text("UPDATE public_grievance_search_documents SET summary_embedding=CAST(:embedding AS jsonb),embedding_model=:model,updated_at=now() WHERE grievance_id=:gid AND public_id=:pid AND publication_status='published' AND (summary_embedding IS NULL OR embedding_model IS DISTINCT FROM :model)"), {"embedding":__import__("json").dumps(vector),"model":MODEL_NAME,"gid":row["grievance_id"],"pid":row["public_id"]})
    except Exception:
        return {"matches":[],"matching_basis":"multilingual_embedding_plus_lexical_category_locality","semantic_search":False,"note":"Public summary matching is temporarily unavailable. You can still submit your complaint."}
    ranked=[]
    for row in rows:
        vector=row["summary_embedding"] if isinstance(row["summary_embedding"],list) and row["embedding_model"] == MODEL_NAME else generated_by_public_id.get(str(row["public_id"]))
        if isinstance(vector,list) and len(vector)==len(query_vector):
            embedding_score=max(0.0,min(1.0,sum(float(a)*float(b) for a,b in zip(query_vector,vector))))
            lexical_score=_lexical_similarity(description,row["approved_summary"])
            combined_score=(0.75*embedding_score)+(0.25*lexical_score)
            if combined_score>=0.55:
                ranked.append((combined_score,embedding_score,lexical_score,row))
    ranked.sort(key=lambda item:(item[0],item[1],item[2]),reverse=True)
    return {"matches":[{"public_id":str(row['public_id']),"category":row['category'],"locality":row['locality'],"summary":row['approved_summary'],"similarity":round(score,3),"embedding_similarity":round(embedding,3),"lexical_similarity":round(lexical,3),"match_type":"strong_possible_match" if score>=0.78 else "possible_related_grievance"} for score,embedding,lexical,row in ranked[:5]],"matching_basis":"multilingual_embedding_plus_lexical_category_locality","semantic_search":True,"note":"Possible matches only. Private, sensitive, unapproved and withdrawn grievances are excluded."}


async def listing(db, actor, offset):
    citizen(actor)
    if not await active_citizen(db, actor.user_id):
        fail(403)
    rows = (
        await db.scalars(
            select(IdempotencyRecord)
            .where(
                IdempotencyRecord.scope == PUBLIC,
                IdempotencyRecord.status == "published",
                IdempotencyRecord.expires_at > now(),
            )
            .order_by(IdempotencyRecord.created_at.desc(), IdempotencyRecord.id)
            .offset(offset)
            .limit(30)
        )
    ).all()
    scopes = [SUB + str(row.id) for row in rows]
    owned = (
        (
            await db.scalars(
                select(IdempotencyRecord).where(
                    IdempotencyRecord.scope.in_(scopes),
                    IdempotencyRecord.idempotency_key == str(actor.user_id),
                    IdempotencyRecord.resource_id == actor.user_id,
                )
            )
        ).all()
        if scopes
        else []
    )
    by_scope = {item.scope: item for item in owned}
    result = []
    for row in rows:
        view = await projection(db, row)
        if not view:
            continue
        sub = by_scope.get(SUB + str(row.id))
        view["subscribed"] = bool(sub and sub.status == "subscribed")
        view["affected"] = bool(
            sub
            and sub.status == "subscribed"
            and isinstance(sub.response_snapshot, dict)
            and sub.response_snapshot.get("affected") is True
        )
        view["supported"] = bool(
            await db.scalar(
                select(CommunitySupport.id)
                .where(
                    CommunitySupport.grievance_id == row.resource_id,
                    CommunitySupport.citizen_user_id == actor.user_id,
                    CommunitySupport.status == "supported",
                )
                .limit(1)
            )
        )
        result.append(view)
    # Users can unsubscribe even when a public summary is no longer visible.
    subs = (
        await db.scalars(
            select(IdempotencyRecord)
            .where(
                IdempotencyRecord.scope.like(SUB + "%"),
                IdempotencyRecord.resource_id == actor.user_id,
                IdempotencyRecord.status == "subscribed",
            )
            .limit(30)
        )
    ).all()
    return {
        "incidents": result,
        "has_more": len(rows) == 30,
        "subscriptions": [{"id": x.scope.removeprefix(SUB)} for x in subs],
    }


async def subscribe(db, pid, actor, enabled, affected):
    citizen(actor)
    await take_quota(str(actor.user_id), "community_subscription", 15)
    async with db.begin():
        if not await active_citizen(db, actor.user_id):
            fail(403)
        await serialize(db, "community-subscriber:" + str(actor.user_id))
        row = await db.scalar(
            select(IdempotencyRecord)
            .where(IdempotencyRecord.scope == PUBLIC, IdempotencyRecord.id == pid)
            .with_for_update()
        )
        scope = SUB + str(pid)
        sub = await db.scalar(
            select(IdempotencyRecord)
            .where(
                IdempotencyRecord.scope == scope,
                IdempotencyRecord.idempotency_key == str(actor.user_id),
            )
            .with_for_update()
        )
        if not enabled:
            if sub:
                sub.status = "unsubscribed"
                sub.response_snapshot = {}
            return {"status": "unsubscribed"}
        if not row or not await projection(db, row):
            fail(404)
        if not sub or sub.status != "subscribed":
            count = await db.scalar(
                select(func.count())
                .select_from(IdempotencyRecord)
                .where(IdempotencyRecord.scope == scope, IdempotencyRecord.status == "subscribed")
            )
            own = await db.scalar(
                select(func.count())
                .select_from(IdempotencyRecord)
                .where(
                    IdempotencyRecord.scope.like(SUB + "%"),
                    IdempotencyRecord.resource_id == actor.user_id,
                    IdempotencyRecord.status == "subscribed",
                )
            )
            if count >= MAX_SUBSCRIBERS or own >= 30:
                fail(409, "Subscription limit reached")
        previous = sub.response_snapshot if sub and isinstance(sub.response_snapshot, dict) else {}
        since = previous.get("subscribed_at") if sub and sub.status == "subscribed" else None
        snapshot = {"affected": affected, "subscribed_at": since or now().isoformat()}
        if sub:
            sub.status = "subscribed"
            sub.response_snapshot = snapshot
        else:
            db.add(
                IdempotencyRecord(
                    scope=scope,
                    idempotency_key=str(actor.user_id),
                    resource_type="user",
                    resource_id=actor.user_id,
                    request_hash=sha256(str(pid).encode()).hexdigest(),
                    status="subscribed",
                    response_snapshot=snapshot,
                )
            )
        return {"status": "subscribed"}


async def notify_subscribers(db, event):
    # Only real recorded events, no external deliveries. Recheck eligibility before fan-out.
    if event.event_type not in UPDATE_EVENTS:
        return
    # Root before publication, consistent with publish/transfer lock order.
    root = await db.scalar(
        select(Grievance.id)
        .where(Grievance.id == event.aggregate_id, case_filter())
        .with_for_update()
    )
    if not root:
        return
    row = await db.scalar(
        select(IdempotencyRecord)
        .where(
            IdempotencyRecord.scope == PUBLIC,
            IdempotencyRecord.resource_id == event.aggregate_id,
            IdempotencyRecord.status == "published",
        )
        .with_for_update()
    )
    if not row:
        return
    visible = await projection(db, row)
    # Withdraw automatically if the group is no longer eligible. Generic notification
    # contains no category, grievance status, identifier or explanation of protection changes.
    if not visible:
        row.status = "withdrawn"
    scope = SUB + str(row.id)
    subscribers = (
        await db.scalars(
            select(IdempotencyRecord)
            .where(
                IdempotencyRecord.scope == scope,
                IdempotencyRecord.status == "subscribed",
                IdempotencyRecord.created_at <= event.created_at,
            )
            .limit(MAX_SUBSCRIBERS)
        )
    ).all()
    for sub in subscribers:
        if not sub.resource_id or not await active_citizen(db, sub.resource_id):
            continue
        data = sub.response_snapshot if isinstance(sub.response_snapshot, dict) else {}
        try:
            since = (
                datetime.fromisoformat(data["subscribed_at"])
                if data.get("subscribed_at")
                else sub.created_at
            )
        except (ValueError, TypeError):
            continue
        if not since or since.tzinfo is None or not event.created_at or event.created_at < since:
            continue
        nid = uuid5(NAMESPACE_URL, f"community:{event.id}:{sub.resource_id}")
        await db.execute(
            insert(Notification)
            .values(
                id=nid,
                recipient_user_id=sub.resource_id,
                channel="in_app",
                template_key="community.incident_updated"
                if visible
                else "community.incident_unavailable",
                status="pending",
                payload={},
            )
            .on_conflict_do_nothing(index_elements=["id"])
        )


async def publication_status(db, gid, actor):
    async with db.begin():
        g, c, d = await context(db, gid)
        reviewer(actor, d)
        if not eligible(g, c):
            return {"status": "unavailable", "eligible": False, "subscribers": 0, "affected": 0}
        # Publication eligibility is intentionally independent of incident grouping.
        # A single citizen's consent plus department approval is sufficient to publish;
        # the three-distinct-citizen threshold remains exclusive to group().
        allowed = ordinary(g, c)
        row = await db.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.scope == PUBLIC, IdempotencyRecord.resource_id == gid
            )
        )
        if not row:
            return {"status": "not_published", "eligible": allowed, "subscribers": 0, "affected": 0}
        visible = await projection(db, row)
        query = (
            select(func.count())
            .select_from(IdempotencyRecord)
            .where(
                IdempotencyRecord.scope == SUB + str(row.id),
                IdempotencyRecord.status == "subscribed",
            )
        )
        total = await db.scalar(query)
        affected = await db.scalar(
            query.where(IdempotencyRecord.response_snapshot["affected"].astext == "true")
        )
        return {
            "status": "published"
            if visible
            else "withdrawn"
            if row.status == "withdrawn"
            else "unavailable",
            "eligible": allowed,
            "subscribers": int(total or 0),
            "affected": int(affected or 0),
        }


async def enqueue_update(db, event):
    if event.event_type not in UPDATE_EVENTS:
        return
    exists = await db.scalar(
        select(IdempotencyRecord.id)
        .where(
            IdempotencyRecord.scope == PUBLIC,
            IdempotencyRecord.resource_id == event.aggregate_id,
            IdempotencyRecord.status == "published",
        )
        .limit(1)
    )
    if not exists:
        return
    uid = uuid5(NAMESPACE_URL, "community-update:" + str(event.id))
    await db.execute(
        insert(OutboxEvent)
        .values(
            id=uid,
            aggregate_type="grievance",
            aggregate_id=event.aggregate_id,
            event_type="community.update",
            payload={"source_event_id": str(event.id)},
            status="pending",
        )
        .on_conflict_do_nothing(index_elements=["id"])
    )


async def dispatch_update(db, event):
    data = event.payload if isinstance(event.payload, dict) else {}
    try:
        source_id = UUID(data["source_event_id"])
    except (KeyError, ValueError, TypeError, AttributeError):
        raise ValueError("Invalid community event") from None
    source = await db.get(OutboxEvent, source_id)
    if (
        not source
        or source.aggregate_type != "grievance"
        or source.aggregate_id != event.aggregate_id
        or source.event_type not in UPDATE_EVENTS
        or source.status != "published"
    ):
        raise ValueError("Invalid community event")
    await notify_subscribers(db, source)


async def public_publication_queue(db, actor):
    """Return consented, eligible, unpublished grievances with bounded SQL work.

    The previous implementation loaded hundreds of cases and performed several
    sequential queries per case. This version joins the required records and uses
    correlated EXISTS checks for consent/publication, avoiding N+1 database calls.
    """
    consent_exists = exists(select(IdempotencyRecord.id).where(
        IdempotencyRecord.scope == CONSENT + func.cast(Grievance.id, IdempotencyRecord.idempotency_key.type),
        IdempotencyRecord.resource_id == Citizen.user_id,
        IdempotencyRecord.status == "consented",
    ))
    already_published = exists(select(IdempotencyRecord.id).where(
        IdempotencyRecord.scope == PUBLIC,
        IdempotencyRecord.idempotency_key == func.cast(Grievance.id, IdempotencyRecord.idempotency_key.type),
        IdempotencyRecord.status.in_(("published", "withdrawn")),
    ))
    statement = (
        select(Grievance, GrievanceCategory, Department)
        .join(GrievanceCategory, Grievance.category_id == GrievanceCategory.id)
        .join(Department, GrievanceCategory.responsible_department_id == Department.id)
        .join(Citizen, Grievance.citizen_id == Citizen.id)
        .where(case_filter(), Department.is_active.is_(True), consent_exists, ~already_published)
        .order_by(Grievance.created_at.desc())
        .limit(150)
    )
    records = (await db.execute(statement)).all()
    result = []
    authorized_departments = set()
    for grievance, category, department in records:
        if department.id not in authorized_departments:
            try:
                reviewer(actor, department.id)
                authorized_departments.add(department.id)
            except Exception:
                continue
        if not eligible(grievance, category) or not ordinary(grievance, category):
            continue
        result.append({
            "grievance_id": str(grievance.id),
            "category": category.name,
            "department": department.name,
            "status": grievance.status,
            "created_at": grievance.created_at.isoformat() if grievance.created_at else None,
            "suggested_public_summary": f"Municipal {category.name} issue reported in the approved locality.",
        })
    return {"incidents": result}


async def public_publication_management(db, actor):
    """Department-only lifecycle view for published, expired and withdrawn posts."""
    rows = (await db.scalars(
        select(IdempotencyRecord)
        .where(
            IdempotencyRecord.scope == PUBLIC,
            IdempotencyRecord.status.in_(("published", "withdrawn")),
            IdempotencyRecord.resource_id.is_not(None),
        )
        .order_by(IdempotencyRecord.created_at.desc())
        .limit(150)
    )).all()
    result = []
    for publication in rows:
        root, category, department_id = await context(db, publication.resource_id)
        if not root or not category or not eligible(root, category) or not ordinary(root, category):
            continue
        try:
            reviewer(actor, department_id)
        except Exception:
            continue
        owner = await db.scalar(select(Citizen.user_id).where(Citizen.id == root.citizen_id))
        consent = await db.scalar(select(IdempotencyRecord.id).where(
            IdempotencyRecord.scope == CONSENT + str(root.id),
            IdempotencyRecord.resource_id == owner,
            IdempotencyRecord.status == "consented",
        ).limit(1)) if owner else None
        expires = publication.expires_at
        expired = not expires or expires <= now()
        status = "withdrawn" if publication.status == "withdrawn" else ("expired" if expired else "published")
        department = await db.get(Department, department_id)
        if not department or not department.is_active:
            continue
        summary = await db.execute(text(
            "SELECT approved_summary FROM public_grievance_search_documents WHERE grievance_id=:gid AND public_id=:pid"
        ), {"gid": root.id, "pid": publication.id})
        result.append({
            "grievance_id": str(root.id),
            "public_id": str(publication.id),
            "category": category.name,
            "department": department.name,
            "publication_status": status,
            "consent_active": bool(consent),
            "expires_at": expires.isoformat() if expires else None,
            "public_summary": summary.scalar_one_or_none(),
        })
    return {"publications": result}


async def public_review_queue(db, actor):
    """Return a bounded review page and batch-load its evidence.

    Keep projection() as the single source of truth for publication consent,
    sensitive-case exclusion, public-safe fields and publication validity.
    The page is deliberately bounded to avoid large base64 evidence payloads
    and unbounded per-request database work.
    """
    publications = (await db.scalars(
        select(IdempotencyRecord)
        .where(
            IdempotencyRecord.scope == PUBLIC,
            IdempotencyRecord.status == "published",
            IdempotencyRecord.expires_at > now(),
            IdempotencyRecord.resource_id.is_not(None),
        )
        .order_by(IdempotencyRecord.created_at.desc())
        .limit(20)
    )).all()
    result = []
    included_ids = []
    for publication in publications:
        view = await projection(db, publication)
        if not view:
            continue
        root_id = publication.resource_id
        root, category, department_id = await context(db, root_id)
        if not root or not category or not eligible(root, category) or not ordinary(root, category):
            continue
        try:
            reviewer(actor, department_id)
        except Exception:
            continue
        result.append({**view, "grievance_id": str(root.id), "photos": []})
        included_ids.append(root.id)

    # One evidence query for the complete page instead of one query per grievance.
    if included_ids:
        evidence_rows = (await db.scalars(
            select(EvidenceRecord)
            .where(
                EvidenceRecord.subject_type == "grievance",
                EvidenceRecord.subject_id.in_(included_ids),
                EvidenceRecord.evidence_type.in_(["citizen_photo", "resolution_photo"]),
            )
            .order_by(EvidenceRecord.created_at, EvidenceRecord.id)
        )).all()
        photos_by_grievance = {gid: [] for gid in included_ids}
        for evidence in evidence_rows:
            photos = photos_by_grievance.get(evidence.subject_id)
            if photos is None or len(photos) >= 12:
                continue
            provenance = evidence.provenance if isinstance(evidence.provenance, dict) else {}
            encoded = provenance.get("image_base64")
            if not isinstance(encoded, str) or len(encoded) > 200000:
                continue
            try:
                raw = base64.b64decode(encoded, validate=True)
            except (ValueError, binascii.Error):
                continue
            if not evidence.content_hash or sha256(raw).hexdigest() != evidence.content_hash:
                continue
            phase = provenance.get("phase", "reported")
            if phase not in ("before", "after", "reported"):
                phase = "reported"
            photos.append({
                "id": str(evidence.id),
                "phase": phase,
                "status": evidence.verification_status,
                "data_url": "data:image/jpeg;base64," + encoded,
            })
        for item in result:
            item["photos"] = photos_by_grievance.get(UUID(item["grievance_id"]), [])
    return {"incidents": result, "has_more": len(publications) == 20}


async def set_public_verification(db, public_id, actor, issue_status, photo_decisions, note=None):
    async with db.begin():
        publication = await db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.scope == PUBLIC, IdempotencyRecord.idempotency_key == str(public_id),
            IdempotencyRecord.status == "published").with_for_update())
        if not publication or not publication.resource_id:
            fail(404, "Public community item unavailable")
        root, category, department_id = await context(db, publication.resource_id)
        reviewer(actor, department_id)
        if not eligible(root, category) or not ordinary(root, category):
            fail(409, "This grievance is not eligible for public verification")
        owner = await db.scalar(select(Citizen.user_id).where(Citizen.id == root.citizen_id))
        consent = await db.scalar(select(IdempotencyRecord.id).where(
            IdempotencyRecord.scope == CONSENT + str(root.id), IdempotencyRecord.resource_id == owner,
            IdempotencyRecord.status == "consented").limit(1))
        if not consent:
            fail(409, "Public-sharing consent is no longer active")
        current = await _public_verification(db, public_id)
        current_status = current.status if current else "pending"
        if issue_status is not None and not public_verification_transition_allowed(current_status, issue_status):
            fail(409, "Invalid public verification state transition")
        changed_photos = []
        for decision in photo_decisions:
            evidence = await db.scalar(select(EvidenceRecord).where(
                EvidenceRecord.id == decision.evidence_id, EvidenceRecord.subject_type == "grievance",
                EvidenceRecord.subject_id == root.id,
                EvidenceRecord.evidence_type.in_(["citizen_photo", "resolution_photo"])).with_for_update())
            if not evidence:
                fail(404, "Evidence unavailable")
            evidence.verification_status = decision.status
            evidence.verified_by_user_id = actor.user_id if decision.status == "verified" else None
            evidence.verified_at = now() if decision.status == "verified" else None
            changed_photos.append({"id": str(evidence.id), "status": decision.status})
        if issue_status is not None:
            snapshot = dict(current.response_snapshot or {}) if current and isinstance(current.response_snapshot, dict) else {}
            snapshot.update({"issue_status": issue_status, "reviewed_at": now().isoformat(),
                "reviewed_by": str(actor.user_id), "review_note": (note or "")[:1000]})
            if current:
                current.status = issue_status
                current.response_snapshot = snapshot
            else:
                db.add(IdempotencyRecord(scope=VERIFY + str(public_id), idempotency_key=str(public_id),
                    request_hash=sha256((str(public_id) + ":public-verification").encode()).hexdigest(),
                    resource_type="public_community_incident", resource_id=publication.resource_id,
                    status=issue_status, response_snapshot=snapshot))
        audit(db, actor, "community.public_verification_updated", "grievance", root.id,
            after={"public_id": str(public_id), "issue_status": issue_status or current_status, "photos": changed_photos})
        await db.flush()
        return {"status": issue_status or current_status, "photos": changed_photos}
