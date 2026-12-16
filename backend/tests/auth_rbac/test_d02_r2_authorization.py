import time

import jwt
import pytest
from conftest import CEO_CTX, CEO_ID, JWT_SECRET, auth
from sqlalchemy import text

from app.modules.auth_rbac import permissions, service
from app.modules.auth_rbac.errors import ForbiddenError

SELF_AREAS = ("attendance", "leave", "salary", "performance")


async def _scope_ok(db, ctx, area, action, target) -> tuple[bool, bool]:
    """(application check, database check) for the same question."""
    session = await db.ctx_session(ctx)
    async with session:
        app_says = await permissions.can(session, ctx, area, action, target)
        db_says = (
            await session.execute(
                text("SELECT app_scope_allows(:a, :b, :t)"),
                {"a": area, "b": action, "t": target},
            )
        ).scalar_one()
    return app_says, db_says


async def _both(db, ctx, area, action, target) -> bool:
    app_says, db_says = await _scope_ok(db, ctx, area, action, target)
    assert app_says == db_says, f"app and database disagree: {area}.{action}"
    return app_says


# ---- identity ------------------------------------------------------------


async def test_requests_without_valid_credentials_rejected(db, org, client) -> None:
    assert (await client.get("/auth-rbac/me")).status_code == 401
    bad = {"Authorization": "Bearer not.a.jwt"}
    assert (await client.get("/auth-rbac/me", headers=bad)).status_code == 401
    expired = jwt.encode(
        {"sub": str(org.dev1), "exp": time.time() - 5}, JWT_SECRET, algorithm="HS256"
    )
    headers = {"Authorization": f"Bearer {expired}"}
    assert (await client.get("/auth-rbac/me", headers=headers)).status_code == 401
    forged = jwt.encode(
        {"sub": str(CEO_ID), "exp": time.time() + 60}, "x" * 40, algorithm="HS256"
    )
    headers = {"Authorization": f"Bearer {forged}"}
    assert (await client.get("/auth-rbac/me", headers=headers)).status_code == 401
    unknown_user = auth(CEO_ID.__class__("11111111-1111-1111-1111-111111111111"))
    assert (await client.get("/auth-rbac/me", headers=unknown_user)).status_code == 401


