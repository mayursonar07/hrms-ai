import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
MIGRATION_TEST = (
    "backend/tests/platform_foundation/test_d02_r1_migrations.py"
    "::test_api_startup_does_not_run_migrations"
)


@pytest.fixture(scope="module")
def compose() -> dict:
    if shutil.which("docker") is None:
        pytest.skip("docker CLI is not available")
    result = subprocess.run(
        ["docker", "compose", "config", "--format", "json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        pytest.skip(f"docker compose config failed: {result.stderr.strip()}")
    return json.loads(result.stdout)


def test_postgres_image_is_pgvector_pg16_with_a_pinned_version(compose: dict) -> None:
    image = compose["services"]["postgres"]["image"]

    name, _, tag = image.partition(":")
    assert name == "pgvector/pgvector"
    assert re.fullmatch(r"\d+\.\d+\.\d+-pg16", tag), f"tag is not pinned: {tag}"


def test_migrate_runs_once_by_default_and_does_not_restart(compose: dict) -> None:
    migrate = compose["services"]["migrate"]

    assert not migrate.get("profiles")
    assert migrate["command"] == ["alembic", "upgrade", "head"]
    assert migrate.get("restart", "no") == "no"
    assert migrate["depends_on"]["postgres"]["condition"] == "service_healthy"


def test_backend_starts_only_after_database_and_migrations_succeed(
    compose: dict,
) -> None:
    depends_on = compose["services"]["backend"]["depends_on"]

    assert depends_on["postgres"]["condition"] == "service_healthy"
    assert depends_on["migrate"]["condition"] == "service_completed_successfully"


def test_compose_database_is_separate_from_the_test_database(compose: dict) -> None:
    env = compose["services"]["postgres"]["environment"]

    assert not env["POSTGRES_DB"].endswith("_test")


def test_fixtures_refuse_a_database_that_is_not_a_test_database() -> None:
    env = {
        **os.environ,
        "TEST_DATABASE_URL": "postgresql+asyncpg://u:p@localhost:5432/hrms",
    }
    result = subprocess.run(
        [sys.executable, "-m", "pytest", MIGRATION_TEST, "-p", "no:cacheprovider"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 2
    assert "Refusing to run" in result.stdout + result.stderr


def test_database_tests_use_postgresql_never_sqlite() -> None:
    tests_dir = REPO_ROOT / "backend" / "tests"
    this_file = Path(__file__).name
    offenders = [
        str(path.relative_to(REPO_ROOT))
        for path in tests_dir.rglob("*.py")
        if path.name != this_file and "sqlite" in path.read_text().lower()
    ]

    assert offenders == []
