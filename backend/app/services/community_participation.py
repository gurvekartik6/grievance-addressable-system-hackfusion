"""Department-managed civic activities and citizen participation."""

from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, select

from backend.app.core.rate_limits import take_quota
from backend.app.models.registry import (
    AuditLog,
    Citizen,
    CivicServiceRating,
    CommunityActivity,
    CommunitySupport,
    CommunityVolunteer,
    Department,
    Grievance,
    GrievanceStatusHistory,
    IdempotencyRecord,
    User,
)
from backend.app.services.civic_access import active_citizen, citizen, fail, now, serialize
from backend.app.services.field_access import field_only
from backend.app.services.worker_isolation import case_filter

PUBLIC = "civic:community_incident"


def department_manager(actor, department_id):
    if (
        not actor.user_id
        or field_only(actor)
        or not actor.allows("department:manage", department_id)
    ):
        raise HTTPException(403, "Department management permission required")


async def create_activity(db, actor, data):
    department_manager(actor, data["department_id"])
    starts, ends = data["starts_at"], data["ends_at"]
    if starts.tzinfo is None or ends.tzinfo is None or ends <= starts:
        fail(422, "Activity dates must be timezone-aware and ordered")
    async with db.begin():
        department = await db.get(Department, data["department_id"])
        if not department or not department.is_active:
            fail(404, "Department unavailable")
        row = CommunityActivity(
            department_id=data["department_id"],
            created_by_user_id=actor.user_id,
            title=data["title"],
            description=data["description"],
            activity_type=data["activity_type"],
            locality=data["locality"],
            starts_at=starts,
            ends_at=ends,
            capacity=data.get("capacity"),
            status="published",
        )
        db.add(row)
        await db.flush()
        db.add(
            AuditLog(
                actor_user_id=actor.user_id,
                actor_type="user",
                action="community.activity_published",
                subject_type="community_activity",
                subject_id=row.id,
                after_snapshot={"department_id": str(row.department_id)},
            )
        )
        return {"id": str(row.id), "status": row.status}


async def list_activities(db, offset=0):
    rows = (
        await db.execute(
            select(CommunityActivity, Department.name.label("department_name"))
            .join(Department, Department.id == CommunityActivity.department_id)
            .where(
                CommunityActivity.status.in_(("published", "completed")),
                CommunityActivity.ends_at >= now() - timedelta(days=30),
            )
            .order_by(CommunityActivity.starts_at, CommunityActivity.id)
            .offset(offset)
            .limit(30)
        )
    ).all()
    result = []
    for row, department_name in rows:
        count = await db.scalar(
            select(func.count())
            .select_from(CommunityVolunteer)
            .where(
                CommunityVolunteer.activity_id == row.id,
                CommunityVolunteer.status.in_(("registered", "verified")),
            )
        )
        result.append(
            {
                "id": str(row.id),
                "department_name": department_name,
                "title": row.title,
                "description": row.description,
                "activity_type": row.activity_type,
                "locality": row.locality,
                "starts_at": row.starts_at,
                "ends_at": row.ends_at,
                "capacity": row.capacity,
                "status": row.status,
                "completion_summary": row.completion_summary,
                "volunteers": int(count or 0),
            }
        )
    return {"activities": result, "has_more": len(rows) == 30}


async def volunteer(db, actor, activity_id, enabled):
    citizen(actor)
    await take_quota(str(actor.user_id), "community_volunteer", 12)
    async with db.begin():
        if not await active_citizen(db, actor.user_id):
            fail(403)
        await serialize(db, "community-volunteer:" + str(activity_id))
        activity = await db.scalar(
            select(CommunityActivity)
            .where(CommunityActivity.id == activity_id, CommunityActivity.status == "published")
            .with_for_update()
        )
        if not activity:
            fail(404, "Activity unavailable")
        row = await db.scalar(
            select(CommunityVolunteer)
            .where(
                CommunityVolunteer.activity_id == activity_id,
                CommunityVolunteer.citizen_user_id == actor.user_id,
            )
            .with_for_update()
        )
        if not enabled:
            if row and row.status != "verified":
                row.status = "cancelled"
            return {"status": row.status if row else "not_registered"}
        if activity.ends_at <= now():
            fail(409, "Activity registration has closed")
        count = await db.scalar(
            select(func.count())
            .select_from(CommunityVolunteer)
            .where(
                CommunityVolunteer.activity_id == activity_id,
                CommunityVolunteer.status.in_(("registered", "verified")),
            )
        )
        if (
            activity.capacity
            and count >= activity.capacity
            and (not row or row.status not in ("registered", "verified"))
        ):
            fail(409, "Activity is full")
        if row:
            if row.status == "verified":
                return {"status": "verified"}
            row.status = "registered"
        else:
            row = CommunityVolunteer(
                activity_id=activity_id, citizen_user_id=actor.user_id, status="registered"
            )
            db.add(row)
        return {"status": row.status}


