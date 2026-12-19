"""Login accounts, sessions and tokens (auth-rbac D-05).

Two kinds of callers use this module:
- Sign-in, refresh and logout run on a plain session: nobody is identified yet.
- Account changes run on a session bound to the caller (row-level security),
  so credential tables are touched inside `owner_scope`, which briefly steps
  out of the low-privilege role. Those tables are never granted to it.
"""

import hashlib
import secrets
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import UUID

import jwt
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth_rbac import audit, directory, passwords
from app.modules.auth_rbac.errors import (
    AccountLockedError,
    AuthenticationError,
    DirectoryValidationError,
    NotFoundError,
    UsernameTakenError,
)
from app.modules.auth_rbac.identity import (
    APP_DB_ROLE,
    RequestContext,
    get_auth_settings,
    load_job_roles,
)
from app.modules.auth_rbac.permissions import authorize

ACCESS_TTL_SECONDS = 15 * 60
SESSION_TTL_HOURS = 8
MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15
BAD_LOGIN = "Invalid username or password"


@dataclass(frozen=True)
class Tokens:
    access_token: str
    refresh_token: str
    expires_in: int
    must_change_password: bool


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_access_token(
    employee_id: UUID, session_id: UUID, department_id: UUID | None
) -> str:
    now = int(time.time())
    claims = {
        "sub": str(employee_id),
        "sid": str(session_id),
        "iat": now,
        "exp": now + ACCESS_TTL_SECONDS,
    }
    if department_id:
        claims["department_id"] = str(department_id)
    return jwt.encode(claims, get_auth_settings().jwt_secret, algorithm="HS256")


@asynccontextmanager
async def owner_scope(session: AsyncSession):
    """Run a few statements as the table owner, then return to the app role."""
    bound = "identity_bound" in session.info
    await session.execute(text("RESET ROLE"))
    try:
        yield
    finally:
        if bound:
            await session.execute(text(f"SET LOCAL ROLE {APP_DB_ROLE}"))


async def _roles_ctx(session: AsyncSession, employee_id: UUID) -> RequestContext:
    return RequestContext(employee_id, await load_job_roles(session, employee_id))


async def _can_sign_in(session: AsyncSession, employee_id: UUID) -> bool:
    status = (
        await session.execute(
            text("SELECT employment_status FROM employees WHERE id = :id"),
            {"id": employee_id},
        )
    ).scalar()
    roles = await load_job_roles(session, employee_id)
    return status is not None and status != "terminated" and bool(roles)


async def _start_session(
    session: AsyncSession, employee_id: UUID, must_change: bool
) -> Tokens:
    refresh = secrets.token_urlsafe(32)
    row = (
        await session.execute(
            text(
                "INSERT INTO auth_sessions (employee_id, refresh_hash, expires_at) "
                "VALUES (:e, :h, now() + make_interval(hours => :ttl)) "
                "RETURNING id"
            ),
            {"e": employee_id, "h": hash_token(refresh), "ttl": SESSION_TTL_HOURS},
        )
    ).scalar_one()
    department = (
        await session.execute(
            text("SELECT department_id FROM employees WHERE id = :id"),
            {"id": employee_id},
        )
    ).scalar()
    return Tokens(
        issue_access_token(employee_id, row, department),
        refresh,
        ACCESS_TTL_SECONDS,
        must_change,
    )


