from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.registry import Department
from backend.app.core.department_names import normalized_department_name_sql, normalize_department_name


class DepartmentRepository:
    """Database operations for department management."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, department_data: dict) -> Department:
        """Create and persist a department."""

        department = Department(**department_data)

        self.session.add(department)
        await self.session.flush()

        return department

    async def get_by_id(self, department_id: UUID, *, for_update: bool = False) -> Department | None:
        """Retrieve a department by its UUID."""

        query = select(Department).where(Department.id == department_id)
        if for_update:
            query = query.with_for_update().execution_options(populate_existing=True)
        result = await self.session.execute(query)

        return result.scalar_one_or_none()

    async def get_by_code(self, code: str) -> Department | None:
        """Retrieve a department by its unique code."""

        result = await self.session.execute(
            select(Department).where(Department.code == code)
        )

        return result.scalar_one_or_none()

    async def get_active_by_name(self, name: str, *, exclude_id: UUID | None = None) -> Department | None:
        query = select(Department).where(
            Department.is_active.is_(True),
            normalized_department_name_sql(Department.name) == normalize_department_name(name).lower(),
        )
        if exclude_id is not None:
            query = query.where(Department.id != exclude_id)
        return await self.session.scalar(query.limit(1))

    async def list_departments(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[Department], int]:
        """Retrieve departments with pagination and optional filters."""

        filters = []

        if search and search.strip():
            term = search.strip()
            filters.append(
                Department.name.icontains(term, autoescape=True)
                | Department.code.icontains(term, autoescape=True)
            )

        if is_active is not None:
            filters.append(Department.is_active == is_active)

        count_query = select(func.count()).select_from(Department)

        data_query = select(Department)

        if filters:
            count_query = count_query.where(*filters)
            data_query = data_query.where(*filters)

        total_result = await self.session.execute(count_query)
        total = total_result.scalar_one()

        data_query = (
            data_query
            .order_by(Department.name.asc(), Department.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        result = await self.session.execute(data_query)

        return list(result.scalars().all()), total

    async def update(
        self,
        department: Department,
        update_data: dict,
    ) -> Department:
        """Update department fields."""

        for field, value in update_data.items():
            setattr(department, field, value)

        await self.session.flush()

        return department