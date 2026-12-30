
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# --------------------------------------------------
# Department schemas
# --------------------------------------------------

class DepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=180)
    description: str | None = None
    jurisdiction_code: str | None = Field(default=None, max_length=100)


class DepartmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = None
    jurisdiction_code: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None


class DepartmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None
    jurisdiction_code: str | None
    is_active: bool
    is_real_contact: bool
    created_at: datetime
    updated_at: datetime


class DepartmentListResponse(BaseModel):
    items: list[DepartmentResponse]
    total: int
    page: int
    page_size: int
    pages: int


# --------------------------------------------------
# Officer schemas
# --------------------------------------------------

class OfficerCreate(BaseModel):
    user_id: UUID
    employee_code: str | None = Field(default=None, max_length=80)
    designation: str | None = Field(default=None, max_length=160)
    skills: list[str] = Field(default_factory=list)
    max_active_workload: int = Field(default=20, ge=0)


class OfficerUpdate(BaseModel):
    designation: str | None = Field(default=None, max_length=160)
    skills: list[str] | None = None
    max_active_workload: int | None = Field(default=None, ge=0)
    is_available: bool | None = None


class DepartmentMembershipCreate(BaseModel):
    user_id: UUID
    membership_role: str = Field(default="officer", min_length=2, max_length=60)
    is_primary: bool = False