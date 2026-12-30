"""Admin API for importing, inspecting and activating policy releases."""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.auth import Principal, principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.services import policy_release as service

router = APIRouter(prefix="/policy-releases", tags=["Policy releases"])


def require_admin(actor: Principal) -> None:
    if not actor.user_id or not actor.allows("intelligence:admin"):
        raise HTTPException(403, "Administrator permission required")


@router.get("")
async def list_policy_releases(
    actor: Principal = Depends(principal),
    session: AsyncSession = Depends(get_db_session),
):
    require_admin(actor)
    return await service.list_releases(session)


@router.get("/active")
async def get_active_policy(session: AsyncSession = Depends(get_db_session)):
    return await service.active_snapshot(session)


@router.post("/deactivate")
async def deactivate_policy_release(
    actor: Principal = Depends(principal),
    session: AsyncSession = Depends(get_db_session),
):
    require_admin(actor)
    async with session.begin():
        result = await service.deactivate_active_snapshot(session)
    return result


@router.post("/{version}/import", status_code=201)
async def import_policy_release(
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
    try:
        async with session.begin():
            row = await service.import_snapshot(session, content, version, actor.user_id)
            result = {"version": f"V{row.version}", "status": row.status}
    except HTTPException:
        raise
    return result


@router.post("/{version}/activate")
async def activate_policy_release(
    version: str,
    actor: Principal = Depends(principal),
    session: AsyncSession = Depends(get_db_session),
):
    require_admin(actor)
    try:
        async with session.begin():
            row = await service.activate_snapshot(session, version)
            result = {"version": f"V{row.version}", "status": row.status,
                      "effective_from": row.effective_from.isoformat() if row.effective_from else None}
    except HTTPException:
        raise
    return result