async def verify_volunteer(db, actor, activity_id, user_id, verified):
    async with db.begin():
        activity = await db.scalar(
            select(CommunityActivity).where(CommunityActivity.id == activity_id).with_for_update()
        )
        if not activity:
            fail(404, "Activity unavailable")
        department_manager(actor, activity.department_id)
        row = await db.scalar(
            select(CommunityVolunteer)
            .where(
                CommunityVolunteer.activity_id == activity_id,
                CommunityVolunteer.citizen_user_id == user_id,
            )
            .with_for_update()
        )
        if not row:
            fail(404, "Volunteer registration unavailable")
        row.status = "verified" if verified else "registered"
        row.verified_at = now() if verified else None
        row.verified_by_user_id = actor.user_id if verified else None
        return {"status": row.status}


async def support_issue(db, actor, public_id, enabled):
    citizen(actor)
    await take_quota(str(actor.user_id), "community_issue_support", 15)
    from backend.app.services.community_incidents import projection

    async with db.begin():
        if not await active_citizen(db, actor.user_id):
            fail(403)
        await serialize(db, "community-support:" + str(actor.user_id))
        publication = await db.scalar(
            select(IdempotencyRecord)
            .where(IdempotencyRecord.id == public_id, IdempotencyRecord.scope == PUBLIC)
            .with_for_update()
        )
        if (
            not publication
            or publication.status != "published"
            or publication.expires_at <= now()
            or not await projection(db, publication)
        ):
            fail(404, "Public issue unavailable")
        grievance = await db.get(Grievance, publication.resource_id)
        owner = await db.scalar(select(Citizen.user_id).where(Citizen.id == grievance.citizen_id))
        if owner == actor.user_id:
            fail(409, "You cannot support your own grievance")
        row = await db.scalar(
            select(CommunitySupport)
            .where(
                CommunitySupport.grievance_id == grievance.id,
                CommunitySupport.citizen_user_id == actor.user_id,
            )
            .with_for_update()
        )
        if enabled:
            if row:
                row.status = "supported"
            else:
                db.add(
                    CommunitySupport(
                        grievance_id=grievance.id, citizen_user_id=actor.user_id, status="supported"
                    )
                )
        elif row:
            row.status = "withdrawn"
        # The application session intentionally disables autoflush. Persist this
        # support transition inside the transaction before calculating the count.
        await db.flush()
        count = await db.scalar(
            select(func.count())
            .select_from(CommunitySupport)
            .where(
                CommunitySupport.grievance_id == grievance.id,
                CommunitySupport.status == "supported",
            )
        )
        return {"status": "supported" if enabled else "withdrawn", "support_count": int(count or 0)}


async def rate_service(db, actor, grievance_id, data):
    citizen(actor)
    await take_quota(str(actor.user_id), "civic_service_rating", 12)
    async with db.begin():
        g = await db.scalar(
            select(Grievance).where(Grievance.id == grievance_id, case_filter()).with_for_update()
        )
        if not g:
            fail(404, "Grievance unavailable")
        owner = await db.scalar(select(Citizen.user_id).where(Citizen.id == g.citizen_id))
        if owner != actor.user_id:
            fail(404, "Grievance unavailable")
        kind = data["rating_type"]
        if kind == "resolution" and g.status not in ("resolved", "closed"):
            fail(409, "Resolution feedback is available after resolution")
        if kind == "resolution" and not data.get("resolution_state"):
            fail(422, "Select whether the issue was completely, partially or not resolved")
        if kind == "interaction" and data.get("resolution_state") is not None:
            fail(422, "Interaction feedback cannot include a resolution outcome")
        if kind == "interaction":
            interaction = await db.scalar(
                select(GrievanceStatusHistory.id)
                .where(
                    GrievanceStatusHistory.grievance_id == g.id,
                    GrievanceStatusHistory.changed_by_user_id.is_not(None),
                    GrievanceStatusHistory.changed_by_user_id != actor.user_id,
                )
                .limit(1)
            )
            if not interaction:
                fail(409, "Interaction feedback requires a recorded department interaction")
        row = await db.scalar(
            select(CivicServiceRating)
            .where(
                CivicServiceRating.grievance_id == g.id,
                CivicServiceRating.citizen_user_id == actor.user_id,
                CivicServiceRating.rating_type == kind,
            )
            .with_for_update()
        )
        values = {
            "rating": data["rating"],
            "resolution_state": data.get("resolution_state"),
            "comment": data.get("comment"),
        }
        if row:
            for key, value in values.items():
                setattr(row, key, value)
        else:
            row = CivicServiceRating(
                grievance_id=g.id, citizen_user_id=actor.user_id, rating_type=kind, **values
            )
            db.add(row)
        return {"status": "saved", "rating_type": kind}


