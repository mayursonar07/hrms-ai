import json

from conftest import CEO_CTX, CEO_ID, auth
from sqlalchemy import text

from app.modules.auth_rbac import audit, permissions, service


async def _events(db, **where) -> list[dict]:
    clauses = " AND ".join(f"{k} = :{k}" for k in where) or "true"
    result = await db.owner_execute(
        f"SELECT * FROM audit_events WHERE {clauses} ORDER BY created_at", **where
    )
    return [dict(r._mapping) for r in result]


async def test_privileged_read_write_approve_are_audited(db, org) -> None:
    cases = [
        (org.ctx("mgr1", "engineering_manager"), "attendance", "read", org.dev1),
        (org.ctx("mgr1", "engineering_manager"), "leave", "approve", org.dev1),
        (org.ctx("eng_head", "engineering_head"), "salary", "read", org.dev3),
        (org.ctx("hr_staff", "hr_staff"), "attendance", "read", org.dev1),
        (org.ctx("hr_head", "hr_head"), "salary", "write", org.dev1),
        (CEO_CTX, "performance", "read", org.dev2),
    ]
    for ctx, area, action, target in cases:
        session = await db.ctx_session(ctx)
        async with session:
            await permissions.authorize(session, ctx, area, action, target)
            await session.commit()
        events = await _events(db, actor_id=ctx.user_id, action=action, area=area)
        assert events, f"no event for {ctx.job_roles} {area}.{action}"
        event = events[-1]
        assert event["outcome"] == "allowed"
        assert event["target_employee_id"] == target
        assert event["actor_job_roles"] == sorted(ctx.job_roles)
        assert event["created_at"] is not None


async def test_denied_attempts_are_logged_even_for_plain_roles(db, org) -> None:
    ctx = org.ctx("dev1", "software_developer")
    session = await db.ctx_session(ctx)
    async with session:
        try:
            await permissions.authorize(session, ctx, "salary", "read", org.dev2)
        except Exception:
            pass
    (event,) = await _events(db, actor_id=org.dev1)
    assert (event["outcome"], event["area"], event["action"]) == (
        "denied",
        "salary",
        "read",
    )
    assert event["target_employee_id"] == org.dev2


async def test_plain_self_access_is_not_audited(db, org) -> None:
    ctx = org.ctx("dev1", "software_developer")
    session = await db.ctx_session(ctx)
    async with session:
        await permissions.authorize(session, ctx, "salary", "read", org.dev1)
        await session.commit()
    assert await _events(db, actor_id=org.dev1) == []


async def test_role_changes_are_audited_with_before_and_after(db, org) -> None:
    session = await db.ctx_session(CEO_CTX)
    async with session:
        await service.assign_role(session, CEO_CTX, org.dev1, "software_tester")
    session = await db.ctx_session(CEO_CTX)
    async with session:
        await service.remove_role(session, CEO_CTX, org.dev1, "software_tester")
    events = await _events(db, target_employee_id=org.dev1)
    (assign,) = [e for e in events if e["action"] == "job_role.assign"][-1:]
    (remove,) = [e for e in events if e["action"] == "job_role.remove"]
    assert assign["action"] == "job_role.assign"
    assert assign["detail"]["before"] == ["software_developer"]
    assert assign["detail"]["after"] == ["software_developer", "software_tester"]
    assert remove["action"] == "job_role.remove"
    assert remove["detail"]["after"] == ["software_developer"]


async def test_transfer_records_before_and_after(db, org) -> None:
    session = await db.ctx_session(CEO_CTX)
    async with session:
        await service.assign_role(session, CEO_CTX, org.hr_head, "hr_staff")
    session = await db.ctx_session(CEO_CTX)
    async with session:
        new = await service.create_employee(
            session, CEO_CTX, name="n", manager_id=org.hr_head, job_roles=["hr_staff"]
        )
    session = await db.ctx_session(CEO_CTX)
    async with session:
        await service.transfer_role(
            session, CEO_CTX, "hr_head", org.hr_head, new.id, new.id
        )
    event = (await _events(db, action="job_role.transfer"))[0]
    assert event["detail"]["role"] == "hr_head"
    assert event["detail"]["before"]["holder"] == str(org.hr_head)
    assert event["detail"]["after"]["holder"] == str(new.id)


async def test_denied_role_change_is_logged(db, org) -> None:
    ctx = org.ctx("hr_head", "hr_head")
    session = await db.ctx_session(ctx)
    async with session:
        try:
            await service.assign_role(session, ctx, org.dev1, "software_tester")
        except Exception:
            pass
    (event,) = await _events(db, actor_id=org.hr_head, outcome="denied")
    assert (event["action"], event["area"]) == ("write", "directory")
    assert event["actor_job_roles"] == ["hr_head"]


async def test_secrets_never_reach_audit_records(db, org) -> None:
    token = "super-secret-bearer-value"
    session = await db.ctx_session(CEO_CTX)
    async with session:
        await audit.record(
            session,
            CEO_CTX,
            action="read",
            area="salary",
            target_employee_id=org.dev1,
            outcome="allowed",
            detail={
                "authorization": f"Bearer {token}",
                "nested": {"access_token": token, "api_key": token, "ok": 1},
                "items": [{"password": token, "keep": "yes"}],
            },
        )
        await session.commit()
    stored = json.dumps([e["detail"] for e in await _events(db, actor_id=CEO_ID)])
    assert token not in stored
    assert '"ok": 1' in stored and '"keep": "yes"' in stored


async def test_http_flow_audits_and_hides_token(db, org, client) -> None:
    headers = auth(org.hr_head)
    assert (
        await client.get(f"/auth-rbac/employees/{org.dev1}", headers=headers)
    ).status_code == 200
    assert (
        await client.get("/auth-rbac/audit-events", headers=headers)
    ).status_code == 403
    listing = await client.get("/auth-rbac/audit-events", headers=auth(CEO_ID))
    assert listing.status_code == 200
    events = listing.json()
    assert any(
        e["action"] == "read" and e["area"] == "directory" and e["outcome"] == "allowed"
        for e in events
    )
    assert any(e["outcome"] == "denied" and e["area"] == "audit" for e in events)
    token = headers["Authorization"].split()[1]
    assert token not in json.dumps(events)


async def test_audit_log_is_append_only_for_the_app(db, org) -> None:
    session = await db.ctx_session(CEO_CTX)
    async with session:
        await permissions.authorize(session, CEO_CTX, "salary", "read", org.dev1)
        await session.commit()
    session = await db.ctx_session(CEO_CTX)
    async with session:
        try:
            await session.execute(text("DELETE FROM audit_events"))
            raise AssertionError("delete should be denied")
        except AssertionError:
            raise
        except Exception as exc:
            assert "permission denied" in str(exc)
