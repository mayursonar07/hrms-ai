from scripts.spec_gate import validate


def test_shared_spec_and_governance_changes_are_allowed() -> None:
    paths = [
        ".agents/skills/author-hr-skill/SKILL.md",
        "AGENTS.md",
        "backend/tests/spec_roadmap/test_d01_r1_roadmap.py",
        "backend/tests/spec_roadmap/test_d01_r6_story_roles.py",
        "backend/tests/test_spec_gate.py",
        "scripts/templates/dashboard.template.html",
        "specs/OPEN_QUESTIONS.md",
        "specs/SPEC.md",
        "specs/dashboard.html",
        "specs/modules/agent-skills-engine/spec.md",
        "specs/modules/kras-performance/spec.md",
        "specs/modules/spec-roadmap/spec.md",
        "specs/modules/time-logs/spec.md",
    ]

    assert validate("auth-rbac", "D-01", paths) == []


def test_other_modules_implementation_and_general_tests_remain_scoped() -> None:
    paths = [
        "backend/app/modules/kras/models.py",
        "frontend/src/features/kras/index.ts",
        "backend/tests/kras/test_d01_r1_models.py",
        "backend/tests/spec_roadmap/conftest.py",
        "scripts/spec_gate.py",
        ".agents/skills/author-hr-skill/run.py",
        "specs/modules/other/code.py",
        "specs/../backend/app/modules/kras/models.md",
        "specs-extra/spec.md",
    ]

    errors = validate("auth-rbac", "D-01", paths)

    assert errors == [
        f"Changed path is outside owned/approved paths: {path}" for path in paths
    ]


def test_shared_paths_do_not_bypass_decision_or_blocker_checks() -> None:
    paths = ["specs/modules/time-logs/spec.md"]

    assert any("not defined" in error for error in validate("auth-rbac", "D-99", paths))
    assert any(
        "Blocking open questions" in error
        for error in validate("agent-skills-engine", "D-01", paths)
    )


def test_owned_implementation_still_requires_decision_test() -> None:
    errors = validate(
        "auth-rbac",
        "D-01",
        [
            "backend/app/modules/auth_rbac/directory.py",
            "specs/modules/time-logs/spec.md",
        ],
    )

    assert any("must include an acceptance test" in error for error in errors)
