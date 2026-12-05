from scripts.spec_gate import path_is_allowed, validate


def test_active_decision_allows_paths_owned_by_module() -> None:
    errors = validate(
        "auth-rbac",
        "D-01",
        [
            "backend/app/modules/auth_rbac/directory.py",
            "backend/tests/auth_rbac/test_d01_r1_directory.py",
        ],
    )

    assert errors == []


def test_blocking_question_blocks_target_and_dependency() -> None:
    for module, decision in (("time-logs", "D-01"), ("policy-vault", "D-01")):
        errors = validate(module, decision, [])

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
