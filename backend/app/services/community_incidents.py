"""Explicitly approved public summaries; no personal or case identifiers leave this service."""

from uuid import UUID, uuid4, uuid5, NAMESPACE_URL
from datetime import datetime, timedelta
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert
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
)
from backend.app.core.rate_limits import take_quota
from hashlib import sha256
from backend.app.agents.locality_catalog import locality_key, match_locality
from backend.app.agents.active_history import history_rows

PUBLIC = "civic:community_incident"
CONSENT = "civic:community_public_consent:"
SUB = "civic:community_subscription:"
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


async def set_public_consent(db, gid, actor, enabled):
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
            snapshot = {"consented_at": now().isoformat(), "consent_version": 1}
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
            select(IdempotencyRecord.id)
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
                "publication_status": publication or "not_published",
            }
        )
    return result


async def public_listing(db, offset, locality=None):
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
    result = []
    for row in rows:
        view = await projection(db, row)
        if view and (
            not locality or (view.get("area") and locality.casefold() in view["area"].casefold())
        ):
            view["verification_status"] = "pending"
            result.append(view)
    return {"incidents": result, "has_more": len(rows) == 30}


async def projection(db, row):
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
    if not c or not await group(db, root, c):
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
    support_count = await db.scalar(
        select(func.count())
        .select_from(CommunitySupport)
        .where(CommunitySupport.grievance_id == root.id, CommunitySupport.status == "supported")
    )
    return {
        "id": str(row.id),
        "category": c.name,
        "department": d.name,
        "area": area if isinstance(area, str) and len(area) <= 100 else None,
        "status": "active",
        "published_at": row.updated_at,
        "support_count": int(support_count or 0),
    }


async def publish(db, gid, actor, enabled):
    await take_quota(str(actor.user_id), "community_publish", 8)
    async with db.begin():
        g, c, d = await context(db, gid)
        reviewer(actor, d)
        row = await db.scalar(
            select(IdempotencyRecord)
            .where(IdempotencyRecord.scope == PUBLIC, IdempotencyRecord.idempotency_key == str(gid))
            .with_for_update()
        )
        if not enabled:
            if row and row.status == "published":
                row.status = "withdrawn"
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
        if not await group(db, g, c):
            fail(409, "Three distinct confirmed citizens are required for publication")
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
        audit(db, actor, "community.published", "grievance", gid, after={"public_id": str(row.id)})
        return {"status": "published", "id": str(row.id)}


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
        allowed = await group(db, g, c)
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
