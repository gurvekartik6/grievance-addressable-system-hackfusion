# ruff: noqa: B008
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.schemas.citizen import DraftCreate
from backend.app.services import civic_access as svc

router = APIRouter()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Assisted(Strict):
    code: str = Field(min_length=32, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    draft: DraftCreate


class Evidence(Strict):
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    landmark: str = Field("", max_length=180)
    photo: str | None = Field(None, min_length=1, max_length=200000)
    evidence_stage: Literal["before", "after", "general"] = "general"
    consent: Literal[True]

    @field_validator("consent", mode="before")
    @classmethod
    def explicit_consent(cls, value):
        if value is not True:
            raise ValueError("Explicit consent required")
        return value

    @model_validator(mode="after")
    def validate_pair(self):
        if (self.latitude is None) != (self.longitude is None) or (
            self.latitude is None and not self.landmark and not self.photo
        ):
            raise ValueError("Provide paired coordinates, landmark or photo")
        return self


class Transfer(Strict):
    version: int = Field(ge=1)
    category_id: UUID
    reason: Literal["incorrect_department", "incorrect_category", "jurisdiction_mismatch"]


class Decision(Strict):
    decision: Literal["accept", "reject", "cancel"]


@router.post("/citizen/assisted-consent")
async def consent(actor=Depends(principal), db=Depends(get_db_session)):
    return await svc.issue_consent(db, actor)


@router.dele...[truncated]