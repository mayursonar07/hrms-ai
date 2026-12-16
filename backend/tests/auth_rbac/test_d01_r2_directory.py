from uuid import uuid4

import pytest
from conftest import CEO_CTX, CEO_ID, auth
from sqlalchemy.exc import DBAPIError

from app.modules.auth_rbac import directory, service
from app.modules.auth_rbac.errors import (
    DirectoryValidationError,
    ForbiddenError,
    LastCeoError,
    SingleHolderError,
)


async def _create(db, **kwargs):
    session = await db.ctx_session(CEO_CTX)
    async with session:
        return await service.create_employee(session, CEO_CTX, **kwargs)


async def test_job_roles_are_seeded_data(db) -> None:
    async with db.session() as session:
        roles = await directory.load_role_defs(session)
    assert set(roles) == {
        "software_developer",
        "software_tester",
        "engineering_manager",
        "engineering_head",
        "hr_staff",
        "hr_head",
        "ceo",
    }
    assert roles["ceo"].single_holder and not roles["hr_staff"].single_holder


async def test_unknown_role_and_no_role_rejected(db, org) -> None:
    with pytest.raises(DirectoryValidationError, match="Unknown job role"):
        await _create(db, name="x", manager_id=org.mgr1, job_roles=["wizard"])
    with pytest.raises(DirectoryValidationError, match="at least one"):
        await _create(db, name="x", manager_id=org.mgr1, job_roles=[])


async def test_manager_rules(db, org) -> None:
    with pytest.raises(DirectoryValidationError, match="manager is required"):
        await _create(db, name="x", manager_id=None, job_roles=["software_developer"])
    with pytest.raises(DirectoryValidationError, match="Manager must hold"):
        # a developer must report to an engineering_manager, not the head
        await _create(
            db, name="x", manager_id=org.eng_head, job_roles=["software_developer"]
        )
    with pytest.raises(DirectoryValidationError, match="Manager must hold"):
        await _create(
            db, name="x", manager_id=org.hr_head, job_roles=["engineering_manager"]
        )
    session = await db.ctx_session(CEO_CTX)
    async with session:
        with pytest.raises(DirectoryValidationError, match="no manager"):
            await service.assign_role(
                session, CEO_CTX, CEO_ID, "software_developer", manager_id=org.mgr1
            )
        # a manager on the ceo is rejected: the ceo's top role needs none


async def test_self_manager_rejected_by_database(db, org) -> None:
    with pytest.raises(DBAPIError):
        await db.owner_execute(
            "UPDATE employees SET manager_id = id WHERE id = :i", i=org.dev1
        )


async def test_reporting_cycle_rejected(db, org) -> None:
    # make mgr1 hold developer too would not make a cycle; build one directly:
    session = await db.ctx_session(CEO_CTX)
    async with session:
        await service.assign_role(session, CEO_CTX, org.mgr1, "software_developer")
    async with db.session() as session:  # still valid: top role is manager
        roles = await directory.load_role_defs(session)
        await directory.validate_employee(session, org.mgr1, roles)
    # dev1 -> mgr1 -> head; pointing mgr1 under dev1 is a cycle and a wrong line
    await db.owner_execute(
        "INSERT INTO employee_job_roles (employee_id, job_role) "
        "VALUES (:e, 'engineering_manager')",
        e=org.dev1,
    )
    await db.owner_execute(
        "UPDATE employees SET manager_id = :d WHERE id = :m", d=org.dev1, m=org.mgr1
    )
    async with db.session() as session:
        roles = await directory.load_role_defs(session)
        with pytest.raises(DirectoryValidationError):
            await directory.validate_employee(session, org.mgr1, roles)


async def test_wrong_line_for_highest_role(db, org) -> None:
    # dev1 also becomes hr_staff (same rank) -> either hr_head or manager is fine
    session = await db.ctx_session(CEO_CTX)
    async with session:
        employee = await service.assign_role(session, CEO_CTX, org.dev1, "hr_staff")
    assert employee.job_roles == ("hr_staff", "software_developer")
    # promoting to engineering_manager needs an engineering_head manager
    session = await db.ctx_session(CEO_CTX)
    async with session:
        with pytest.raises(DirectoryValidationError, match="Manager must hold"):
            await service.assign_role(session, CEO_CTX, org.dev1, "engineering_manager")
    session = await db.ctx_session(CEO_CTX)
    async with session:
        promoted = await service.assign_role(
            session, CEO_CTX, org.dev1, "engineering_manager", manager_id=org.eng_head
        )
    assert promoted.manager_id == org.eng_head


@pytest.mark.parametrize("role", ["hr_head", "engineering_head", "ceo"])
async def test_second_single_holder_rejected_by_service_and_database(
    db, org, role
) -> None:
    with pytest.raises(SingleHolderError):
        await _create(db, name="dup", manager_id=CEO_ID, job_roles=[role])
    with pytest.raises(DBAPIError):
        await db.owner_execute(
            "INSERT INTO employee_job_roles (employee_id, job_role) VALUES (:e, :r)",
            e=org.dev3,
            r=role,
        )


