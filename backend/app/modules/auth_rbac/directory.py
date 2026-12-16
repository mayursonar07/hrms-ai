"""Employee directory reads and the reporting-line rules."""

from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth_rbac.errors import DirectoryValidationError


@dataclass(frozen=True)
class RoleDef:
    code: str
    rank: int
    single_holder: bool
    reports_to_role: str | None


@dataclass(frozen=True)
class Employee:
    id: UUID
    name: str
    department_id: UUID | None
    manager_id: UUID | None
    employment_status: str
    job_roles: tuple[str, ...] = field(default_factory=tuple)


async def load_role_defs(session: AsyncSession) -> dict[str, RoleDef]:
    rows = await session.execute(
        text("SELECT code, rank, single_holder, reports_to_role FROM job_roles")
    )
    return {r.code: RoleDef(*r) for r in rows}


async def get_employee(session: AsyncSession, employee_id: UUID) -> Employee | None:
    row = (
        await session.execute(
            text(
                "SELECT id, name, department_id, manager_id, employment_status "
                "FROM employees WHERE id = :id"
            ),
            {"id": employee_id},
        )
    ).first()
    if row is None:
        return None
    roles = await session.execute(
        text(
            "SELECT job_role FROM employee_job_roles "
            "WHERE employee_id = :id AND active ORDER BY job_role"
        ),
        {"id": employee_id},
    )
    return Employee(*row, job_roles=tuple(roles.scalars()))


async def direct_report_ids(session: AsyncSession, employee_id: UUID) -> list[UUID]:
    rows = await session.execute(
        text("SELECT id FROM employees WHERE manager_id = :id"), {"id": employee_id}
    )
    return list(rows.scalars())


async def _creates_cycle(
    session: AsyncSession, employee_id: UUID, manager_id: UUID
) -> bool:
    """True if walking up from the manager reaches the employee."""
    result = await session.execute(
        text(
            """
            WITH RECURSIVE up AS (
                SELECT id, manager_id FROM employees WHERE id = :manager
                UNION
                SELECT e.id, e.manager_id FROM employees e
                JOIN up ON e.id = up.manager_id
            )
            SELECT EXISTS (SELECT 1 FROM up WHERE id = :employee)
            """
        ),
        {"manager": manager_id, "employee": employee_id},
    )
    return bool(result.scalar_one())


async def validate_employee(
    session: AsyncSession, employee_id: UUID, roles: dict[str, RoleDef]
) -> None:
    """Raise DirectoryValidationError if the record breaks the r2 rules."""
    employee = await get_employee(session, employee_id)
    if employee is None:
        raise DirectoryValidationError("Employee does not exist")
    if not employee.job_roles:
        raise DirectoryValidationError("An employee needs at least one job role")
    unknown = [r for r in employee.job_roles if r not in roles]
    if unknown:
        raise DirectoryValidationError(f"Unknown job role: {unknown[0]}")

    top_rank = max(roles[r].rank for r in employee.job_roles)
    required = {
        roles[r].reports_to_role
        for r in employee.job_roles
        if roles[r].rank == top_rank and roles[r].reports_to_role
    }
    if not required:  # the top role is the ceo
        if employee.manager_id is not None:
            raise DirectoryValidationError("The ceo has no manager")
        return
    if employee.manager_id is None:
        raise DirectoryValidationError("A reporting manager is required")
    if employee.manager_id == employee.id:
        raise DirectoryValidationError("An employee cannot report to themselves")
    manager = await get_employee(session, employee.manager_id)
    if manager is None or not required & set(manager.job_roles):
        raise DirectoryValidationError(
            "Manager must hold one of: " + ", ".join(sorted(required))
        )
    if await _creates_cycle(session, employee.id, employee.manager_id):
        raise DirectoryValidationError("Reporting lines cannot form a cycle")
