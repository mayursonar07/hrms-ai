"""auth-rbac D-05 r1: username/password login, sessions, account creation."""

from uuid import UUID

import pytest
from conftest import CEO_ID, auth

from app.modules.auth_rbac import accounts

PW = "correct-horse-battery"


async def make_login(db, user_id: UUID, username: str, must_change: bool = False):
    async with db.session() as session:
        await accounts.write_credentials(session, user_id, username, PW)
        await session.commit()
    await db.owner_execute(
        "UPDATE employee_credentials SET must_change_password = :m "
        "WHERE employee_id = :e",
        m=must_change,
        e=user_id,
    )


async def sign_in(client, username: str, password: str = PW):
    return await client.post(
        "/auth-rbac/login", json={"username": username, "password": password}
    )


def bearer(response) -> dict[str, str]:
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def test_login_gives_a_token_me_accepts_and_an_httponly_cookie(db, client, org):
    await make_login(db, org.dev1, "dev.one")
    response = await sign_in(client, "Dev.One ")  # case and spaces are ignored
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == 900
    assert body["must_change_password"] is False
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    me = await client.get("/auth-rbac/me", headers=bearer(response))
    assert me.status_code == 200
    assert me.json()["user_id"] == str(org.dev1)
    assert me.json()["job_roles"] == ["software_developer"]


async def test_failures_look_the_same(db, client, org):
    await make_login(db, org.dev1, "dev.one")
    await make_login(db, org.dev2, "dev.two")
    await db.owner_execute(
        "UPDATE employees SET employment_status = 'terminated' WHERE id = :e",
        e=org.dev2,
    )
    wrong = await sign_in(client, "dev.one", "not-the-password-1")
    unknown = await sign_in(client, "nobody.here")
    terminated = await sign_in(client, "dev.two")
    assert {wrong.status_code, unknown.status_code, terminated.status_code} == {401}
    assert wrong.json() == unknown.json() == terminated.json()
    assert wrong.json()["detail"] == "Invalid username or password"


async def test_fifth_wrong_password_locks_the_account(db, client, org):
    await make_login(db, org.dev1, "dev.one")
    for _ in range(5):
        assert (await sign_in(client, "dev.one", "wrong-password-1")).status_code == 401
    locked = await sign_in(client, "dev.one")  # the right password, still refused
    assert locked.status_code == 429
    await db.owner_execute(
        "UPDATE employee_credentials SET locked_until = now() - interval '1 second'"
    )
    assert (await sign_in(client, "dev.one")).status_code == 200


async def test_good_login_clears_the_failure_count(db, client, org):
    await make_login(db, org.dev1, "dev.one")
    for _ in range(4):
        await sign_in(client, "dev.one", "wrong-password-1")
    assert (await sign_in(client, "dev.one")).status_code == 200
    for _ in range(4):
        await sign_in(client, "dev.one", "wrong-password-1")
    assert (await sign_in(client, "dev.one")).status_code == 200


async def test_password_is_never_stored_or_returned_in_plain_text(db, client, org):
    response = await client.post(
        "/auth-rbac/employees",
        json={
            "name": "New Dev",
            "manager_id": str(org.mgr1),
            "job_roles": ["software_developer"],
            "username": "new.dev",
            "temporary_password": PW,
        },
        headers=auth(CEO_ID),
    )
    assert response.status_code == 201
    assert PW not in response.text
    stored = (
        await db.owner_execute("SELECT password_hash FROM employee_credentials")
    ).scalars()
    assert all(PW not in h and h.startswith("scrypt$") for h in stored)
    await sign_in(client, "new.dev", "wrong-password-1")
    events = await db.owner_execute("SELECT detail::text, action FROM audit_events")
    rows = events.all()
    assert {"login", "credentials.set"} <= {r.action for r in rows}
    assert all(PW not in r.detail and "wrong-password" not in r.detail for r in rows)


