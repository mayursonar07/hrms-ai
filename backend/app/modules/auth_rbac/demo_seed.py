"""Demo people for local development: one login for every job role.

Run with `./scripts/dev.sh seed-demo`. Safe to run again: existing usernames
are skipped. Refuses a non-local database unless --force is given.
"""

import argparse
import asyncio
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.core.database import dispose_engine, get_session_factory
from app.modules.auth_rbac import accounts, service
from app.modules.auth_rbac.identity import RequestContext, bind_identity

CEO_ID = UUID("00000000-0000-0000-0000-00000000ce00")
CEO_CTX = RequestContext(CEO_ID, frozenset({"ceo"}))
DEFAULT_PASSWORD = "Demo-Pass-2026"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "postgres", "db"}

# username, display name, job roles, manager's username (None = reports to the ceo)
PEOPLE: list[tuple[str, str, list[str], str | None]] = [
    ("eng.head", "Elena Head", ["engineering_head"], None),
    ("hr.head", "Hari Head", ["hr_head"], None),
    ("eng.manager1", "Maya Manager", ["engineering_manager"], "eng.head"),
    ("eng.manager2", "Marco Manager", ["engineering_manager"], "eng.head"),
    ("hr.staff", "Hana Staff", ["hr_staff"], "hr.head"),
    ("dev1", "Dev One", ["software_developer"], "eng.manager1"),
    ("dev2", "Dev Two", ["software_developer"], "eng.manager1"),
    ("tester1", "Tess Tester", ["software_tester"], "eng.manager1"),
    ("dev3", "Dev Three", ["software_developer"], "eng.manager2"),
    (
        "dev.tester",
        "Dana Both",
        ["software_developer", "software_tester"],
        "eng.manager2",
    ),
]


async def _existing(username: str) -> UUID | None:
    async with get_session_factory()() as session:
        return (
            await session.execute(
                text(
                    "SELECT employee_id FROM employee_credentials WHERE username = :u"
                ),
                {"u": username},
            )
        ).scalar()


async def _no_forced_change(employee_id: UUID) -> None:
    async with get_session_factory()() as session:
        await session.execute(
            text(
                "UPDATE employee_credentials SET must_change_password = false "
                "WHERE employee_id = :e"
            ),
            {"e": employee_id},
        )
        await session.commit()


async def seed(password: str) -> list[tuple[str, str, str]]:
    ids: dict[str, UUID] = {"ceo": CEO_ID}
    created: list[tuple[str, str, str]] = []

    if await _existing("ceo") is None:
        async with get_session_factory()() as session:
            await accounts.write_credentials(session, CEO_ID, "ceo", password)
            await session.commit()
        await _no_forced_change(CEO_ID)
    created.append(("ceo", "CEO", "ceo"))

    for username, name, roles, manager in PEOPLE:
        found = await _existing(username)
        if found is None:
            async with get_session_factory()() as session:
                await bind_identity(session, CEO_ID)
                employee = await service.create_employee(
                    session,
                    CEO_CTX,
                    name=name,
                    manager_id=ids.get(manager or "ceo"),
                    job_roles=roles,
                    username=username,
                    temporary_password=password,
                )
            found = employee.id
            await _no_forced_change(found)
        ids[username] = found
        created.append((username, name, ", ".join(roles)))
    return created


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--password", default=DEFAULT_PASSWORD)
    parser.add_argument("--force", action="store_true", help="allow a non-local DB")
    args = parser.parse_args()

    host = make_url(get_settings().database_url).host
    if host not in LOCAL_HOSTS and not args.force:
        raise SystemExit(f"Refusing to seed demo logins into non-local host {host!r}")
    try:
        rows = await seed(args.password)
    finally:
        await dispose_engine()
    print(f"{'USERNAME':<14} {'NAME':<14} ROLES")
    for username, name, roles in rows:
        print(f"{username:<14} {name:<14} {roles}")
    print(f"\nPassword for every account above: {args.password}")


if __name__ == "__main__":
    asyncio.run(main())
