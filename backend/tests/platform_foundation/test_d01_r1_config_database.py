from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import ConfigurationError, get_settings
from app.core.database import get_engine, get_session
from app.main import app as application

PASSWORD = "s3cret-pw-xyz"


async def test_missing_database_url_fails_at_application_startup(
    clean_env: None,
) -> None:
    with pytest.raises(ConfigurationError, match="DATABASE_URL"):
        async with application.router.lifespan_context(application):
            pass


@pytest.mark.parametrize(
    "bad_url",
    [
        f"not a url {PASSWORD}",
        f"mysql+pymysql://u:{PASSWORD}@h/db",
        f"postgresql+asyncpg://u:{PASSWORD}@/db",
        f"postgresql://u:{PASSWORD}@h/db",
    ],
)
def test_invalid_database_url_fails_without_password(
    clean_env: None, monkeypatch: pytest.MonkeyPatch, bad_url: str
) -> None:
    monkeypatch.setenv("DATABASE_URL", bad_url)

    with pytest.raises(ConfigurationError) as exc_info:
        get_settings()

    assert "DATABASE_URL" in str(exc_info.value)
    assert PASSWORD not in str(exc_info.value)
    assert PASSWORD not in repr(exc_info.value)


async def test_startup_fails_on_bad_settings(
    clean_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", f"mysql://u:{PASSWORD}@h/db")

    with pytest.raises(ConfigurationError) as exc_info:
        async with application.router.lifespan_context(application):
            pass

    assert PASSWORD not in str(exc_info.value)


async def test_request_session_runs_query_and_closes(db_env: None) -> None:
    app = FastAPI(lifespan=application.router.lifespan_context)
    sessions: list[AsyncSession] = []

    @app.get("/one")
    async def one(
        session: Annotated[AsyncSession, Depends(get_session)],
    ) -> dict[str, int]:
        sessions.append(session)
        result = await session.execute(text("SELECT 1"))
        return {"value": result.scalar_one()}

    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = await client.get("/one")
            second = await client.get("/one")

        pool = get_engine().pool
        assert first.json() == {"value": 1}
        assert second.json() == {"value": 1}
        assert len(sessions) == 2
        assert sessions[0] is not sessions[1]
        # Closing a session releases its connection and drops its transaction.
        assert all(not s.in_transaction() for s in sessions)
        assert pool.checkedout() == 0


async def test_single_engine_is_shared(db_env: None) -> None:
    assert get_engine() is get_engine()