async def test_refresh_swaps_the_token_and_reuse_ends_the_session(db, client, org):
    await make_login(db, org.dev1, "dev.one")
    first = await sign_in(client, "dev.one")
    old_cookie = client.cookies.get("hrms_refresh")
    second = await client.post("/auth-rbac/refresh")
    assert second.status_code == 200
    assert client.cookies.get("hrms_refresh") != old_cookie
    assert (
        await client.get("/auth-rbac/me", headers=bearer(second))
    ).status_code == 200

    client.cookies.set("hrms_refresh", old_cookie)  # replay the swapped-out token
    assert (await client.post("/auth-rbac/refresh")).status_code == 401
    # The whole session is gone, including its newest tokens.
    assert (await client.get("/auth-rbac/me", headers=bearer(first))).status_code == 401
    assert (
        await client.get("/auth-rbac/me", headers=bearer(second))
    ).status_code == 401


async def test_refresh_without_cookie_is_rejected(client):
    assert (await client.post("/auth-rbac/refresh")).status_code == 401


async def test_logout_ends_the_session(db, client, org):
    await make_login(db, org.dev1, "dev.one")
    response = await sign_in(client, "dev.one")
    assert (await client.post("/auth-rbac/logout")).status_code == 204
    assert (
        await client.get("/auth-rbac/me", headers=bearer(response))
    ).status_code == 401
    assert (await client.post("/auth-rbac/refresh")).status_code == 401


async def test_temporary_password_limits_calls_until_changed(db, client, org):
    await make_login(db, org.dev1, "dev.one", must_change=True)
    response = await sign_in(client, "dev.one")
    assert response.json()["must_change_password"] is True
    headers = bearer(response)
    me = await client.get("/auth-rbac/me", headers=headers)
    assert me.status_code == 200 and me.json()["must_change_password"] is True
    blocked = await client.get(f"/auth-rbac/employees/{org.dev1}", headers=headers)
    assert blocked.status_code == 403

    too_short = await client.post(
        "/auth-rbac/change-password",
        json={"current_password": PW, "new_password": "short"},
        headers=headers,
    )
    assert too_short.status_code == 422
    wrong_current = await client.post(
        "/auth-rbac/change-password",
        json={
            "current_password": "wrong-password-1",
            "new_password": "a-new-password-1",
        },
        headers=headers,
    )
    assert wrong_current.status_code == 422  # not 401: that would sign the user out
    changed = await client.post(
        "/auth-rbac/change-password",
        json={"current_password": PW, "new_password": "a-new-password-1"},
        headers=headers,
    )
    assert changed.status_code == 204
    allowed = await client.get(f"/auth-rbac/employees/{org.dev1}", headers=headers)
    assert allowed.status_code == 200
    assert (await sign_in(client, "dev.one")).status_code == 401  # old password
    assert (await sign_in(client, "dev.one", "a-new-password-1")).status_code == 200


async def test_changing_password_ends_other_sessions(db, client, org):
    await make_login(db, org.dev1, "dev.one")
    other = await sign_in(client, "dev.one")
    current = await sign_in(client, "dev.one")
    changed = await client.post(
        "/auth-rbac/change-password",
        json={"current_password": PW, "new_password": "a-new-password-1"},
        headers=bearer(current),
    )
    assert changed.status_code == 204
    assert (await client.get("/auth-rbac/me", headers=bearer(other))).status_code == 401
    assert (
        await client.get("/auth-rbac/me", headers=bearer(current))
    ).status_code == 200


async def test_only_directory_writers_can_create_or_reset_accounts(db, client, org):
    body = {"username": "dev.one", "temporary_password": PW}
    for actor in (org.hr_head, org.eng_head, org.dev2):
        denied = await client.put(
            f"/auth-rbac/employees/{org.dev1}/credentials",
            json=body,
            headers=auth(actor),
        )
        assert denied.status_code == 403
    created = await client.put(
        f"/auth-rbac/employees/{org.dev1}/credentials", json=body, headers=auth(CEO_ID)
    )
    assert created.status_code == 200
    assert (await sign_in(client, "dev.one")).json()["must_change_password"] is True


