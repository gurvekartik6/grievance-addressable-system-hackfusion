from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

class Profile(Strict):
    full_name: str = Field(min_length=1, max_length=180)
    preferred_language: Literal['mr','hi','en','gu','te'] = 'mr'

class DraftFields(Strict):
    description: str | None = Field(None, min_length=1, max_length=10000)
    locality_reference: str | None = Field(None, min_length=1, max_length=100)
    category_candidate: UUID | None = None

class DraftCreate(Strict):
    language: Literal['mr','hi','en','gu','te'] = 'mr'
    input_mode: Literal['text','voice','manual'] = 'manual'
    transcript: str | None = Field(None, max_length=10000)
    draft_fields: DraftFields

class DraftUpdate(Strict):
    expected_draft_version: int = Field(ge=1)
    draft_fields: DraftFields

class Confirm(Strict):
    expected_draft_version: int = Field(ge=1)
    citizen_confirmed: Literal[True]
    confirmed_fields: DraftFields

    @field_validator('citizen_confirmed', mode='before')
    @classmethod
    def explicit_true(cls, value):
        if value is not True:
            raise ValueError('Explicit boolean confirmation required')
        return value
