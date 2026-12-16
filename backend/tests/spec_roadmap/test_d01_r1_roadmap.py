import json
import os
import subprocess

from scripts import generate_roadmap
from scripts.spec_gate import decision_from_pr_event, validate
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine


async def test_evidence_database_is_available() -> None:
    database_url = os.environ["TEST_DATABASE_URL"]
    database_name = make_url(database_url).database
    assert database_name and database_name.endswith("_test")
    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as connection:
            assert await connection.scalar(text("SELECT current_database()")) == (
                database_name
            )
            assert await connection.scalar(
                text(
                    "SELECT EXISTS (SELECT 1 FROM pg_available_extensions "
                    "WHERE name = 'vector')"
                )
            )
    finally:
        await engine.dispose()


def test_parse_module_extracts_active_revision_criteria_and_dependencies() -> None:
    module = generate_roadmap.parse_module(
        generate_roadmap.ROOT / "specs/modules/time-logs/spec.md"
    )

    attendance = next(item for item in module.decisions if item.id == "D-01")
    assert attendance.revision == "r1"
    assert attendance.acceptance_criteria.startswith("API validation rejects")
    assert attendance.prerequisites == [
        "auth-rbac:D-01",
        "auth-rbac:D-02",
        "policy-vault:D-01",
    ]


def test_evidence_discovery_is_decision_and_revision_specific(
    tmp_path, monkeypatch
) -> None:
    module = generate_roadmap.Module(
        slug="example",
        title="Example",
        dependencies=[],
        test_directory="backend/tests/example",
        decisions=[],
    )
    test_directory = tmp_path / module.test_directory
    test_directory.mkdir(parents=True)
    evidence_path = test_directory / "test_d01_r2_acceptance.py"
    evidence_path.touch()
    (test_directory / "test_d01_r1_old.py").touch()
    monkeypatch.setattr(generate_roadmap, "ROOT", tmp_path)

    decision = generate_roadmap.Decision(
        id="D-01",
        title="Example decision",
        revision="r2",
        revision_date="2026-12-04",
        acceptance_criteria="",
    )

    assert generate_roadmap.decision_test_files(module, decision) == [evidence_path]


def test_dirty_mainline_worktree_is_not_marked_verified(monkeypatch) -> None:
    def fake_git(*args: str, check: bool = True) -> str:
        if args[:2] in (("rev-parse", "HEAD"), ("rev-parse", "--verify")):
            return "same-commit"
        if args[:1] == ("status",):
            return " M specs/modules/spec-roadmap/spec.md"
        raise AssertionError(f"Unexpected git command: {args}")

    monkeypatch.setattr(generate_roadmap, "git", fake_git)
    roadmap = generate_roadmap.build_roadmap(ref="main", skip_tests=True)
    decision = next(
        decision
        for module in roadmap["modules"]
        if module["slug"] == "spec-roadmap"
        for decision in module["decisions"]
    )

    assert roadmap["onRef"]
    assert not roadmap["worktreeClean"]
    assert decision["evidence_status"] == "worktree_dirty"


def test_evidence_tests_must_be_tracked_on_ref(tmp_path, monkeypatch) -> None:
    test_file = tmp_path / "test_d01_r1.py"
    test_file.touch()
    monkeypatch.setattr(generate_roadmap, "ROOT", tmp_path)
    monkeypatch.setattr(
        generate_roadmap.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args=args[0], returncode=0, stdout="", stderr=""
        ),
    )

    assert not generate_roadmap.tests_tracked_on_ref([test_file], "main")


def test_skipped_acceptance_tests_are_not_verified(tmp_path, monkeypatch) -> None:
    test_file = tmp_path / "test_d01_r1.py"
    test_file.touch()
    monkeypatch.setattr(generate_roadmap, "ROOT", tmp_path)

    def write_skipped_report(command, **kwargs):
        report_arg = next(arg for arg in command if arg.startswith("--junitxml="))
        report_path = report_arg.split("=", 1)[1]
        with open(report_path, "w", encoding="utf-8") as report:
            report.write(
                '<testsuite><testcase>'
                '<skipped message="not configured"/></testcase></testsuite>'
            )
        return subprocess.CompletedProcess(args=command, returncode=0)

    monkeypatch.setattr(generate_roadmap.subprocess, "run", write_skipped_report)

    assert not generate_roadmap.run_evidence_tests([test_file])


def test_render_html_embeds_data_without_closing_json_script() -> None:
    html = generate_roadmap.render_html(
        {"title": "</script><script>alert(1)</script>"},
        '<script id="roadmap-data">__ROADMAP_DATA_JSON__</script>',
    )

    assert "</script><script>alert(1)</script>" not in html
    assert r"\u003c/script>" in html
    assert json.loads(html.split(">", 1)[1].split("</script>", 1)[0]) == {
        "title": "</script><script>alert(1)</script>"
    }


def test_pr_event_requires_exactly_one_spec_decision(tmp_path) -> None:
    event_path = tmp_path / "event.json"
    event_path.write_text(
        json.dumps(
            {
                "pull_request": {
                    "body": "Summary\n\nSpec-Decision: auth-rbac:D-02\n"
                }
            }
        ),
        encoding="utf-8",
    )

    assert decision_from_pr_event(event_path) == ("auth-rbac", "D-02")


def test_module_spec_is_allowed_as_part_of_implementation_pr() -> None:
    errors = validate(
        "auth-rbac",
        "D-01",
        [
            "specs/modules/auth-rbac/spec.md",
            "backend/app/modules/auth_rbac/model.py",
            "backend/tests/auth_rbac/test_d01_r1_model.py",
        ],
    )

    assert errors == []


def test_implementation_changes_require_revision_specific_tests() -> None:
    errors = validate(
        "auth-rbac",
        "D-01",
        ["backend/app/modules/auth_rbac/directory.py"],
    )

    assert any("must include an acceptance test" in error for error in errors)
