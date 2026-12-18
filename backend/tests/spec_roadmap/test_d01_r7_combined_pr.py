import json

import pytest
from scripts.spec_gate import decisions_from_pr_event, validate


def _event(tmp_path, body: str):
    path = tmp_path / "event.json"
    path.write_text(json.dumps({"pull_request": {"body": body}}), encoding="utf-8")
    return path


def test_combined_pr_declares_several_decisions_in_one_module(tmp_path) -> None:
    body = (
        "Summary\n\nSpec-Decision: auth-rbac:D-01\n"
        "Spec-Decision: auth-rbac:D-02\nSpec-Decision: auth-rbac:D-03\n"
    )
    assert decisions_from_pr_event(_event(tmp_path, body)) == (
        "auth-rbac",
        ("D-01", "D-02", "D-03"),
    )


def test_pr_without_a_decision_is_rejected(tmp_path) -> None:
    with pytest.raises(ValueError, match="at least one"):
        decisions_from_pr_event(_event(tmp_path, "No metadata here"))


def test_decisions_from_different_modules_are_rejected(tmp_path) -> None:
    body = "Spec-Decision: auth-rbac:D-01\nSpec-Decision: time-logs:D-01\n"
    with pytest.raises(ValueError, match="same module"):
        decisions_from_pr_event(_event(tmp_path, body))


def test_repeated_decision_is_rejected(tmp_path) -> None:
    body = "Spec-Decision: auth-rbac:D-01\nSpec-Decision: auth-rbac:D-01\n"
    with pytest.raises(ValueError, match="repeat"):
        decisions_from_pr_event(_event(tmp_path, body))


def test_each_decision_needs_its_own_acceptance_test() -> None:
    paths = [
        "backend/app/modules/auth_rbac/service.py",
        "backend/tests/auth_rbac/test_d01_r2_directory.py",
    ]
    assert validate("auth-rbac", "D-01", paths) == []
    errors = validate("auth-rbac", "D-02", paths)
    assert any("test_d02_r2" in error for error in errors)
