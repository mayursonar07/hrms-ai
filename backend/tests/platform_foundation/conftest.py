import os
from collections.abc import AsyncIterator, Iterator

import pytest
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.core.database import dispose_engine

TEST_DATABASE_URL_VAR = "TEST_DATABASE_URL"
DEFAULT_TEST_DATABASE_URL = (
    "postgresql+asyncpg://hrms:hrms-local-only@localhost:55432/hrms_test"
)


@pytest.fixture
def test_database_url() -> str:
    url = os.environ.get(TEST_DATABASE_URL_VAR, DEFAULT_TEST_DATABASE_URL)
    name = make_url(url).database or ""
    if not name.endswith("_test"):
        pytest.exit(
            f"Refusing to run: {TEST_DATABASE_URL_VAR} must point at a dedicated "
            "test database whose name ends in '_test'.",
            returncode=2,
        )
    return url


@pytest.fixture
async def db_env(
    test_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[None]:
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    get_settings.cache_clear()
    await dispose_engine()
    yield
    await dispose_engine()
    get_settings.cache_clear()


@pytest.fixture
def clean_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pytest.TempPathFactory
) -> Iterator[None]:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)  # no stray .env file
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
