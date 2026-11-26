
from fastapi import APIRouter

from backend.app.api.v1.endpoints import departments, health

router = APIRouter()

router.include_router(
    health.router,
    prefix="/health",
    tags=["Health"],
)

router.include_router(
    departments.router,
    prefix="/departments",
    tags=["Departments"],
)