async def test_transfer_is_atomic_and_moves_reports(db, org) -> None:
    new_head = await _create(
        db, name="new", manager_id=org.eng_head, job_roles=["engineering_manager"]
    )
    session = await db.ctx_session(CEO_CTX)
    async with session:  # the old head must keep a role to step down into
        await service.assign_role(session, CEO_CTX, org.eng_head, "engineering_manager")
    session = await db.ctx_session(CEO_CTX)
    async with session:
        result = await service.transfer_role(
            session,
            CEO_CTX,
            "engineering_head",
            org.eng_head,
            new_head.id,
            from_new_manager_id=new_head.id,
        )
    assert "engineering_head" in result.job_roles and result.manager_id == CEO_ID
    async with db.session() as session:
        holders = (
            (
                await session.execute(
                    directory.text(
                        "SELECT employee_id FROM employee_job_roles "
                        "WHERE job_role = 'engineering_head'"
                    )
                )
            )
            .scalars()
            .all()
        )
        old = await directory.get_employee(session, org.eng_head)
        mgr1 = await directory.get_employee(session, org.mgr1)
    assert holders == [new_head.id]
    assert old.manager_id == new_head.id
    assert mgr1.manager_id == new_head.id


async def test_failed_transfer_leaves_single_holder(db, org) -> None:
    session = await db.ctx_session(CEO_CTX)
    async with session:
        with pytest.raises(DirectoryValidationError):
            # old holder would have no role and a bad manager -> whole thing fails
            await service.transfer_role(
                session, CEO_CTX, "hr_head", org.hr_head, org.dev1, org.dev3
            )
    async with db.session() as session:
        holder = (
            (
                await session.execute(
                    directory.text(
                        "SELECT employee_id FROM employee_job_roles "
                        "WHERE job_role = 'hr_head'"
                    )
                )
            )
            .scalars()
            .all()
        )
    assert holder == [org.hr_head]


async def test_cannot_remove_or_transfer_the_only_ceo(db, org) -> None:
    session = await db.ctx_session(CEO_CTX)
    async with session:
        with pytest.raises(LastCeoError):
            await service.remove_role(session, CEO_CTX, CEO_ID, "ceo")
    session = await db.ctx_session(CEO_CTX)
    async with session:
        with pytest.raises(LastCeoError):
            await service.transfer_role(
                session, CEO_CTX, "ceo", CEO_ID, org.hr_head, org.hr_head
            )
    with pytest.raises(DBAPIError):
        await db.owner_execute("DELETE FROM employee_job_roles WHERE job_role = 'ceo'")


async def test_employee_can_hold_several_roles(db, org) -> None:
    session = await db.ctx_session(CEO_CTX)
    async with session:
        employee = await service.assign_role(
            session, CEO_CTX, org.tester, "software_developer"
        )
    assert employee.job_roles == ("software_developer", "software_tester")
    async with db.session() as session:
        assert (
            await directory.get_employee(session, org.tester)
        ).job_roles == employee.job_roles


async def test_non_ceo_cannot_assign_or_remove_roles(db, org) -> None:
    hr_ctx = org.ctx("hr_head", "hr_head")
    for ctx in (hr_ctx, org.ctx("mgr1", "engineering_manager")):
        session = await db.ctx_session(ctx)
        async with session:
            with pytest.raises(ForbiddenError):
                await service.assign_role(session, ctx, org.dev1, "software_tester")
        session = await db.ctx_session(ctx)
        async with session:
            with pytest.raises(ForbiddenError):
                await service.remove_role(session, ctx, org.dev1, "software_developer")


async def test_directory_records_preserve_fields(db) -> None:
    dept = uuid4()
    created = await _create(
        db,
        name="Dana",
        manager_id=CEO_ID,
        department_id=dept,
        job_roles=["hr_head"],
        employment_status="on_leave",
    )
    async with db.session() as session:
        stored = await directory.get_employee(session, created.id)
    assert (stored.name, stored.department_id, stored.manager_id) == (
        "Dana",
        dept,
        CEO_ID,
    )
    assert stored.employment_status == "on_leave" and stored.job_roles == ("hr_head",)


async def test_api_assign_role_and_single_holder_error(db, org, client) -> None:
    response = await client.put(
        f"/auth-rbac/employees/{org.dev1}/job-roles/hr_head", headers=auth(CEO_ID)
    )
    assert response.status_code == 409
    response = await client.put(
        f"/auth-rbac/employees/{org.dev1}/job-roles/software_tester",
        headers=auth(CEO_ID),
    )
    assert response.status_code == 200
    assert response.json()["job_roles"] == ["software_developer", "software_tester"]
    denied = await client.put(
        f"/auth-rbac/employees/{org.dev1}/job-roles/software_tester",
        headers=auth(org.hr_head),
    )
    assert denied.status_code == 403


async def test_terminated_holder_does_not_block_single_holder_role(db, org) -> None:
    await db.owner_execute(
        "UPDATE employees SET employment_status = 'terminated' WHERE id = :i",
        i=org.hr_head,
    )
    # history is kept, but the role is no longer held by an active person
    rows = await db.owner_execute(
        "SELECT active FROM employee_job_roles WHERE employee_id = :i", i=org.hr_head
    )
    assert [r.active for r in rows] == [False]
    new_head = await _create(
        db, name="new hr head", manager_id=CEO_ID, job_roles=["hr_head"]
    )
    assert new_head.job_roles == ("hr_head",)
    # the old holder cannot come back while the new one is active
    with pytest.raises(DBAPIError):
        await db.owner_execute(
            "UPDATE employees SET employment_status = 'active' WHERE id = :i",
            i=org.hr_head,
        )


async def test_ceo_cannot_be_terminated(db) -> None:
    with pytest.raises(DBAPIError):
        await db.owner_execute(
            "UPDATE employees SET employment_status = 'terminated' WHERE id = :i",
            i=CEO_ID,
        )
