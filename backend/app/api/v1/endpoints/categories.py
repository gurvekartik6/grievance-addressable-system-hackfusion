from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import load_only
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.auth import Principal, principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import GrievanceCategory, PolicyVersion


async def catalog_access(actor: Principal = Depends(principal)):
    if not (actor.allows("category:read") or actor.allows("citizen:self")):
        raise HTTPException(403, "Permission denied")


router = APIRouter(dependencies=[Depends(catalog_access)])


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    name: str
    responsible_department_id: UUID | None
    sla_days: int | None
    sensitive: bool
    identity_hiding: bool
    auto_resolution_allowed: bool


@router.get("", response_model=list[CategoryResponse])
async def categories(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    session: AsyncSession = Depends(get_db_session),
):
    active_policy = await session.scalar(
        select(PolicyVersion.id)
        .where(PolicyVersion.policy_key == "hackfusion_snapshot", PolicyVersion.status == "active")
        .limit(1)
    )
    query = select(GrievanceCategory)
    if active_policy is not None:
        query = query.where(GrievanceCateg¶»§q«^