"""Department-scoped policy authoring and activation."""
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from backend.app.core.auth import Principal, principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import AuditLog, Department, Grievance, GrievanceCategory, PolicyVersion, SLARecord

router = APIRouter()


def require_admin(actor: Principal) -> None:
    if not actor.user_id or not actor.allows("intelligence:admin"):
        raise HTTPException(403, "Administrator permission required")


def policy_key(department_id: UUID) -> str:
    return "department:" + str(department_id)


class CategoryPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    code: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=180)
    description: str = Field(default="", max_length=2000)
    sla_days: int = Field(ge=1, le=365)
    warning_hours: int = Field(default=24, ge=1, le=720)
    priority: str = Field(default="normal", pattern=r"^(low|normal|medium|high|critical)$")
    required_documents: list[str] = Field(default_factory=list, max_length=30)
    sensitive: bool = False
    identity_hiding: bool = False
    auto_resolution_allowed: bool = False
    require_human_review: bool = True
    escalation_days: int = Field(default=0, ge=0, le=365)


class DepartmentPolicyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    categories: list[CategoryPolicy] = Field(min_length=1, max_length=100)


def validate_policy(categories: list[CategoryPolicy]) -> None:
    codes = [item.code.strip().upper() for item in categories]
    if len(codes) != len(set(codes)):
        raise HTTPException(422, "Category codes must be unique within a department")
    for item in categories:
        if (item.sensitive or item.identity_hiding or item.require_human_review) and item.auto_resolution_allowed:
            raise HTTPException(422, "Sensitive, identity-hidden or human-review categories cannot allow automatic resolution")
        docs = [value.strip() for value in item.required_documents]
        if any(not value or len(value) > 160 for value in docs) or len({v.casefold() for v in docs}) != len(docs):
            raise HTTPException(422, "Required document names must be non-empty and unique")


async def get_department(session, department_id: UUID) -> Department:
    department = await session.get(Department, department_id)
    if department is None or not department.is_active:
        raise HTTPException(404, "Active department not found")
    return department


async def policy_rows(session, department_id: UUID):
    return (await session.scalars(
        select(PolicyVersion)
        .where(PolicyVersion.policy_key == policy_key(department_id))
        .order_by(PolicyVersion.version.desc())
    )).all()


def serialize(row: PolicyVersion | None):
    if row is None:
        return {"status": "not_configured", "version": None, "categories": []}
    return {
        "status": row.status,
        "version": "V" + str(row.version),
        "effective_from": row.effective_from.isoformat() if row.effective_from else None,
        "categories": (row.rules or {}).get("categories", []),
    }


@router.get("/admin/staff-departments/{department_id}/policy")
async def read_department_policy(department_id: UUID, actor: Principal = Depends(principal), session=Depends(get_db_session)):
    require_admin(actor)
    await get_department(session, department_id)
    rows = await policy_rows(session, department_id)
    active = next((row for row in rows if row.status == "active"), None)
    draft = next((row for row in rows if row.status == "draft"), None)
    return {"active": serialize(active), "draft": serialize(draft), "history": [serialize(row) for row in rows]}


@router.put("/admin/staff-departments/{department_id}/policy")
async def save_department_policy(department_id: UUID, data: DepartmentPolicyInput, actor: Principal = Depends(principal), session=Depends(get_db_session)):
    require_admin(actor)
    validate_policy(data.categories)
    async with session.begin():
        department = await get_department(session, department_id)
        key = policy_key(department_id)
        draft = await session.scalar(
            select(PolicyVersion).where(PolicyVersion.policy_key == key, PolicyVersion.status == "draft")
            .order_by(PolicyVersion.version.desc()).with_for_update()
        )
        if draft is None:
            latest = await session.scalar(select(func.max(PolicyVersion.version)).where(PolicyVersion.policy_key == key))
            draft = PolicyVersion(policy_key=key, version=(latest or 0) + 1, status="draft",
                                  rules={"schema_version": 1}, created_by_user_id=actor.user_id)
            session.add(draft)
        draft.rules = {
            "schema_version": 1,
            "department_id": str(department.id),
            "department_code": department.code,
            "categories": [item.model_dump() | {"code": item.code.upper()} for item in data.categories],
        }
        draft.created_by_user_id = actor.user_id
        await session.flush()
        session.add(AuditLog(actor_user_id=actor.user_id, actor_type="user", action="department.policy_saved",
                             subject_type="department", subject_id=department_id,
                             after_snapshot={"policy_version": draft.version, "category_count": len(data.categories)}))
        result = serialize(draft)
    return result


@router.post("/admin/staff-departments/{department_id}/policy/validate")
async def validate_department_policy(department_id: UUID, actor: Principal = Depends(principal), session=Depends(get_db_session)):
    require_admin(actor)
    await get_department(session, department_id)
    rows = await policy_rows(session, department_id)
    draft = next((row for row in rows if row.status == "draft"), None)
    if draft is None:
        raise HTTPException(404, "Save a policy draft before validating it")
    try:
        parsed = DepartmentPolicyInput.model_validate({"categories": draft.rules.get("categories", [])})
        validate_policy(parsed.categories)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(422, "Policy draft is invalid") from exc
    return {"valid": True, "version": "V" + str(draft.version), "category_count": len(parsed.categories)}


