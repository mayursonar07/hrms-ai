from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.modules.auth_rbac import accounts, directory, permissions, service
from app.modules.auth_rbac.errors import NotFoundError
from app.modules.auth_rbac.identity import (
    RequestContext,
    get_auth_settings,
    get_request_context,
)
from app.modules.auth_rbac.permissions import authorize

router = APIRouter(prefix="/auth-rbac", tags=["auth-rbac"])
Ctx = Annotated[RequestContext, Depends(get_request_context)]
Session = Annotated[AsyncSession, Depends(get_session)]


# Request bodies cannot carry identity: unknown fields (user_id, roles) are
# rejected, and the actor always comes from the verified token.
class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EmployeeIn(_Body):
    name: str
    manager_id: UUID | None = None
    job_roles: list[str]
    department_id: UUID | None = None
    employment_status: str = "active"
    username: str | None = None
    temporary_password: str | None = None


class AssignIn(_Body):
    manager_id: UUID | None = None


class TransferIn(_Body):
    from_employee_id: UUID
    to_employee_id: UUID
    from_new_manager_id: UUID


def _out(employee: directory.Employee) -> dict:
    return {
        "id": str(employee.id),
        "name": employee.name,
        "department_id": (
            str(employee.department_id) if employee.department_id else None
        ),
        "manager_id": str(employee.manager_id) if employee.manager_id else None,
        "employment_status": employee.employment_status,
        "job_roles": list(employee.job_roles),
    }


class LoginIn(_Body):
    username: str
    password: str


class ChangePasswordIn(_Body):
    current_password: str
    new_password: str


class CredentialsIn(_Body):
    username: str
    temporary_password: str


REFRESH_COOKIE = "hrms_refresh"


def _token_response(response: Response, tokens: accounts.Tokens) -> dict:
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        max_age=accounts.SESSION_TTL_HOURS * 3600,
        httponly=True,
        samesite="strict",
        secure=get_auth_settings().cookie_secure,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return {
        "access_token": tokens.access_token,
        "token_type": "bearer",
        "expires_in": tokens.expires_in,
        "must_change_password": tokens.must_change_password,
    }


@router.post("/login")
async def login(body: LoginIn, response: Response, session: Session) -> dict:
    return _token_response(
        response, await accounts.login(session, body.username, body.password)
    )


@router.post("/refresh")
async def refresh(
    response: Response,
    session: Session,
    hrms_refresh: Annotated[str | None, Cookie()] = None,
) -> dict:
    return _token_response(response, await accounts.refresh(session, hrms_refresh))


@router.post("/logout", status_code=204)
async def logout(
    response: Response,
    session: Session,
    hrms_refresh: Annotated[str | None, Cookie()] = None,
) -> None:
    await accounts.logout(session, hrms_refresh)
    response.delete_cookie(REFRESH_COOKIE, path="/")


@router.post("/change-password", status_code=204)
async def change_password(body: ChangePasswordIn, ctx: Ctx, session: Session) -> None:
    await accounts.change_password(
        session, ctx, body.current_password, body.new_password
    )


@router.put("/employees/{employee_id}/credentials")
async def set_credentials(
    employee_id: UUID, body: CredentialsIn, ctx: Ctx, session: Session
) -> dict:
    username = await accounts.set_credentials(
        session, ctx, employee_id, body.username, body.temporary_password
    )
    return {"employee_id": str(employee_id), "username": username}


@router.get("/me")
async def me(ctx: Ctx, session: Session) -> dict:
    return {
        "user_id": str(ctx.user_id),
        "job_roles": sorted(ctx.job_roles),
        "department_id": str(ctx.department_id) if ctx.department_id else None,
        "capabilities": await permissions.capabilities(session, ctx),
        "must_change_password": ctx.must_change_password,
    }


@router.get("/employees")
async def list_employees(ctx: Ctx, session: Session) -> list[dict]:
    """Employees the caller may see; row-level security does the filtering."""
    rows = await session.execute(
        text(
            "SELECT e.id, e.name, e.department_id, e.manager_id, "
            "e.employment_status, "
            "coalesce(array_agg(r.job_role ORDER BY r.job_role) "
            "FILTER (WHERE r.active), '{}') AS job_roles "
            "FROM employees e LEFT JOIN employee_job_roles r "
            "ON r.employee_id = e.id GROUP BY e.id ORDER BY e.name"
        )
    )
    result = [
        {
            "id": str(r.id),
            "name": r.name,
            "department_id": str(r.department_id) if r.department_id else None,
            "manager_id": str(r.manager_id) if r.manager_id else None,
            "employment_status": r.employment_status,
            "job_roles": list(r.job_roles),
        }
        for r in rows
    ]
    await session.commit()
    return result


@router.get("/employees/{employee_id}")
async def read_employee(
    employee_id: UUID,
    ctx: Ctx,
    session: Session,
) -> dict:
    if employee_id != ctx.user_id:
        await authorize(session, ctx, "directory", "read", employee_id)
    employee = await directory.get_employee(session, employee_id)
    await session.commit()
    if employee is None:
        raise NotFoundError("Employee not found")
    return _out(employee)


@router.post("/employees", status_code=201)
async def create_employee(
    body: EmployeeIn,
    ctx: Ctx,
    session: Session,
) -> dict:
    employee = await service.create_employee(session, ctx, **body.model_dump())
    return _out(employee)


@router.put("/employees/{employee_id}/job-roles/{role}")
async def assign_role(
    employee_id: UUID,
    role: str,
    ctx: Ctx,
    session: Session,
    body: AssignIn | None = None,
) -> dict:
    manager_id = body.manager_id if body else None
    return _out(await service.assign_role(session, ctx, employee_id, role, manager_id))


@router.delete("/employees/{employee_id}/job-roles/{role}")
async def remove_role(
    employee_id: UUID,
    role: str,
    ctx: Ctx,
    session: Session,
    manager_id: UUID | None = None,
) -> dict:
    return _out(await service.remove_role(session, ctx, employee_id, role, manager_id))


@router.post("/job-roles/{role}/transfer")
async def transfer_role(
    role: str,
    body: TransferIn,
    ctx: Ctx,
    session: Session,
) -> dict:
    new_holder = await service.transfer_role(
        session,
        ctx,
        role,
        body.from_employee_id,
        body.to_employee_id,
        body.from_new_manager_id,
    )
    return _out(new_holder)


@router.get("/audit-events")
async def list_audit_events(
    ctx: Ctx,
    session: Session,
) -> list[dict]:
    await authorize(session, ctx, "audit", "read", None)
    rows = await session.execute(
        text(
            "SELECT actor_id, actor_job_roles, action, area, target_employee_id, "
            "outcome, detail, created_at FROM audit_events ORDER BY created_at"
        )
    )
    await session.commit()
    return [
        {
            "actor_id": str(r.actor_id),
            "actor_job_roles": r.actor_job_roles,
            "action": r.action,
            "area": r.area,
            "target_employee_id": str(r.target_employee_id)
            if r.target_employee_id
            else None,
            "outcome": r.outcome,
            "detail": r.detail,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
