from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import (
    Assignment,
    AuditLog,
    EvidenceRecord,
    Grievance,
    GrievanceCategory,
    PolicyVersion,
)
from backend.app.services import policy_release as svc
from backend.app.services.photo_evidence import sanitize_photo

router = APIRouter()


def admin(actor):
    if not actor.user_id or not actor.allows("intelligence:admin"):
        raise HTTPException(403, "Administrator permission required")


@router.get("/admin/policy-releases")
async def list_versions(actor=Depends(principal), db=Depends(get_db_session)):
    admin(actor)
    return await svc.list_releases(db)


@router.get("/policy/active")
async def active_policy(db=Depends(get_db_session)):
    row = await db.scalar(
        select(PolicyVersion)
        .where(PolicyVersion.policy_key == svc.KEY, PolicyVersion.status == "active")
        .order_by(PolicyVersion.version.desc())
    )
    if row is None:
        return {"version": "legacy", "fields": [], "categories": []}
    return {
        "version": f"V{row.version}",
        "fields": row.rules["fields.csv"],
        "categories": row.rules["grievance_category_master.csv"],
    }


@router.post("/admin/policy-releases/{version}¶»§q«^