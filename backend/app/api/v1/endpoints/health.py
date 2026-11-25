from datetime import datetime, timezone

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend.app.core.config import settings
from backend.app.infrastructure.database.engine import (
    check_database_connection,
)

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    application: str
    version: str
    timestamp: datetime


@router.get(
    "/live",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
)
async def liveness_check() -> HealthResponse:
    """
    Check whether the application process is alive.

    This endpoint does not depend on database availability.
    """

    return HealthResponse(
        status="ok",
        application=settings.app_name,
        version=settings.app_version,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/ready")
async def readiness_check():
    """
    Check whether the application is ready to serve requests.

    Readiness requires a successful PostgreSQL connection.
    """

    database_available = await check_database_connection()

    if not database_available:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "not_ready",
                "application": settings.app_name,
                "database": "unavailable",
            },
        )

    return {
        "status": "ready",
        "application": settings.app_name,
        "database": "connected",
    }