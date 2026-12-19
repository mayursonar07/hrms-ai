import subprocess
from pathlib import Path

import pytest
from scripts.generate_roadmap import parse_module

ROOT = Path(__file__).resolve().parents[3]


def run_context(module: str, decision: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(ROOT / "scripts/dev.sh"), "context", module, decision],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_context_reports_active_decision_without_unrelated_blockers() -> None:
    result = run_context("spec-roadmap", "D-01")
    module = parse_module(ROOT / "specs/modules/spec-roadmap/spec.md")
    revision = next(item.revision for item in module.decisions if item.id == "D-01")

    assert result.returncode == 0
    assert f"# spec-roadmap D-01 (active revision: {revision})" in result.stdout
    assert "Owned Paths:" in result.stdout
    assert "Depends On: None" in result.stdout
    assert "## Blocking open questions\nNone apply." in result.stdout
    assert "STOP:" not in result.stdout


def test_context_reports_dependencies_and_blockers() -> None:
    result = run_context("agent-skills-engine", "D-01")

    assert result.returncode == 1
    assert (
        "Depends On: auth-rbac, time-logs, policy-vault, kras-performance"
        in result.stdout
    )
    assert "## Dependency auth-rbac:" in result.stdout
    assert "## Dependency time-logs:" in result.stdout
    assert "## Dependency policy-vault:" in result.stdout
    assert "## Dependency kras-performance:" in result.stdout
    assert "[OQ-06]" in result.stdout
    assert "STOP: blocking questions affect:" in result.stdout


@pytest.mark.parametrize(
    ("module", "decision", "error"),
    [
        ("not-a-module", "D-01", "Unknown module: not-a-module"),
        ("spec-roadmap", "D-999", "D-999 not found"),
    ],
)
def test_context_rejects_unknown_module_or_decision(
    module: str, decision: str, error: str
) -> None:
    result = run_context(module, decision)

    assert result.returncode != 0
    assert error in result.stderr
