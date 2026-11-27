
from typing import cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.types import ExceptionHandler

from backend.app.core.exceptions import AppException
from backend.app.core.logging import get_logger
from backend.app.schemas.error import ErrorResponse

logger = get_logger(__name__)


async def app_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle expected application exceptions."""

    if not isinstance(exc, AppException):
        raise TypeError("Expected an AppException")

    request_id = getattr(request.state, "request_id", None)

    response = ErrorResponse(
        code=exc.code,
        message=exc.message,
        details=exc.details,
        request_id=request_id,
    )

    return JSONResponse(
        status_code=exc.status_code,
        content=response.model_dump(),
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Handle invalid API request data."""

    request_id = getattr(request.state, "request_id", None)

    response = ErrorResponse(
        code="REQUEST_VALIDATION_ERROR",
        message="The request contains invalid data.",
        details={"errors": [{"loc": e["loc"], "type": e["type"]} for e in exc.errors()]},
        request_id=request_id,
    )

    return JSONResponse(
        status_code=422,
        content=response.model_dump(mode="json"),
    )


async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle unexpected internal application errors."""

    request_id = getattr(request.state, "request_id", None)

    logger.exception(
        "Unhandled application exception",
        extra={"request_id": request_id},
    )

    response = ErrorResponse(
        code="INTERNAL_SERVER_ERROR",
        message="An unexpected error occurred.",
        request_id=request_id,
    )

    return JSONResponse(
        status_code=500,
        content=response.model_dump(),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers."""

    app.add_exception_handler(
        AppException,
        app_exception_handler,
    )

    app.add_exception_handler(
        RequestValidationError,
        cast(ExceptionHandler, validation_exception_handler),
    )

    app.add_exception_handler(
        Exception,
        unexpected_exception_handler,
    )
