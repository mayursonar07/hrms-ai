#!/usr/bin/env bash
# Deterministic development runner for Agentic HRMS.
# Guarantees execution inside .venv with proper PYTHONPATH and arguments.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

# Resolve virtual environment python and pytest
if [[ -f "$ROOT_DIR/.venv/bin/python" ]]; then
  VENV_PY="$ROOT_DIR/.venv/bin/python"
  VENV_PYTEST="$ROOT_DIR/.venv/bin/pytest"
  VENV_RUFF="$ROOT_DIR/.venv/bin/ruff"
else
  VENV_PY="$(which python3)"
  VENV_PYTEST="$(which pytest || echo '')"
  VENV_RUFF="$(which ruff || echo '')"
fi

export PYTHONPATH="$ROOT_DIR/backend:$ROOT_DIR:${PYTHONPATH:-}"

usage() {
  echo "Usage: ./scripts/dev.sh <command> [args...]"
  echo ""
  echo "Commands:"
  echo "  test [pytest-args]            Run pytest test suite (e.g. ./scripts/dev.sh test)"
  echo "  lint                          Run ruff linter check"
  echo "  gate <module-slug> <d-id>     Run spec scope gate (e.g. ./scripts/dev.sh gate platform-foundation D-01)"
  echo "  roadmap [--skip-tests]        Regenerate specs/dashboard.html roadmap"
  echo "  verify <module-slug> <d-id>   Run lint, tests, and spec gate in sequence"
  echo "  context <module-slug> <d-id>  Print only the spec context needed for one decision"
  echo "  index                         Regenerate compact specs/INDEX.json router"
  echo "  route \"<prompt>\" [args]       Rank minimal impacted decisions for a prompt"
  echo "  impact [<mod> <d-id>|--git-diff REF]  Show downstream impact, UI sync, and regression tests"
  echo "  api-types                     Export FastAPI OpenAPI schema to frontend/src/lib/api/"
  echo "  jira-batches                  Group cached In Progress Jira items into implementation batches"
  echo "  jira-spec-align --issues FILE [--base REF]  Compare specs with a Jira snapshot"
  echo "  setup [--recreate]            Create .venv (Python 3.12+) and install backend[dev]"
  echo "  db-up | db-down               Start/remove the local test PostgreSQL (port 55432)"
  echo "  migrate                       Apply database migrations (alembic upgrade head)"
  echo "  seed-demo [--password PW]     Create one demo login per job role (local DB only)"
  echo "  backend                       Migrate, then run the API on :8000 with local defaults"
  exit 1
}

