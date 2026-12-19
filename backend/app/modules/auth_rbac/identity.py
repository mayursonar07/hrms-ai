"""Verified identity: JWT proves the user, the directory supplies job roles."""

from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, Request
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.modules.auth_rbac.errors import AuthenticationError, ForbiddenError

APP_DB_ROLE = "hrms_app"
# Until a temporary password is changed, only these calls work.
PASSWORD_CHANGE_PATHS = frozenset(
    {"/auth-rbac/me", "/auth-rbac/logout", "/auth-rbac/change-password"}
)


class AuthSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    jwt_secret: str = Field(min_length=32)
    # Set COOKIE_SECURE=true when the site is served over HTTPS.
    cookie_secure: bool = False


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()  # type: ignore[call-arg]


@dataclass(frozen=True)
class RequestContext:
    """Server-created identity passed to services and agent tools."""

    user_id: UUID
    job_roles: frozenset[str]
    department_id: UUID | None = None
    session_id: UUID | None = None
    must_change_password: bool = False


_BIND_SQL = (
    text(f"SET LOCAL ROLE {APP_DB_ROLE}"),
    text("SELECT set_config('app.user_id', :user_id, true)"),
)


async def bind_identity(session: AsyncSession, user_id: UUID) -> None:
    """Run this session's transactions as the low-privilege role with the
    caller's identity, so row-level security applies. Re-applied on every new
    transaction (commit and rollback end the previous one)."""
    params = {"user_id": str(user_id)}
    if "identity_bound" not in session.info:

        @event.listens_for(session.sync_session, "after_begin")
        def _apply(_session, _transaction, connection) -> None:
            connection.execute(_BIND_SQL[0])
            connection.execute(_BIND_SQL[1], params)

        session.info["identity_bound"] = True
    if session.in_transaction():
        await session.execute(_BIND_SQL[0])
        await session.execute(_BIND_SQL[1], params)


async def load_job_roles(session: AsyncSession, user_id: UUID) -> frozenset[str]:
    result = await session.execute(
        text(
            "SELECT job_role FROM employee_job_roles WHERE employee_id = :id AND active"
        ),
        {"id": user_id},
    )
    return frozenset(result.scalars())


def _bearer_token(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AuthenticationError("Missing bearer token")
    return token


async def get_request_context(
    request: Request, session: Annotated[AsyncSession, Depends(get_session)]
) -> RequestContext:
    """Build the context from the verified JWT and the live directory.

    Roles are read on every request, so role changes apply immediately and
    nothing in the body, query, or prompt can change who the caller is.
    """
    try:
        claims = jwt.decode(
            _bearer_token(request),
            get_auth_settings().jwt_secret,
            algorithms=["HS256"],  # never let the token choose the algorithm
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError:
        raise AuthenticationError("Invalid or expired credentials") from None
    try:
        user_id = UUID(str(claims["sub"]))
        department = claims.get("department_id")
        department_id = UUID(str(department)) if department else None
    except (KeyError, ValueError):
        raise AuthenticationError("Invalid or expired credentials") from None

    row = (
        await session.execute(
            text("SELECT employment_status FROM employees WHERE id = :id"),
            {"id": user_id},
        )
    ).first()
    roles = await load_job_roles(session, user_id)
    if row is None or row.employment_status == "terminated" or not roles:
        raise AuthenticationError("Invalid or expired credentials")

    # Tokens from a sign-in carry a session id; ending the session ends the token.
    session_id: UUID | None = None
    if claims.get("sid") is not None:
        try:
            session_id = UUID(str(claims["sid"]))
        except ValueError:
            raise AuthenticationError("Invalid or expired credentials") from None
        live = (
            await session.execute(
                text(
                    "SELECT 1 FROM auth_sessions WHERE id = :s AND employee_id = :e "
                    "AND revoked_at IS NULL AND expires_at > now()"
                ),
                {"s": session_id, "e": user_id},
            )
        ).first()
        if live is None:
            raise AuthenticationError("Invalid or expired credentials")

    must_change = (
        await session.execute(
            text(
                "SELECT must_change_password FROM employee_credentials "
                "WHERE employee_id = :e"
            ),
            {"e": user_id},
        )
    ).scalar()
    if must_change and request.url.path not in PASSWORD_CHANGE_PATHS:
        raise ForbiddenError("Password change required")

    await bind_identity(session, user_id)
    return RequestContext(user_id, roles, department_id, session_id, bool(must_change))
