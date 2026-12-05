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
    exec "$VENV_PY" "$ROOT_DIR/scripts/generate_roadmap.py" "$@"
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
  *)
    echo "Unknown command: $CMD"
    usage
    ;;
esac
