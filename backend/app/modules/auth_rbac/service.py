"""Directory writes. Only holders of directory:write (the ceo) may call them."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth_rbac import accounts, audit, directory
from app.modules.auth_rbac.directory import Employee, RoleDef
from app.modules.auth_rbac.errors import (
    AuthRbacError,
    DirectoryValidationError,
    LastCeoError,
    NotFoundError,
    SingleHolderError,
)
from app.modules.auth_rbac.identity import RequestContext
from app.modules.auth_rbac.permissions import authorize

CEO_ROLE = "ceo"


async def _require_employee(session: AsyncSession, employee_id: UUID) -> Employee:
    employee = await directory.get_employee(session, employee_id)
    if employee is None:
        raise NotFoundError("Employee not found")
    return employee


async def _check_holder_free(
    session: AsyncSession, role: RoleDef, employee_id: UUID
) -> None:
    if not role.single_holder:
        return
    holder = (
        await session.execute(
            text(
                "SELECT employee_id FROM employee_job_roles "
                "WHERE job_role = :r AND active"
            ),
            {"r": role.code},
        )
    ).scalar()
    if holder is not None and holder != employee_id:
        raise SingleHolderError(f"{role.code} already has an active holder")


async def _add_role(
    session: AsyncSession, roles: dict[str, RoleDef], employee_id: UUID, code: str
) -> None:
    if code not in roles:
        raise DirectoryValidationError(f"Unknown job role: {code}")
    await _check_holder_free(session, roles[code], employee_id)
    await session.execute(
        text(
            "INSERT INTO employee_job_roles (employee_id, job_role) "
            "VALUES (:e, :r) ON CONFLICT DO NOTHING"
        ),
        {"e": employee_id, "r": code},
    )


async def _validate_with_reports(
    session: AsyncSession, roles: dict[str, RoleDef], *employee_ids: UUID
) -> None:
    for employee_id in employee_ids:
        await directory.validate_employee(session, employee_id, roles)
        for report_id in await directory.direct_report_ids(session, employee_id):
            await directory.validate_employee(session, report_id, roles)


async def _run(session: AsyncSession, work) -> Employee | None:
    """Commit on success; roll everything back on any failure."""
    try:
        result = await work()
        await session.commit()
        return result
    except IntegrityError as exc:
        await session.rollback()
        if "uq_single_holder_role" in str(exc.orig):
            raise SingleHolderError("That role already has an active holder") from None
        if "ceo role cannot be changed" in str(exc.orig):
            raise LastCeoError("The ceo role cannot be changed") from None
        raise DirectoryValidationError("Invalid directory change") from None
    except AuthRbacError:
        await session.rollback()
        raise
    except Exception:
        await session.rollback()
        raise


async def create_employee(
    session: AsyncSession,
    ctx: RequestContext,
    *,
    name: str,
    manager_id: UUID | None,
    job_roles: list[str],
    department_id: UUID | None = None,
    employment_status: str = "active",
    username: str | None = None,
    temporary_password: str | None = None,
) -> Employee:
    await authorize(session, ctx, "directory", "write", None, {"op": "create"})
    if (username is None) != (temporary_password is None):
        await session.rollback()
        raise DirectoryValidationError(
            "Send both username and temporary_password, or neither"
        )

    async def work() -> Employee:
        roles = await directory.load_role_defs(session)
        if not job_roles:
            raise DirectoryValidationError("An employee needs at least one job role")
        employee_id = (
            await session.execute(
                text(
                    "INSERT INTO employees (name, department_id, manager_id, "
                    "employment_status) VALUES (:n, :d, :m, :s) RETURNING id"
                ),
                {
                    "n": name,
                    "d": department_id,
                    "m": manager_id,
                    "s": employment_status,
                },
            )
        ).scalar_one()
        for code in job_roles:
            await _add_role(session, roles, employee_id, code)
        await directory.validate_employee(session, employee_id, roles)
        await audit.record(
            session,
            ctx,
            action="job_role.assign",
            area="directory",
            target_employee_id=employee_id,
            outcome="allowed",
            detail={"before": [], "after": sorted(set(job_roles))},
        )
        if username is not None and temporary_password is not None:
            login_name = await accounts.write_credentials(
                session, employee_id, username, temporary_password
            )
            await audit.record(
                session,
                ctx,
                action="credentials.set",
                area="directory",
                target_employee_id=employee_id,
                outcome="allowed",
                detail={"username": login_name},
            )
        return await _require_employee(session, employee_id)

    return await _run(session, work)  # type: ignore[return-value]


async def assign_role(
    session: AsyncSession,
    ctx: RequestContext,
    employee_id: UUID,
    role: str,
    manager_id: UUID | None = None,
) -> Employee:
    await authorize(
        session, ctx, "directory", "write", employee_id, {"op": "assign", "role": role}
    )

    async def work() -> Employee:
        roles = await directory.load_role_defs(session)
        before = await _require_employee(session, employee_id)
        await _add_role(session, roles, employee_id, role)
        if manager_id is not None:
            await session.execute(
                text("UPDATE employees SET manager_id = :m WHERE id = :e"),
                {"m": manager_id, "e": employee_id},
            )
        await _validate_with_reports(session, roles, employee_id)
        after = await _require_employee(session, employee_id)
        await audit.record(
            session,
            ctx,
            action="job_role.assign",
            area="directory",
            target_employee_id=employee_id,
            outcome="allowed",
            detail={"before": list(before.job_roles), "after": list(after.job_roles)},
        )
        return after

    return await _run(session, work)  # type: ignore[return-value]


async def remove_role(
    session: AsyncSession,
    ctx: RequestContext,
    employee_id: UUID,
    role: str,
    manager_id: UUID | None = None,
) -> Employee:
    await authorize(
        session, ctx, "directory", "write", employee_id, {"op": "remove", "role": role}
    )

    async def work() -> Employee:
        roles = await directory.load_role_defs(session)
        if role == CEO_ROLE:
            raise LastCeoError("The ceo role cannot be removed")
        before = await _require_employee(session, employee_id)
        if role not in before.job_roles:
            raise DirectoryValidationError("Employee does not hold that role")
        await session.execute(
            text(
                "DELETE FROM employee_job_roles "
                "WHERE employee_id = :e AND job_role = :r"
            ),
            {"e": employee_id, "r": role},
        )
        if manager_id is not None:
            await session.execute(
                text("UPDATE employees SET manager_id = :m WHERE id = :e"),
                {"m": manager_id, "e": employee_id},
            )
        await _validate_with_reports(session, roles, employee_id)
        after = await _require_employee(session, employee_id)
        await audit.record(
            session,
            ctx,
            action="job_role.remove",
            area="directory",
            target_employee_id=employee_id,
            outcome="allowed",
            detail={"before": list(before.job_roles), "after": list(after.job_roles)},
        )
        return after

    return await _run(session, work)  # type: ignore[return-value]


async def transfer_role(
    session: AsyncSession,
    ctx: RequestContext,
    role: str,
    from_id: UUID,
    to_id: UUID,
    from_new_manager_id: UUID,
) -> Employee:
    """Move a single-holder role in one transaction: never two holders.

    The new holder takes the old holder's manager and direct reports that
    report through this role. The old holder keeps their other roles and
    must be given a new valid manager.
    """
    await authorize(
        session,
        ctx,
        "directory",
        "write",
        to_id,
        {"op": "transfer", "role": role, "from": from_id, "to": to_id},
    )

    async def work() -> Employee:
        roles = await directory.load_role_defs(session)
        if role not in roles or not roles[role].single_holder:
            raise DirectoryValidationError(
                "Only single-holder roles can be transferred"
            )
        if role == CEO_ROLE:
            raise LastCeoError("The ceo role cannot be changed")
        if from_id == to_id:
            raise DirectoryValidationError("Choose a different employee")
        old = await _require_employee(session, from_id)
        new = await _require_employee(session, to_id)
        if role not in old.job_roles:
            raise DirectoryValidationError("The current holder does not hold that role")
        reports = await directory.direct_report_ids(session, from_id)

        await session.execute(
            text(
                "DELETE FROM employee_job_roles "
                "WHERE employee_id = :e AND job_role = :r"
            ),
            {"e": from_id, "r": role},
        )
        await _add_role(session, roles, to_id, role)
        await session.execute(
            text("UPDATE employees SET manager_id = :m WHERE id = :e"),
            {"m": old.manager_id, "e": to_id},
        )
        await session.execute(
            text("UPDATE employees SET manager_id = :m WHERE id = :e"),
            {"m": from_new_manager_id, "e": from_id},
        )
        for report_id in reports:
            if report_id != to_id:
                await session.execute(
                    text("UPDATE employees SET manager_id = :m WHERE id = :e"),
                    {"m": to_id, "e": report_id},
                )
        await _validate_with_reports(session, roles, from_id, to_id)
        after_new = await _require_employee(session, to_id)
        after_old = await _require_employee(session, from_id)
        await audit.record(
            session,
            ctx,
            action="job_role.transfer",
            area="directory",
            target_employee_id=to_id,
            outcome="allowed",
            detail={
                "role": role,
                "before": {"holder": from_id, "to_roles": list(new.job_roles)},
                "after": {"holder": to_id, "from_roles": list(after_old.job_roles)},
            },
        )
        return after_new

    return await _run(session, work)  # type: ignore[return-value]
