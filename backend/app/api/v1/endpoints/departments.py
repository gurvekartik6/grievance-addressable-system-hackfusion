
from math import ceil
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.infrastructure.database.session import get_db_session
from backend.app.schemas.department import (
    DepartmentCreate,
    DepartmentListResponse,
    DepartmentResponse,
    DepartmentUpdate,
)
from backend.app.services.department_service import DepartmentService

from backend.app.core.auth import require, department_write

router = APIRouter()


@router.post(
    "",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require("department:write"))],
)
async def create_department(
    payload: DepartmentCreate,
    session: AsyncSession = Depends(get_db_session),
) -> DepartmentResponse:
    service = DepartmentService(session)
    department = await service.create_department(payload)

    return DepartmentResponse.model_validate(department)


@router.get(
    "",
    response_model=DepartmentListResponse,
    dependencies=[Depends(require("department:read"))],
)
async def list_departments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> DepartmentListResponse:
    service = DepartmentService(session)

    departments, total = await service.list_departments(
        page=page,
        page_size=page_size,
        search=search,
        is_active=is_active,
    )

    return DepartmentListResponse(
        items=[
            DepartmentResponse.model_validate(department)
            for department in departments
        ],
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size) if total else 0,
    )


@router.get(
    "/{department_id}",
    dependencies=[Depends(require("department:read"))],
    response_model=DepartmentResponse,
)
async def get_department(
    department_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> DepartmentResponse:
    service = DepartmentService(session)
    department = await service.get_department(department_id)

    return DepartmentResponse.model_validate(department)


@router.patch(
    "/{department_id}",
    dependencies=[Depends(department_write)],
    response_model=DepartmentResponse,
)
async def update_department(
    department_id: UUID,
    payload: DepartmentUpdate,
    session: AsyncSession = Depends(get_db_session),
) -> DepartmentResponse:
    service = DepartmentService(session)

    department = await service.update_department(
        department_id,
        payload,
    )

    return DepartmentResponse.model_validate(department)