@router.post("/admin/staff-departments/{department_id}/policy/activate")
async def activate_department_policy(department_id: UUID, actor: Principal = Depends(principal), session=Depends(get_db_session)):
    require_admin(actor)
    now = datetime.now(UTC)
    async with session.begin():
        department = await get_department(session, department_id)
        key = policy_key(department_id)
        draft = await session.scalar(
            select(PolicyVersion).where(PolicyVersion.policy_key == key, PolicyVersion.status == "draft")
            .order_by(PolicyVersion.version.desc()).with_for_update()
        )
        if draft is None:
            raise HTTPException(404, "No department policy draft is available")
        parsed = DepartmentPolicyInput.model_validate({"categories": draft.rules.get("categories", [])})
        validate_policy(parsed.categories)
        category_map = {}
        for item in parsed.categories:
            code = item.code.upper()
            category = await session.scalar(select(GrievanceCategory).where(GrievanceCategory.code == code).with_for_update())
            if category is not None and category.responsible_department_id != department.id:
                raise HTTPException(409, "Category code " + code + " is already assigned to another department")
            if category is None:
                category = GrievanceCategory(code=code, name=item.name, description=item.description,
                    responsible_department_id=department.id, sla_days=item.sla_days,
                    sensitive=item.sensitive, identity_hiding=item.identity_hiding,
                    auto_resolution_allowed=item.auto_resolution_allowed,
                    policy_metadata={})
                session.add(category)
                await session.flush()
            else:
                category.name = item.name
                category.description = item.description
                category.sla_days = item.sla_days
                category.sensitive = item.sensitive
                category.identity_hiding = item.identity_hiding
                category.auto_resolution_allowed = item.auto_resolution_allowed
            category.policy_metadata = {
                "department_policy_version": draft.version,
                "required_documents": item.required_documents,
                "warning_hours": item.warning_hours,
                "priority": item.priority,
                "require_human_review": item.require_human_review,
                "escalation_days": item.escalation_days,
            }
            category_map[code] = (category, item)

        open_grievances = (await session.scalars(
            select(Grievance).join(GrievanceCategory, Grievance.category_id == GrievanceCategory.id)
            .where(GrievanceCategory.responsible_department_id == department.id,
                   Grievance.status.notin_(("resolved", "closed", "rejected", "withdrawn", "cancelled")))
            .with_for_update()
        )).all()
        for grievance in open_grievances:
            category = await session.get(GrievanceCategory, grievance.category_id)
            config = category_map.get(category.code) if category else None
            if config is None:
                continue
            _, item = config
            submitted = grievance.submitted_at or grievance.created_at
            target_at = submitted + timedelta(days=item.sla_days)
            grievance.due_at = target_at
            grievance.priority = item.priority
            grievance.is_sensitive = item.sensitive
            grievance.identity_hidden = item.identity_hiding
            record = await session.scalar(select(SLARecord).where(SLARecord.grievance_id == grievance.id).with_for_update())
            if record is None:
                record = SLARecord(grievance_id=grievance.id, target_at=target_at,
                    warning_at=target_at - timedelta(hours=item.warning_hours),
                    status="breached" if target_at <= now else "on_track",
                    policy_version_id=draft.id,
                    calculation_snapshot={"department_policy_version": draft.version, "sla_days": item.sla_days,
                                          "warning_hours": item.warning_hours, "submission_date_preserved": submitted.isoformat()})
                session.add(record)
            else:
                record.target_at = target_at
                record.warning_at = target_at - timedelta(hours=item.warning_hours)
                record.policy_version_id = draft.id
                record.calculation_snapshot = {"department_policy_version": draft.version, "sla_days": item.sla_days,
                                               "warning_hours": item.warning_hours, "submission_date_preserved": submitted.isoformat()}
                if record.breached_at or target_at <= now:
                    record.status = "breached"
                    record.breached_at = record.breached_at or now
                else:
                    record.status = "on_track"

        previous = (await session.scalars(select(PolicyVersion).where(
            PolicyVersion.policy_key == key, PolicyVersion.status == "active", PolicyVersion.id != draft.id
        ).with_for_update())).all()
        for row in previous:
            row.status = "retired"
            row.effective_until = now
        draft.status = "active"
        draft.effective_from = now
        draft.effective_until = None
        session.add(AuditLog(actor_user_id=actor.user_id, actor_type="user", action="department.policy_activated",
                             subject_type="department", subject_id=department.id,
                             after_snapshot={"policy_version": draft.version, "category_count": len(category_map),
                                             "open_grievances_re_evaluated": len(open_grievances)}))
        await session.flush()
        result = {"status": "active", "version": "V" + str(draft.version),
                  "category_count": len(category_map), "open_grievances_re_evaluated": len(open_grievances)}
    return result