async def login(session: AsyncSession, username: str, password: str) -> Tokens:
    name = passwords.normalize_username(username)
    row = (
        await session.execute(
            text(
                "SELECT employee_id, password_hash, must_change_password, "
                "failed_attempts, (locked_until > now()) AS locked "
                "FROM employee_credentials WHERE username = :u FOR UPDATE"
            ),
            {"u": name},
        )
    ).first()
    if row is None:
        passwords.verify_password(password, passwords.DUMMY_HASH)
        raise AuthenticationError(BAD_LOGIN)
    ctx = await _roles_ctx(session, row.employee_id)
    if row.locked:
        await session.rollback()
        raise AccountLockedError("Too many attempts. Try again later")

    ok = passwords.verify_password(password, row.password_hash)
    if ok and await _can_sign_in(session, row.employee_id):
        await session.execute(
            text(
                "UPDATE employee_credentials SET failed_attempts = 0, "
                "locked_until = NULL WHERE employee_id = :e"
            ),
            {"e": row.employee_id},
        )
        tokens = await _start_session(
            session, row.employee_id, row.must_change_password
        )
        await audit.record(
            session, ctx, action="login", area="auth",
            target_employee_id=row.employee_id, outcome="allowed",
        )  # fmt: skip
        await session.commit()
        return tokens

    attempts = row.failed_attempts + 1
    lock = attempts >= MAX_FAILED_ATTEMPTS
    await session.execute(
        text(
            "UPDATE employee_credentials SET failed_attempts = :a, "
            "locked_until = CASE WHEN :lock THEN now() + make_interval(mins => :m) "
            "ELSE locked_until END WHERE employee_id = :e"
        ),
        {
            "a": 0 if lock else attempts,
            "lock": lock,
            "m": LOCK_MINUTES,
            "e": row.employee_id,
        },
    )
    await audit.record(
        session, ctx, action="login", area="auth",
        target_employee_id=row.employee_id, outcome="denied",
        detail={"locked": lock},
    )  # fmt: skip
    await session.commit()
    raise AuthenticationError(BAD_LOGIN)


async def refresh(session: AsyncSession, refresh_token: str | None) -> Tokens:
    if not refresh_token:
        raise AuthenticationError("Invalid or expired credentials")
    digest = hash_token(refresh_token)
    row = (
        await session.execute(
            text(
                "SELECT s.id, s.employee_id, s.refresh_hash = :h AS current, "
                "(s.revoked_at IS NULL AND s.expires_at > now()) AS live, "
                "c.must_change_password "
                "FROM auth_sessions s "
                "LEFT JOIN employee_credentials c ON c.employee_id = s.employee_id "
                "WHERE s.refresh_hash = :h OR s.previous_refresh_hash = :h "
                "FOR UPDATE OF s"
            ),
            {"h": digest},
        )
    ).first()
    if row is None or not row.live:
        raise AuthenticationError("Invalid or expired credentials")
    if not row.current or not await _can_sign_in(session, row.employee_id):
        # An already-swapped token came back: treat it as stolen, end the session.
        await session.execute(
            text("UPDATE auth_sessions SET revoked_at = now() WHERE id = :id"),
            {"id": row.id},
        )
        await session.commit()
        raise AuthenticationError("Invalid or expired credentials")

    new_refresh = secrets.token_urlsafe(32)
    await session.execute(
        text(
            "UPDATE auth_sessions SET previous_refresh_hash = refresh_hash, "
            "refresh_hash = :n WHERE id = :id"
        ),
        {"n": hash_token(new_refresh), "id": row.id},
    )
    department = (
        await session.execute(
            text("SELECT department_id FROM employees WHERE id = :id"),
            {"id": row.employee_id},
        )
    ).scalar()
    await session.commit()
    return Tokens(
        issue_access_token(row.employee_id, row.id, department),
        new_refresh,
        ACCESS_TTL_SECONDS,
        bool(row.must_change_password),
    )


async def logout(session: AsyncSession, refresh_token: str | None) -> None:
    """End the session behind a refresh cookie. Always succeeds quietly."""
    if not refresh_token:
        return
    digest = hash_token(refresh_token)
    row = (
        await session.execute(
            text(
                "UPDATE auth_sessions SET revoked_at = now() "
                "WHERE (refresh_hash = :h OR previous_refresh_hash = :h) "
                "AND revoked_at IS NULL RETURNING employee_id"
            ),
            {"h": digest},
        )
    ).first()
    if row is not None:
        await audit.record(
            session,
            await _roles_ctx(session, row.employee_id),
            action="logout", area="auth",
            target_employee_id=row.employee_id, outcome="allowed",
        )  # fmt: skip
    await session.commit()


