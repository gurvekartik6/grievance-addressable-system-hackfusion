
from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    """Standard API error response."""

    success: bool = False
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None