async def test_reset_ends_sessions_and_unlocks(db, client, org):
    await make_login(db, org.dev1, "dev.one")
    response = await sign_in(client, "dev.one")
    reset = await client.put(
        f"/auth-rbac/employees/{org.dev1}/credentials",
        json={"username": "dev.one", "temporary_password": "another-temp-pass-1"},
        headers=auth(CEO_ID),
    )
    assert reset.status_code == 200
    assert (
        await client.get("/auth-rbac/me", headers=bearer(response))
    ).status_code == 401
    assert (await sign_in(client, "dev.one", "another-temp-pass-1")).status_code == 200


async def test_bad_usernames_and_passwords_and_duplicates_are_rejected(db, client, org):
    await make_login(db, org.dev1, "dev.one")
    url = f"/auth-rbac/employees/{org.dev2}/credentials"
    for body in (
        {"username": "dev.two", "temporary_password": "short"},
        {"username": "Bad Name!", "temporary_password": PW},
        {"username": "ab", "temporary_password": PW},
    ):
        assert (
            await client.put(url, json=body, headers=auth(CEO_ID))
        ).status_code == 422
    taken = await client.put(
        url,
        json={"username": "DEV.ONE", "temporary_password": PW},
        headers=auth(CEO_ID),
    )
    assert taken.status_code == 409
    missing = await client.put(
        "/auth-rbac/employees/00000000-0000-0000-0000-000000000001/credentials",
        json={"username": "ghost.user", "temporary_password": PW},
        headers=auth(CEO_ID),
    )
    assert missing.status_code == 404


async def test_create_employee_needs_both_username_and_password(client, org):
    response = await client.post(
        "/auth-rbac/employees",
        json={
            "name": "Half",
            "manager_id": str(org.mgr1),
            "job_roles": ["software_developer"],
            "username": "half.done",
        },
        headers=auth(CEO_ID),
    )
    assert response.status_code == 422


async def test_me_returns_capabilities_as_a_union_of_roles(db, client, org):
    await make_login(db, org.dev1, "dev.one")
    await db.owner_execute(
        "INSERT INTO employee_job_roles (employee_id, job_role) "
        "VALUES (:e, 'software_tester')",
        e=org.dev1,
    )
    me = (await client.get("/auth-rbac/me", headers=auth(org.dev1))).json()
    caps = {(c["area"], c["action"]): c["scope"] for c in me["capabilities"]}
    assert caps[("leave", "read")] == "self" and caps[("policy", "read")] == "all"
    assert ("directory", "write") not in caps

    ceo = (await client.get("/auth-rbac/me", headers=auth(CEO_ID))).json()
    ceo_caps = {(c["area"], c["action"]): c["scope"] for c in ceo["capabilities"]}
    assert ceo_caps[("directory", "write")] == "all"
    manager = (await client.get("/auth-rbac/me", headers=auth(org.mgr1))).json()
    scope = {(c["area"], c["action"]): c["scope"] for c in manager["capabilities"]}
    assert scope[("attendance", "approve")] == "direct_reports"


@pytest.mark.parametrize("path", ["/auth-rbac/change-password"])
async def test_account_endpoints_need_a_token(client, path):
    response = await client.post(
        path, json={"current_password": PW, "new_password": "a-new-password-1"}
    )
    assert response.status_code == 401


async def test_employee_list_shows_only_what_the_caller_may_see(client, org):
    everyone = await client.get("/auth-rbac/employees", headers=auth(CEO_ID))
    assert everyone.status_code == 200
    names = {e["name"] for e in everyone.json()}
    assert {"CEO", "mgr1", "dev1", "hr staff"} <= names
    assert all("password" not in str(e).lower() for e in everyone.json())

    own = await client.get("/auth-rbac/employees", headers=auth(org.dev1))
    assert [e["id"] for e in own.json()] == [str(org.dev1)]
