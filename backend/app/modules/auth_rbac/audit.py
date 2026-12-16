"""Audit trail for sensitive HR operations. Secrets are never stored."""

import json
import re
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth_rbac.identity import RequestContext

_SECRET_KEY = re.compile(
    r"token|secret|password|passwd|authorization|credential|api[_-]?key|bearer",
    re.IGNORECASE,
)


def sanitize(value: Any) -> Any:
    """Drop any key that looks like a credential, at any depth."""
    if isinstance(value, dict):
        return {k: sanitize(v) for k, v in value.items() if not _SECRET_KEY.search(k)}
    if isinstance(value, list | tuple):
        return [sanitize(v) for v in value]
    if isinstance(value, UUID):
        return str(value)
    return value


async def record(
    session: AsyncSession,
    ctx: RequestContext,
    *,
    action: str,
    area: str,
    target_employee_id: UUID | None,
    outcome: str,
    detail: dict[str, Any] | None = None,
) -> None:
    """Add an audit event to the current transaction."""
    await session.execute(
        text(
            """
            INSERT INTO audit_events
                (actor_id, actor_job_roles, action, area, target_employee_id,
                 outcome, detail)
            VALUES (:actor, :roles, :action, :area, :target, :outcome,
                    CAST(:detail AS jsonb))
            """
        ),
        {
            "actor": ctx.user_id,
            "roles": sorted(ctx.job_roles),
            "action": action,
            "area": area,
            "target": target_employee_id,
            "outcome": outcome,
            "detail": json.dumps(sanitize(detail or {})),
        },
    )
