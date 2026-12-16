import asyncio

from fastapi import APIRouter, Response, status
from sqlalchemy import text

from app.core.database import get_engine

router = APIRouter(prefix="/health", tags=["health"])

READINESS_TIMEOUT_SECONDS = 3


async def _ping_database() -> None:
    async with get_engine().connect() as connection:
        await connection.execute(text("SELECT 1"))


@router.get("/live")
async def live() -> dict[str, str]:
    """Process liveness only; never touches the database."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(response: Response) -> dict[str, str]:
    """Ready only when the database answers; failures return a generic message."""
    try:
        await asyncio.wait_for(_ping_database(), READINESS_TIMEOUT_SECONDS)
    except Exception:
        # Never echo the driver error: it can contain host and user details.
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable", "detail": "Database is not reachable."}
    return {"status": "ok"}
