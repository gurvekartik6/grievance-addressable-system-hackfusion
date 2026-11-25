
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from backend.app.core.config import settings


router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    application: str
    version: str
    timestamp: datetime


@router.get(
    "/live",
    response_model=HealthResponse,
    summary="Application liveness check",
)
async def liveness_check() -> HealthResponse:
    """Confirm that the application process is running."""

    return HealthResponse(
        status="ok",
        application=settings.app_name,
        version=settings.app_version,
        timestamp=datetime.now(UTC),
    )


@router.get(
    "/ready",
    response_model=HealthResponse,
    summary="Application readiness check",
)
async def readiness_check() -> HealthResponse:
    """Check whether the application can accept requests."""

    return HealthResponse(
        status="ok",
        application=settings.app_name,
        version=settings.app_version,
        timestamp=datetime.now(UTC),
    )
