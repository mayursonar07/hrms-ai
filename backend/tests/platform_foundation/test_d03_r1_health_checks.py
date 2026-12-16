import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

SECRET_USER = "secretuser"
SECRET_PASSWORD = "s3cret-pw-xyz"


@pytest.fixture
async def api() -> AsyncClient:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


async def test_live_returns_200_without_a_database(
    api: AsyncClient, clean_env: None
) -> None:
    response = await api.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_ready_returns_200_when_database_is_reachable(
    api: AsyncClient, db_env: None
) -> None:
    response = await api.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_ready_returns_503_without_connection_details(
    api: AsyncClient, monkeypatch: pytest.MonkeyPatch, db_env: None
) -> None:
    from app.core.config import get_settings
    from app.core.database import dispose_engine

    monkeypatch.setenv(
        "DATABASE_URL",
        f"postgresql+asyncpg://{SECRET_USER}:{SECRET_PASSWORD}@127.0.0.1:1/secretdb",
    )
    get_settings.cache_clear()
    await dispose_engine()

    response = await api.get("/health/ready")

    assert response.status_code == 503
    body = response.text
    for secret in (SECRET_USER, SECRET_PASSWORD, "127.0.0.1", "secretdb"):
        assert secret not in body


async def test_ready_returns_503_when_settings_are_missing(
    api: AsyncClient, clean_env: None
) -> None:
    response = await api.get("/health/ready")

    assert response.status_code == 503
    assert "DATABASE_URL" not in response.text


async def test_health_requires_no_auth_and_returns_no_hr_data(
    api: AsyncClient, db_env: None
) -> None:
    for path in ("/health", "/health/live", "/health/ready"):
        response = await api.get(path)
        assert response.status_code == 200
        assert set(response.json()) == {"status"}


async def test_existing_health_response_is_unchanged(
    api: AsyncClient, clean_env: None
) -> None:
    response = await api.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
