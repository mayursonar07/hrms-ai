import os
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

import jwt
import pytest
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from alembic import command
from app.core.config import get_settings
from app.core.database import get_session
from app.modules.auth_rbac import service
from app.modules.auth_rbac.identity import (
    RequestContext,
    bind_identity,
    get_auth_settings,
)
from app.modules.auth_rbac.router import router

DEFAULT_TEST_DATABASE_URL = (
    "postgresql+asyncpg://hrms:hrms-local-only@localhost:55432/hrms_test"
)
ALEMBIC_CONFIG = Path(__file__).resolve().parents[2] / "alembic.ini"
JWT_SECRET = "test-secret-test-secret-test-secret-123"
CEO_ID = UUID("00000000-0000-0000-0000-00000000ce00")
CEO_CTX = RequestContext(CEO_ID, frozenset({"ceo"}))


def _upgrade(connection: Connection) -> None:
    config = Config(str(ALEMBIC_CONFIG))
    config.attributes["connection"] = connection
    command.upgrade(config, "head")


@dataclass
class Db:
    engine: object
    factory: async_sessionmaker[AsyncSession]

    def session(self) -> AsyncSession:
        return self.factory()

    async def ctx_session(self, ctx: RequestContext) -> AsyncSession:
        """A session running as the app role with this identity (RLS applies)."""
        session = self.factory()
        await bind_identity(session, ctx.user_id)
        return session

    async def owner_execute(self, sql: str, **params):
        async with self.engine.begin() as connection:  # type: ignore[attr-defined]
            return await connection.execute(text(sql), params)


@pytest.fixture
async def db(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Db]:
    url = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)
    if not (make_url(url).database or "").endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must point at a database ending in '_test'")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("JWT_SECRET", JWT_SECRET)
    get_settings.cache_clear()
    get_auth_settings.cache_clear()

    schema = f"auth_rbac_test_{uuid4().hex}"
    admin = create_async_engine(url)
    async with admin.begin() as connection:
        await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_async_engine(
        url, connect_args={"server_settings": {"search_path": schema}}
    )
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_upgrade)
            await connection.commit()
        yield Db(engine, async_sessionmaker(engine, expire_on_commit=False))
    finally:
        await engine.dispose()
        async with admin.begin() as connection:
            await connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        await admin.dispose()
        get_settings.cache_clear()
        get_auth_settings.cache_clear()


@dataclass
class Org:
    eng_head: UUID
    hr_head: UUID
    mgr1: UUID
    mgr2: UUID
    dev1: UUID
    dev2: UUID
    tester: UUID
    dev3: UUID
    hr_staff: UUID

    def ctx(self, name: str, *roles: str) -> RequestContext:
        return RequestContext(getattr(self, name), frozenset(roles))


@pytest.fixture
async def org(db: Db) -> Org:
    async def make(name, roles, manager):
        session = await db.ctx_session(CEO_CTX)
        async with session:
            return (
                await service.create_employee(
                    session, CEO_CTX, name=name, manager_id=manager, job_roles=roles
                )
            ).id

    eng_head = await make("eng head", ["engineering_head"], CEO_ID)
    hr_head = await make("hr head", ["hr_head"], CEO_ID)
    mgr1 = await make("mgr1", ["engineering_manager"], eng_head)
    mgr2 = await make("mgr2", ["engineering_manager"], eng_head)
    return Org(
        eng_head=eng_head,
        hr_head=hr_head,
        mgr1=mgr1,
        mgr2=mgr2,
        dev1=await make("dev1", ["software_developer"], mgr1),
        dev2=await make("dev2", ["software_developer"], mgr1),
        tester=await make("tester", ["software_tester"], mgr1),
        dev3=await make("dev3", ["software_developer"], mgr2),
        hr_staff=await make("hr staff", ["hr_staff"], hr_head),
    )


def token_for(user_id: UUID, **extra) -> str:
    import time

    claims = {"sub": str(user_id), "exp": time.time() + 600, **extra}
    return jwt.encode(claims, JWT_SECRET, algorithm="HS256")


@pytest.fixture
async def client(db: Db) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(router)

    async def _session() -> AsyncIterator[AsyncSession]:
        async with db.factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


def auth(user_id: UUID, **extra) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(user_id, **extra)}"}