async def test_alg_none_token_rejected(client) -> None:
    import base64
    import json

    def b64(data: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()

    token = (
        f"{b64({'alg': 'none'})}.{b64({'sub': str(CEO_ID), 'exp': time.time() + 60})}."
    )
    response = await client.get(
        "/auth-rbac/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


async def test_identity_in_payload_or_claims_cannot_change_roles(
    db, org, client
) -> None:
    headers = auth(org.dev1, roles=["ceo"], job_roles=["ceo"])
    me = await client.get("/auth-rbac/me", headers=headers)
    assert me.json()["job_roles"] == ["software_developer"]
    # unknown identity fields in a body are rejected, not trusted
    response = await client.post(
        "/auth-rbac/employees",
        headers=headers,
        json={"name": "x", "job_roles": ["ceo"], "user_id": str(CEO_ID)},
    )
    assert response.status_code == 422
    response = await client.post(
        "/auth-rbac/employees",
        headers=headers,
        json={
            "name": "x",
            "job_roles": ["software_developer"],
            "manager_id": str(org.mgr1),
        },
    )
    assert response.status_code == 403


async def test_role_change_applies_on_next_request(db, org, client) -> None:
    headers = auth(org.dev1)  # same token before and after
    assert (await client.get("/auth-rbac/me", headers=headers)).json()["job_roles"] == [
        "software_developer"
    ]
    session = await db.ctx_session(CEO_CTX)
    async with session:
        await service.assign_role(session, CEO_CTX, org.dev1, "software_tester")
    assert (await client.get("/auth-rbac/me", headers=headers)).json()["job_roles"] == [
        "software_developer",
        "software_tester",
    ]
    await db.owner_execute(
        "UPDATE employees SET employment_status = 'terminated' WHERE id = :i",
        i=org.dev1,
    )
    assert (await client.get("/auth-rbac/me", headers=headers)).status_code == 401


# ---- permission matrix (application and database must agree) ---------------


async def test_everyone_has_self_access_and_policy_read(db, org) -> None:
    for name, role in (
        ("dev1", "software_developer"),
        ("tester", "software_tester"),
        ("hr_staff", "hr_staff"),
    ):
        ctx = org.ctx(name, role)
        me = getattr(org, name)
        for area in ("attendance", "leave"):
            assert await _both(db, ctx, area, "read", me)
            assert await _both(db, ctx, area, "write", me)
        assert await _both(db, ctx, "salary", "read", me)
        assert await _both(db, ctx, "performance", "read", me)
        assert await _both(db, ctx, "performance", "write", me)
        assert await _both(db, ctx, "policy", "read", None)
        assert not await _both(db, ctx, "salary", "write", me)


async def test_developer_and_tester_have_nothing_more(db, org) -> None:
    ctx = org.ctx("dev1", "software_developer")
    for area in SELF_AREAS:
        assert not await _both(db, ctx, area, "read", org.dev2)
        assert not await _both(db, ctx, area, "read", org.mgr1)
    assert not await _both(db, ctx, "directory", "read", org.dev2)
    assert not await _both(db, ctx, "audit", "read", None)


async def test_engineering_manager_sees_direct_reports_only(db, org) -> None:
    ctx = org.ctx("mgr1", "engineering_manager")
    for area in SELF_AREAS:
        assert await _both(db, ctx, area, "read", org.dev1)
        assert not await _both(db, ctx, area, "read", org.dev3)  # other team
        assert not await _both(db, ctx, area, "read", org.eng_head)
    assert await _both(db, ctx, "attendance", "approve", org.dev1)
    assert await _both(db, ctx, "leave", "approve", org.dev1)
    assert await _both(db, ctx, "performance", "write", org.dev1)
    assert not await _both(db, ctx, "attendance", "approve", org.dev3)
    assert not await _both(db, ctx, "salary", "write", org.dev1)


async def test_engineering_head_sees_subtree_not_hr(db, org) -> None:
    ctx = org.ctx("eng_head", "engineering_head")
    for target in (org.mgr1, org.mgr2, org.dev1, org.tester, org.dev3):
        for area in SELF_AREAS:
            assert await _both(db, ctx, area, "read", target)
    assert await _both(db, ctx, "leave", "approve", org.dev3)
    for target in (org.hr_head, org.hr_staff, CEO_ID):
        for area in SELF_AREAS:
            assert not await _both(db, ctx, area, "read", target)


async def test_hr_staff_reads_attendance_and_leave_only(db, org) -> None:
    ctx = org.ctx("hr_staff", "hr_staff")
    for target in (org.dev1, org.mgr2, CEO_ID):
        assert await _both(db, ctx, "attendance", "read", target)
        assert await _both(db, ctx, "leave", "read", target)
        assert not await _both(db, ctx, "salary", "read", target)
        assert not await _both(db, ctx, "performance", "read", target)
        assert not await _both(db, ctx, "attendance", "write", target)
        assert not await _both(db, ctx, "leave", "approve", target)


async def test_hr_head_reads_and_writes_everything_but_cannot_assign_roles(
    db, org
) -> None:
    ctx = org.ctx("hr_head", "hr_head")
    for area in SELF_AREAS:
        assert await _both(db, ctx, area, "read", org.dev1)
        assert await _both(db, ctx, area, "write", org.dev1)
    assert await _both(db, ctx, "directory", "read", org.dev1)
    assert await _both(db, ctx, "leave", "approve", org.dev1)
    assert not await _both(db, ctx, "directory", "write", org.dev1)
    assert not await _both(db, ctx, "audit", "read", None)
    session = await db.ctx_session(ctx)
    async with session:
        with pytest.raises(ForbiddenError):
            await service.assign_role(session, ctx, org.dev1, "software_tester")


async def test_ceo_can_do_everything_except_approve_own(db, org) -> None:
    for area in (*SELF_AREAS, "directory", "policy", "audit"):
        for action in ("read", "write", "approve"):
            expected = not (action == "approve")  # target is the ceo themself
            assert await _both(db, CEO_CTX, area, action, CEO_ID) == expected
            assert await _both(db, CEO_CTX, area, action, org.dev1)


async def test_multiple_roles_get_union_and_never_more(db, org) -> None:
    session = await db.ctx_session(CEO_CTX)
    async with session:
        await service.assign_role(session, CEO_CTX, org.mgr1, "hr_staff")
    both = org.ctx("mgr1", "engineering_manager", "hr_staff")
    assert await _both(db, both, "attendance", "read", org.dev3)  # hr_staff: all
    assert await _both(db, both, "salary", "read", org.dev1)  # manager: reports
    assert not await _both(db, both, "salary", "read", org.dev3)  # neither
    assert not await _both(db, both, "attendance", "write", org.dev3)
    scope = await _effective(db, both, "attendance", "read")
    assert scope == "all"  # widest wins


async def _effective(db, ctx, area, action):
    async with db.session() as session:
        return await permissions.effective_scope(session, ctx, area, action)


async def test_no_one_can_approve_their_own_entry(db, org) -> None:
    ctx = org.ctx("mgr1", "engineering_manager")
    assert not await _both(db, ctx, "attendance", "approve", org.mgr1)
    assert not await _both(db, CEO_CTX, "leave", "approve", CEO_ID)
    hr = org.ctx("hr_head", "hr_head")
    assert not await _both(db, hr, "leave", "approve", org.hr_head)


# ---- database layer on its own -----------------------------------------------


async def test_database_blocks_out_of_scope_rows_without_app_check(db, org) -> None:
    async def visible(ctx):
        session = await db.ctx_session(ctx)
        async with session:
            rows = await session.execute(text("SELECT id FROM employees"))
            return set(rows.scalars())

    assert await visible(org.ctx("dev1", "software_developer")) == {org.dev1}
    assert await visible(org.ctx("mgr1", "engineering_manager")) == {
        org.mgr1,
        org.dev1,
        org.dev2,
        org.tester,
    }
    assert org.hr_head not in await visible(org.ctx("eng_head", "engineering_head"))
    assert len(await visible(org.ctx("hr_staff", "hr_staff"))) == 10
    assert len(await visible(CEO_CTX)) == 10


async def test_database_blocks_writes_even_if_application_skips_check(db, org) -> None:
    ctx = org.ctx("hr_head", "hr_head")
    session = await db.ctx_session(ctx)
    async with session:
        updated = await session.execute(
            text("UPDATE employees SET name = 'hacked' WHERE id = :i"), {"i": org.dev1}
        )
        assert updated.rowcount == 0
        with pytest.raises(Exception, match="row-level security"):
            await session.execute(
                text(
                    "INSERT INTO employee_job_roles (employee_id, job_role) "
                    "VALUES (:i, 'software_tester')"
                ),
                {"i": org.dev1},
            )


async def test_database_blocks_everything_without_identity(db, org) -> None:
    async with db.session() as session:
        await session.execute(text("SET LOCAL ROLE hrms_app"))
        rows = await session.execute(text("SELECT id FROM employees"))
        assert rows.all() == []


async def test_endpoints_are_served_by_the_real_application(db, org) -> None:
    from httpx import ASGITransport, AsyncClient

    from app.core.database import get_session
    from app.main import app

    async def _session():
        async with db.factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as real:
            assert (await real.get("/auth-rbac/me")).status_code == 401
            me = await real.get("/auth-rbac/me", headers=auth(org.mgr1))
            assert me.json()["job_roles"] == ["engineering_manager"]
            assert (await real.get("/health")).status_code == 200
    finally:
        app.dependency_overrides.pop(get_session, None)