if [[ $# -lt 1 ]]; then
  usage
fi

CMD="$1"
shift

case "$CMD" in
  test)
    exec "$VENV_PYTEST" -c "$ROOT_DIR/pytest.ini" "$@"
    ;;
  lint)
    exec "$VENV_RUFF" check "$ROOT_DIR" "$@"
    ;;
  gate)
    if [[ $# -lt 2 ]]; then
      echo "Error: gate requires <module-slug> and <decision-id>"
      echo "Example: ./scripts/dev.sh gate platform-foundation D-01"
      exit 2
    fi
    MODULE="$1"
    DECISION="$2"
    shift 2
    exec "$VENV_PY" "$ROOT_DIR/scripts/spec_gate.py" --module "$MODULE" --decision "$DECISION" "$@"
    ;;
  roadmap)
    "$VENV_PY" "$ROOT_DIR/scripts/generate_roadmap.py" "$@"
    "$VENV_PY" "$ROOT_DIR/scripts/spec_intel.py" index >/dev/null
    ;;
  index)
    exec "$VENV_PY" "$ROOT_DIR/scripts/spec_intel.py" index "$@"
    ;;
  route)
    exec "$VENV_PY" "$ROOT_DIR/scripts/spec_intel.py" route "$@"
    ;;
  impact)
    exec "$VENV_PY" "$ROOT_DIR/scripts/spec_intel.py" impact "$@"
    ;;
  api-types)
    mkdir -p "$ROOT_DIR/frontend/src/lib/api"
    "$VENV_PY" -c 'import json; from pathlib import Path; from app.main import app; p = Path("frontend/src/lib/api/openapi.json"); p.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8"); print(f"Wrote {p}")'
    if [[ -x "$ROOT_DIR/frontend/node_modules/.bin/openapi-typescript" ]]; then
      "$ROOT_DIR/frontend/node_modules/.bin/openapi-typescript" "$ROOT_DIR/frontend/src/lib/api/openapi.json" -o "$ROOT_DIR/frontend/src/lib/api/schema.d.ts"
    else
      echo "Note: install openapi-typescript in frontend/ to emit frontend/src/lib/api/schema.d.ts"
    fi
    ;;
  jira-batches)
    exec "$VENV_PY" "$ROOT_DIR/scripts/jira_batches.py" "$@"
    ;;
  jira-spec-align)
    exec "$VENV_PY" "$ROOT_DIR/.agents/skills/jira-spec-align/compare.py" "$@"
    ;;
  verify)
    if [[ $# -lt 2 ]]; then
      echo "Error: verify requires <module-slug> and <decision-id>"
      exit 2
    fi
    MODULE="$1"
    DECISION="$2"
    shift 2
    echo "==> 1. Running linter..."
    "$VENV_RUFF" check "$ROOT_DIR"
    echo "==> 2. Running test suite..."
    "$VENV_PYTEST" -c "$ROOT_DIR/pytest.ini"
    echo "==> 3. Running spec gate for $MODULE:$DECISION..."
    exec "$VENV_PY" "$ROOT_DIR/scripts/spec_gate.py" --module "$MODULE" --decision "$DECISION" "$@"
    ;;
  context)
    if [[ $# -lt 2 ]]; then
      echo "Error: context requires <module-slug> and <decision-id>"
      exit 2
    fi
    exec "$VENV_PY" "$ROOT_DIR/scripts/spec_context.py" "$@"
    ;;
  setup)
    VENV_DIR="$ROOT_DIR/.venv"
    if [[ "${1:-}" == "--recreate" ]]; then
      rm -rf "$VENV_DIR"
    fi
    if [[ -x "$VENV_DIR/bin/python" ]] && ! "$VENV_DIR/bin/python" -c 'import sys; sys.exit(sys.version_info < (3, 12))'; then
      echo "Existing .venv is older than Python 3.12. Run: ./scripts/dev.sh setup --recreate"
      exit 1
    fi
    if [[ ! -x "$VENV_DIR/bin/python" ]]; then
      if command -v uv >/dev/null 2>&1; then
        uv venv --python 3.12 "$VENV_DIR"
      else
        PY312="$(command -v python3.13 || command -v python3.12 || true)"
        if [[ -z "$PY312" ]]; then
          echo "Python 3.12+ not found. Install it or install uv (https://docs.astral.sh/uv/)."
          exit 1
        fi
        "$PY312" -m venv "$VENV_DIR"
      fi
    fi
    if command -v uv >/dev/null 2>&1; then
      uv pip install --python "$VENV_DIR/bin/python" -e "$ROOT_DIR/backend[dev]"
    else
      "$VENV_DIR/bin/pip" install --disable-pip-version-check -e "$ROOT_DIR/backend[dev]"
    fi
    echo "Setup complete. Next: ./scripts/dev.sh db-up"
    ;;
  db-up)
    # Separate from the compose dev database; the name must end in _test.
    if ! docker info >/dev/null 2>&1; then
      echo "Docker is not running. Start Docker Desktop and retry."
      exit 1
    fi
    if docker ps -a --format '{{.Names}}' | grep -qx hrms-test-pg; then
      docker start hrms-test-pg >/dev/null
    else
      docker run -d --name hrms-test-pg \
        -e POSTGRES_USER=hrms -e POSTGRES_PASSWORD=hrms-local-only -e POSTGRES_DB=hrms_test \
        -p 55432:5432 pgvector/pgvector:pg16 >/dev/null
    fi
    for _ in $(seq 1 30); do
      if docker exec hrms-test-pg pg_isready -U hrms -d hrms_test >/dev/null 2>&1; then
        echo "Test database ready: postgresql+asyncpg://hrms:hrms-local-only@localhost:55432/hrms_test"
        exit 0
      fi
      sleep 1
    done
    echo "Test database did not become ready in 30s"
    exit 1
    ;;
  db-down)
    docker rm -f hrms-test-pg >/dev/null 2>&1 || true
    echo "Test database removed."
    ;;
  migrate|seed-demo|backend)
    # Local defaults match docker-compose.yml; set the variables to override.
    export DATABASE_URL="${DATABASE_URL:-postgresql+asyncpg://hrms:hrms-local-only@localhost:5432/hrms}"
    export JWT_SECRET="${JWT_SECRET:-local-dev-only-secret-change-me-0123456789}"
    cd "$ROOT_DIR/backend"
    VENV_BIN="$ROOT_DIR/.venv/bin"
    case "$CMD" in
      migrate)
        exec "$VENV_BIN/alembic" upgrade head
        ;;
      seed-demo)
        exec "$VENV_PY" -m app.modules.auth_rbac.demo_seed "$@"
        ;;
      backend)
        "$VENV_BIN/alembic" upgrade head
        exec "$VENV_BIN/uvicorn" app.main:app --reload --port 8000
        ;;
    esac
    ;;
  *)
    echo "Unknown command: $CMD"
    usage
    ;;
esac
