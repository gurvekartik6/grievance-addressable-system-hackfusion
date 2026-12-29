# ruff: noqa: B008
"""Administrator-only API for importing and activating Hackfusion policy snapshots."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.auth import Principal, principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import (
    AuditLog,
    EvidenceRecord,
    Grievance,
    GrievanceCategory,
    PolicyVersion,
)
from backend.app.services.policy_release import (
    POLICY_KEY,
    activate_snapshot,
    get_active_policy_snapshot,
    import_snapshot,
)

router = APIRouter(prefix="/policy-releases", tags=["Policy releases"])


def require_admin(actor: Principal) -> None:
    if not actor.user_id or not actor.allows("intelligence:admin"):
        raise HTTPException(403, "Administrator permission required")


@router.post("/{version}/import", status_code=201)
async def import_policy(
    version: str,
    file: UploadFile = File(...),
    actor: Principal = Depends(principal),
    session: AsyncSession = Depends(get_db_session),
):
    require_admin(actor)
    if file.filename and not file.filename.lower().endswith(".zip"):
        raise HTTPException(415, "Upload the policy ZIP archive")
    content = await file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "Policy archive exceeds 10 MiB")
    row = await import_snapshot(session, content, version.upper())
    await session.commit()
    return {"version": f"V{row.version}", "status": row.status, "policy_key": row.policy_key}


@router.post("/{version}/activate")
async def activate_policy(
    version: str,
    actor: Principal = Depends(principal),
    session: AsyncSession = Depends(get_db_session),
):
    require_admin(actor)
    row = await activate_snapshot(session, version.upper())
    await sessio...[truncated]