async def change_password(
    session: AsyncSession, ctx: RequestContext, current: str, new: str
) -> None:
    async with owner_scope(session):
        row = (
            await session.execute(
                text(
                    "SELECT username, password_hash FROM employee_credentials "
                    "WHERE employee_id = :e FOR UPDATE"
                ),
                {"e": ctx.user_id},
            )
        ).first()
        if row is None or not passwords.verify_password(current, row.password_hash):
            await session.rollback()
            raise DirectoryValidationError("Current password is incorrect")
        problem = passwords.password_problem(new, row.username)
        if problem:
            await session.rollback()
            raise DirectoryValidationError(problem)
        await session.execute(
            text(
                "UPDATE employee_credentials SET password_hash = :h, "
                "must_change_password = false, failed_attempts = 0, "
                "locked_until = NULL, updated_at = now() WHERE employee_id = :e"
            ),
            {"h": passwords.hash_password(new), "e": ctx.user_id},
        )
        await session.execute(
            text(
                "UPDATE auth_sessions SET revoked_at = now() "
                "WHERE employee_id = :e AND revoked_at IS NULL "
                "AND id IS DISTINCT FROM :sid"
            ),
            {"e": ctx.user_id, "sid": ctx.session_id},
        )
    await audit.record(
        session, ctx, action="password.change", area="auth",
        target_employee_id=ctx.user_id, outcome="allowed",
    )  # fmt: skip
    await session.commit()


async def write_credentials(
    session: AsyncSession, employee_id: UUID, username: str, temporary_password: str
) -> str:
    """Create or reset an employee's login. The caller has already authorized."""
    name = passwords.normalize_username(username)
    if not passwords.USERNAME_RE.match(name):
        raise DirectoryValidationError(
            "Username must be 3-64 characters: a-z, 0-9, dot, underscore, dash"
        )
    problem = passwords.password_problem(temporary_password, name)
    if problem:
        raise DirectoryValidationError(problem)
    async with owner_scope(session):
        taken = (
            await session.execute(
                text(
                    "SELECT employee_id FROM employee_credentials WHERE username = :u"
                ),
                {"u": name},
            )
        ).scalar()
        if taken is not None and taken != employee_id:
            raise UsernameTakenError("That username is already taken")
        await session.execute(
            text(
                "INSERT INTO employee_credentials "
                "(employee_id, username, password_hash, must_change_password) "
                "VALUES (:e, :u, :h, true) "
                "ON CONFLICT (employee_id) DO UPDATE SET username = :u, "
                "password_hash = :h, must_change_password = true, "
                "failed_attempts = 0, locked_until = NULL, updated_at = now()"
            ),
            {
                "e": employee_id,
                "u": name,
                "h": passwords.hash_password(temporary_password),
            },
        )
        await session.execute(
            text(
                "UPDATE auth_sessions SET revoked_at = now() "
                "WHERE employee_id = :e AND revoked_at IS NULL"
            ),
            {"e": employee_id},
        )
    return name


async def set_credentials(
    session: AsyncSession,
    ctx: RequestContext,
    employee_id: UUID,
    username: str,
    temporary_password: str,
) -> str:
    """Add or reset a login for an existing employee (directory:write only)."""
    await authorize(
        session, ctx, "directory", "write", employee_id, {"op": "credentials"}
    )
    if await directory.get_employee(session, employee_id) is None:
        raise NotFoundError("Employee not found")
    try:
        name = await write_credentials(
            session, employee_id, username, temporary_password
        )
        await audit.record(
            session, ctx, action="credentials.set", area="directory",
            target_employee_id=employee_id, outcome="allowed",
            detail={"username": name},
        )  # fmt: skip
        await session.commit()
        return name
    except Exception:
        await session.rollback()
        raise