async def managed_departments(db, actor):
    scopes = {scope for code, scope in actor.grants if code == "department:manage" and scope}
    if not scopes or not actor.user_id or field_only(actor):
        fail(403)
    rows = (
        await db.scalars(
            select(Department)
            .where(Department.id.in_(scopes), Department.is_active.is_(True))
            .order_by(Department.name)
        )
    ).all()
    return [{"id": str(row.id), "name": row.name} for row in rows]


async def department_activities(db, actor, offset=0):
    scopes = {scope for code, scope in actor.grants if code == "department:manage" and scope}
    if not scopes or not actor.user_id or field_only(actor):
        fail(403)
    rows = (
        await db.scalars(
            select(CommunityActivity)
            .where(CommunityActivity.department_id.in_(scopes))
            .order_by(CommunityActivity.created_at.desc())
            .offset(offset)
            .limit(30)
        )
    ).all()
    return [
        {
            "id": str(row.id),
            "title": row.title,
            "locality": row.locality,
            "starts_at": row.starts_at,
            "ends_at": row.ends_at,
            "status": row.status,
        }
        for row in rows
    ]


async def volunteer_roster(db, actor, activity_id):
    activity = await db.get(CommunityActivity, activity_id)
    if not activity:
        fail(404, "Activity unavailable")
    department_manager(actor, activity.department_id)
    rows = (
        await db.execute(
            select(CommunityVolunteer, User)
            .join(User, User.id == CommunityVolunteer.citizen_user_id)
            .where(CommunityVolunteer.activity_id == activity_id)
            .order_by(CommunityVolunteer.created_at.desc())
            .limit(500)
        )
    ).all()
    return [
        {
            "user_id": str(volunteer.citizen_user_id),
            "display_name": user.display_name,
            "status": volunteer.status,
        }
        for volunteer, user in rows
    ]


async def complete_activity(db, actor, activity_id, summary):
    async with db.begin():
        row = await db.scalar(
            select(CommunityActivity).where(CommunityActivity.id == activity_id).with_for_update()
        )
        if not row:
            fail(404, "Activity unavailable")
        department_manager(actor, row.department_id)
        if row.status != "published":
            fail(409, "Only published activities can be completed")
        row.status = "completed"
        row.completion_summary = summary
        row.verified_at = now()
        row.verified_by_user_id = actor.user_id
        return {"status": row.status, "verified_at": row.verified_at}


async def rating_options(db, actor, grievance_id):
    citizen(actor)
    g = await db.scalar(select(Grievance).where(Grievance.id == grievance_id, case_filter()))
    if not g:
        fail(404, "Grievance unavailable")
    owner = await db.scalar(select(Citizen.user_id).where(Citizen.id == g.citizen_id))
    if owner != actor.user_id:
        fail(404, "Grievance unavailable")
    interaction = await db.scalar(
        select(GrievanceStatusHistory.id)
        .where(
            GrievanceStatusHistory.grievance_id == g.id,
            GrievanceStatusHistory.changed_by_user_id.is_not(None),
            GrievanceStatusHistory.changed_by_user_id != actor.user_id,
        )
        .limit(1)
    )
    ratings = (
        await db.scalars(
            select(CivicServiceRating).where(
                CivicServiceRating.grievance_id == g.id,
                CivicServiceRating.citizen_user_id == actor.user_id,
            )
        )
    ).all()
    return {
        "resolution_available": g.status in ("resolved", "closed"),
        "interaction_available": bool(interaction),
        "ratings": [
            {
                "rating_type": r.rating_type,
                "rating": r.rating,
                "resolution_state": r.resolution_state,
                "comment": r.comment,
            }
            for r in ratings
        ],
    }


