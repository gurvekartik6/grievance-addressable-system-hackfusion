
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.exceptions import (
    BusinessRuleViolationException,
    ConflictException,
    ResourceNotFoundException,
)
from backend.app.models.registry import Department
from backend.app.core.department_names import normalize_department_name
from backend.app.repositories.department_repository import DepartmentRepository
from backend.app.schemas.department import (
    DepartmentCreate,
    DepartmentUpdate,
)


class DepartmentService:
    """Business logic for department management."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = DepartmentRepository(session)

    async def create_department(
        self,
        department_data: DepartmentCreate,
    ) -> Department:
        """Create a department with business-rule enforcement."""

        normalized_code = department_data.code.strip().upper()
        normalized_name = normalize_department_name(department_data.name)

        if not normalized_code or not normalized_name:
            raise BusinessRuleViolationException(
                message="Department code and name cannot be empty."
            )

        try:
            async with self.session.begin():
                existing = await self.repository.get_by_code(
                    normalized_code
                )

                if existing:
                    raise ConflictException(
                        "A department with this code already exists."
                    )

                if await self.repository.get_active_by_name(normalized_name):
                    raise ConflictException("A department with this name already exists. Select the existing department instead.")

                payload = department_data.model_dump()

                payload["code"] = normalized_code
                payload["name"] = normalized_name

                # This platform uses simulated department contacts.
                payload["is_active"] = True
                payload["is_real_contact"] = False

                department = await self.repository.create(payload)

            return department

        except IntegrityError as exc:
            raise ConflictException(
                "Department data conflicts with an existing record."
            ) from exc

    async def get_department(
        self,
        department_id: UUID,
    ) -> Department:
        """Retrieve a department by ID."""

        department = await self.repository.get_by_id(department_id)

        if department is None:
            raise ResourceNotFoundException(
                resource="Department",
                resource_id=str(department_id),
            )

        return department

    async def list_departments(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[Department], int]:
        """List departments with pagination and filtering."""

        if page < 1:
            raise BusinessRuleViolationException(
                message="Page must be greater than zero."
            )

        if not 1 <= page_size <= 100:
            raise BusinessRuleViolationException(
                message="Page size must be between 1 and 100."
            )

        return await self.repository.list_departments(
            page=page,
            page_size=page_size,
            search=search,
            is_active=is_active,
        )

    async def update_department(
        self,
        department_id: UUID,
        update_data: DepartmentUpdate,
    ) -> Department:
        """Update permitted department fields."""

        changes = update_data.model_dump(exclude_unset=True)

        if not changes:
            raise BusinessRuleViolationException(
                message="At least one field must be provided."
            )

        if "name" in changes:
            if changes["name"] is None or not changes["name"].strip():
                raise BusinessRuleViolationException(
                    message="Department name cannot be empty."
                )

            changes["name"] = normalize_department_name(changes["name"])

        if "is_active" in changes and changes["is_active"] is None:
            raise BusinessRuleViolationException(
                message="Department active status cannot be null."
            )

        try:
            async with self.session.begin():
                department = await self.repository.get_by_id(
                    department_id, for_update=True
                )

                if department is None:
                    raise ResourceNotFoundException(
                        resource="Department",
                        resource_id=str(department_id),
                    )

                if changes.get('is_active', department.is_active) and await self.repository.get_active_by_name(
                    changes.get('name', department.name), exclude_id=department_id
                ):
                    raise ConflictException("A department with this name already exists. Select the existing department instead.")

                department = await self.repository.update(
                    department,
                    changes,
                )

            return department

        except IntegrityError as exc:
            raise ConflictException(
                "Department update conflicts with existing database records."
            ) from exc
