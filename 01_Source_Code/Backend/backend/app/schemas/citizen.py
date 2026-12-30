from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator, StrictBool


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Profile(Strict):
    full_name: str = Field(min_length=1, max_length=180)
    preferred_language: Literal["mr", "hi", "en", "gu", "te"] = "mr"


class DraftFields(Strict):
    description: str | None = Field(None, min_length=1, max_length=10000)
    locality_reference: str | None = Field(None, min_length=1, max_length=100)
    category_candidate: UUID | None = None
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def coordinates_are_paired(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Latitude and longitude must be supplied together")
        return self


class DraftCreate(Strict):
    language: Literal["mr", "hi", "en", "gu", "te"] = "mr"
    input_mode: Literal["text", "voice", "manual"] = "manual"
    transcript: str | None = Field(None, max_length=10000)
    draft_fields: DraftFields


class DraftUpdate(Strict):
    expected_draft_version: int = Field(ge=1)
    draft_fields: DraftFields


class Confirm(Strict):
    expected_draft_version: int = Field(ge=1)
    citizen_confirmed: Literal[True]
    confirmed_fields: DraftFields
    public_sharing_consent: StrictBool = False
    # The citizen conversation sends this explicit optional consent separately.
    # Accept it in the strict request contract so confirmation is not rejected
    # as an unknown field when the citizen leaves it false or opts in.
    public_photos_consent: StrictBool = False

    @field_validator("citizen_confirmed", mode="before")
    @classmethod
    def explicit_true(cls, value):
        if value is not True:
            raise ValueError("Explicit boolean confirmation required")
        return value

    @model_validator(mode="after")
    def public_photo_requires_public_summary(self):
        if self.public_photos_consent and not self.public_sharing_consent:
            raise ValueError("Public photo consent requires public summary consent")
        return self
