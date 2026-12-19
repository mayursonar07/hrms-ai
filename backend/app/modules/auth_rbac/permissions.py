"""Permissions belong to job roles: area + action + scope, loaded from data."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth_rbac import audit
from app.modules.auth_rbac.errors import ForbiddenError
from app.modules.auth_rbac.identity import RequestContext

SCOPE_ORDER = {"self": 1, "direct_reports": 2, "subtree": 3, "all": 4}
# Areas whose access is not audited when a non-privileged role is allowed.
OPEN_AREAS = frozenset({"policy"})


async def effective_scope(
    session: AsyncSession, ctx: RequestContext, area: str, action: str
) -> str | None:
    """Union of the caller's roles; the widest scope wins. No deny rules."""
    result = await session.execute(
        text(
            "SELECT scope FROM role_permissions "
            "WHERE job_role = ANY(:roles) AND area = :area AND action = :action"
        ),
        {"roles": sorted(ctx.job_roles), "area": area, "action": action},
    )
    scopes = list(result.scalars())
    return max(scopes, key=SCOPE_ORDER.__getitem__) if scopes else None


async def _in_subtree(session: AsyncSession, root: UUID, target: UUID) -> bool:
    result = await session.execute(
        text(
            """
            WITH RECURSIVE sub AS (
                SELECT id FROM employees WHERE manager_id = :root
                UNION
                SELECT e.id FROM employees e JOIN sub s ON e.manager_id = s.id
            )
            SELECT EXISTS (SELECT 1 FROM sub WHERE id = :target)
            """
        ),
        {"root": root, "target": target},
    )
    return bool(result.scalar_one())


async def can(
    session: AsyncSession,
    ctx: RequestContext,
    area: str,
    action: str,
    target_id: UUID | None = None,
) -> bool:
    """Application-layer check; the database runs the same rules in RLS."""
    if action == "approve" and target_id == ctx.user_id:
        return False
    scope = await effective_scope(session, ctx, area, action)
    if scope is None:
        return False
    if scope == "all":
        return True
    if target_id is None:
        return False
    if target_id == ctx.user_id:
        return True
    if scope == "direct_reports":
        row = await session.execute(
            text("SELECT 1 FROM employees WHERE id = :t AND manager_id = :m"),
            {"t": target_id, "m": ctx.user_id},
        )
        return row.first() is not None
    if scope == "subtree":
        return await _in_subtree(session, ctx.user_id, target_id)
    return False


async def authorize(
    session: AsyncSession,
    ctx: RequestContext,
    area: str,
    action: str,
    target_id: UUID | None = None,
    detail: dict | None = None,
) -> None:
    """Check access and audit it.

    A denial is audited and committed before ForbiddenError is raised, so the
    event survives the request's rollback. An allowed event joins the caller's
    transaction (and so commits or rolls back with the work it describes).
    """
    allowed = await can(session, ctx, area, action, target_id)
    privileged = await _has_privileged_role(session, ctx)
    if not allowed or (privileged and area not in OPEN_AREAS):
        await audit.record(
            session,
            ctx,
            action=action,
            area=area,
            target_employee_id=target_id,
            outcome="allowed" if allowed else "denied",
            detail=detail,
        )
    if not allowed:
        await session.commit()
        raise ForbiddenError(f"Not allowed to {action} {area}")


async def _has_privileged_role(session: AsyncSession, ctx: RequestContext) -> bool:
    result = await session.execute(
        text(
            "SELECT EXISTS (SELECT 1 FROM job_roles "
            "WHERE code = ANY(:roles) AND privileged)"
        ),
        {"roles": sorted(ctx.job_roles)},
    )
    return bool(result.scalar_one())


async def capabilities(session: AsyncSession, ctx: RequestContext) -> list[dict]:
    """What the caller may do, for the portal: widest scope per area and action."""
    result = await session.execute(
        text(
            "SELECT area, action, scope FROM role_permissions "
            "WHERE job_role = ANY(:roles)"
        ),
        {"roles": sorted(ctx.job_roles)},
    )
    widest: dict[tuple[str, str], str] = {}
    for area, action, scope in result:
        key = (area, action)
        if key not in widest or SCOPE_ORDER[scope] > SCOPE_ORDER[widest[key]]:
            widest[key] = scope
    return [
        {"area": a, "action": act, "scope": sc}
        for (a, act), sc in sorted(widest.items())
    ]
