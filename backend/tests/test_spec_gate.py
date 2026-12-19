from scripts.spec_gate import ROOT, blocking_modules, path_is_allowed, validate


def test_active_decision_allows_paths_owned_by_module() -> None:
    errors = validate(
        "auth-rbac",
        "D-01",
        [
            "backend/app/modules/auth_rbac/directory.py",
            "backend/tests/auth_rbac/test_d01_r2_directory.py",
        ],
    )

    assert errors == []


def test_blocking_question_blocks_target_and_dependency() -> None:
    blocked_modules = sorted(blocking_modules(ROOT / "specs/OPEN_QUESTIONS.md"))
    assert blocked_modules

    for module in blocked_modules:
        errors = validate(module, "D-01", [])

        assert any("Blocking open questions" in error for error in errors)


def test_changed_paths_must_be_owned_or_explicitly_approved() -> None:
    assert not path_is_allowed(
        "backend/app/modules/kras/models.py",
        ("backend/app/modules/auth_rbac/",),
    )
    assert path_is_allowed(
        "./backend/app/core/security.py",
        ("backend/app/core/",),
    )
    assert path_is_allowed(
        "backend/app/modules/kras/models.py",
        ("backend/app/modules/kras/",),
    )