async def contribution_profile(db, actor):
    citizen(actor)
    if not await active_citizen(db, actor.user_id):
        fail(403)
    person = await db.scalar(select(Citizen).where(Citizen.user_id == actor.user_id))
    if not person:
        fail(404, "Citizen profile unavailable")
    reported = await db.scalar(
        select(func.count())
        .select_from(Grievance)
        .where(
            Grievance.citizen_id == person.id,
            Grievance.status.in_(("resolved", "closed")),
            case_filter(),
        )
    )
    supported = await db.scalar(
        select(func.count())
        .select_from(CommunitySupport)
        .where(
            CommunitySupport.citizen_user_id == actor.user_id,
            CommunitySupport.status == "supported",
        )
    )
    joined = await db.scalar(
        select(func.count())
        .select_from(CommunityVolunteer)
        .where(
            CommunityVolunteer.citizen_user_id == actor.user_id,
            CommunityVolunteer.status.in_(("registered", "verified")),
        )
    )
    verified = await db.scalar(
        select(func.count())
        .select_from(CommunityVolunteer)
        .join(CommunityActivity, CommunityActivity.id == CommunityVolunteer.activity_id)
        .where(
            CommunityVolunteer.citizen_user_id == actor.user_id,
            CommunityVolunteer.status == "verified",
            CommunityActivity.status == "completed",
        )
    )
    prefs = person.privacy_preferences if isinstance(person.privacy_preferences, dict) else {}
    visibility = (
        prefs.get("community_profile") if isinstance(prefs.get("community_profile"), dict) else {}
    )
    keys = (
        "public",
        "resolved_grievances",
        "issues_supported",
        "activities_joined",
        "improvements_verified",
    )
    return {
        "counts": {
            "resolved_grievances": int(reported or 0),
            "issues_supported": int(supported or 0),
            "activities_joined": int(joined or 0),
            "improvements_verified": int(verified or 0),
        },
        "visibility": {key: visibility.get(key, False) is True for key in keys},
        "public_profile_id": str(actor.user_id) if visibility.get("public") is True else None,
    }


async def set_profile_visibility(db, actor, visibility):
    citizen(actor)
    async with db.begin():
        person = await db.scalar(
            select(Citizen).where(Citizen.user_id == actor.user_id).with_for_update()
        )
        if not person:
            fail(404, "Citizen profile unavailable")
        prefs = (
            dict(person.privacy_preferences) if isinstance(person.privacy_preferences, dict) else {}
        )
        keys = (
            "public",
            "resolved_grievances",
            "issues_supported",
            "activities_joined",
            "improvements_verified",
        )
        prefs["community_profile"] = {key: visibility[key] for key in keys}
        person.privacy_preferences = prefs
        return {"visibility": prefs["community_profile"]}


async def public_contribution_profile(db, user_id):
    person = await db.scalar(select(Citizen).where(Citizen.user_id == user_id))
    if not person:
        fail(404, "Public profile unavailable")
    prefs = person.privacy_preferences if isinstance(person.privacy_preferences, dict) else {}
    visibility = (
        prefs.get("community_profile") if isinstance(prefs.get("community_profile"), dict) else {}
    )
    if visibility.get("public") is not True or not await active_citizen(db, user_id):
        fail(404, "Public profile unavailable")
    reported = await db.scalar(
        select(func.count())
        .select_from(Grievance)
        .where(
            Grievance.citizen_id == person.id,
            Grievance.status.in_(("resolved", "closed")),
            case_filter(),
        )
    )
    supported = await db.scalar(
        select(func.count())
        .select_from(CommunitySupport)
        .where(CommunitySupport.citizen_user_id == user_id, CommunitySupport.status == "supported")
    )
    joined = await db.scalar(
        select(func.count())
        .select_from(CommunityVolunteer)
        .where(
            CommunityVolunteer.citizen_user_id == user_id,
            CommunityVolunteer.status.in_(("registered", "verified")),
        )
    )
    verified = await db.scalar(
        select(func.count())
        .select_from(CommunityVolunteer)
        .join(CommunityActivity, CommunityActivity.id == CommunityVolunteer.activity_id)
        .where(
            CommunityVolunteer.citizen_user_id == user_id,
            CommunityVolunteer.status == "verified",
            CommunityActivity.status == "completed",
        )
    )
    values = {
        "resolved_grievances": int(reported or 0),
        "issues_supported": int(supported or 0),
        "activities_joined": int(joined or 0),
        "improvements_verified": int(verified or 0),
    }
    return {
        "counts": {
            key: (value if visibility.get(key) is True else None) for key, value in values.items()
        }
    }
