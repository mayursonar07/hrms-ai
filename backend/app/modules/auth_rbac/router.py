from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.modules.auth_rbac import directory, service
from app.modules.auth_rbac.errors import NotFoundError
from app.modules.auth_rbac.identity import RequestContext, get_request_context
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


@router.get("/me")
async def me(ctx: Ctx) -> dict:
    return {
        "user_id": str(ctx.user_id),
        "job_roles": sorted(ctx.job_roles),
        "department_id": str(ctx.department_id) if ctx.department_id else None,
    }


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
