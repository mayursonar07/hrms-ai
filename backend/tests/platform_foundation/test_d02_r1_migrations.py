from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import command
from app.core.config import get_settings

BACKEND_DIR = Path(__file__).resolve().parents[2]
ALEMBIC_CONFIG = BACKEND_DIR / "alembic.ini"


def _upgrade(connection: Connection) -> None:
    config = Config(str(ALEMBIC_CONFIG))
    config.attributes["connection"] = connection
    command.upgrade(config, "head")


async def _tables_in_current_schema(connection) -> tuple[str, ...]:
    result = await connection.execute(
        text(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = current_schema()
            ORDER BY table_name
            """
        )
    )
    return tuple(result.scalars())


async def test_api_startup_does_not_run_migrations(db_env: None) -> None:
    from app.main import app

    before = await _alembic_version_exists()
    async with app.router.lifespan_context(app):
        pass

    assert await _alembic_version_exists() == before


async def _alembic_version_exists() -> bool:
    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect() as connection:
            return (
                await connection.execute(
                    text("SELECT to_regclass('public.alembic_version')")
                )
            ).scalar_one() is not None
    finally:
        await engine.dispose()


async def test_migrations_initialize_pgvector_and_repeat_cleanly(
    test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    schema = f"migration_test_{uuid4().hex}"
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    get_settings.cache_clear()
    database_engine = create_async_engine(test_database_url)

    try:
        async with database_engine.begin() as connection:
            await connection.execute(text(f'CREATE SCHEMA "{schema}"'))

        migration_engine = create_async_engine(
            test_database_url,
            connect_args={"server_settings": {"search_path": schema}},
        )
        try:
            async with migration_engine.connect() as connection:
                assert await _tables_in_current_schema(connection) == ()

                await connection.run_sync(_upgrade)
                await connection.commit()

                first_tables = await _tables_in_current_schema(connection)
                first_revision = (
                    await connection.execute(
                        text("SELECT version_num FROM alembic_version")
                    )
                ).scalar_one()
                extension_schema = (
                    await connection.execute(
                        text(
                            """
                            SELECT namespace.nspname
                            FROM pg_extension AS extension
                            JOIN pg_namespace AS namespace
                              ON namespace.oid = extension.extnamespace
                            WHERE extension.extname = 'vector'
                            """
                        )
                    )
                ).scalar_one()
                vector_type = (
                    await connection.execute(
                        text("SELECT to_regtype(:type_name)"),
                        {"type_name": f"{extension_schema}.vector"},
                    )
                ).scalar_one()
                assert "alembic_version" in first_tables
                assert vector_type is not None
                await connection.commit()

                await connection.run_sync(_upgrade)
                await connection.commit()

                second_tables = await _tables_in_current_schema(connection)
                second_revision = (
                    await connection.execute(
                        text("SELECT version_num FROM alembic_version")
                    )
                ).scalar_one()

                assert second_tables == first_tables
                assert second_revision == first_revision
        finally:
            await migration_engine.dispose()
    finally:
        async with database_engine.begin() as connection:
            extension_schema = (
                await connection.execute(
                    text(
                        """
                        SELECT namespace.nspname
                        FROM pg_extension AS extension
                        JOIN pg_namespace AS namespace
                          ON namespace.oid = extension.extnamespace
                        WHERE extension.extname = 'vector'
                        """
                    )
                )
            ).scalar_one_or_none()
            if extension_schema == schema:
                await connection.execute(text("DROP EXTENSION vector CASCADE"))
            await connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        await database_engine.dispose()
        get_settings.cache_clear()
