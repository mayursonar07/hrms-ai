import json
import runpy
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
COMPARE = runpy.run_path(str(ROOT / ".agents/skills/jira-spec-align/compare.py"))
build_plan = COMPARE["build_plan"]
load_issues = COMPARE["load_issues"]
read_specs = COMPARE["read_specs"]


def spec(slug, revision="r1", dependencies="None", body="Original"):
    return (
        f"# Module: {slug}\n\n- **Depends On:** {dependencies}\n"
        f"- **Owned Paths:** `backend/tests/{slug}/`\n\n"
        f"### D-01: Decision\n\n- **{revision} (2026-12-16) [Active]:** {body}\n"
        "  - **Acceptance Criteria:** Test the contract.\n"
    )


def files(source_revision="r1", source_body="Original"):
    return {
        "specs/SPEC.md": "Global spec",
        "specs/OPEN_QUESTIONS.md": "Open questions",
        "specs/modules/source/spec.md": spec(
            "source", source_revision, body=source_body
        ),
        "specs/modules/downstream/spec.md": spec(
            "downstream", dependencies="`source` (D-01)"
        ),
        "specs/modules/unrelated/spec.md": spec("unrelated"),
    }


def item(key, summary, labels=None):
    return {"key": key, "summary": summary, "labels": labels or []}


def test_changed_revision_detects_downstream_but_not_unrelated():
    plan = build_plan(
        files(), files("r2", "Updated"),
        [
            item("A-1", "[source D-01 r2] Update", ["source", "d-01"]),
            item("A-2", "[downstream D-01 r1] Work", ["d-01", "downstream"]),
        ],
    )
    affected = {entry["ref"]: entry for entry in plan["affected"]}
    assert set(affected) == {"source:D-01", "downstream:D-01"}
    assert affected["source:D-01"]["old_revision"] == "r1"
    assert affected["source:D-01"]["revision"] == "r2"
    assert affected["source:D-01"]["mapping"] == "matched"
    assert affected["downstream:D-01"]["reasons"] == ["upstream:source:D-01"]


def test_same_revision_text_and_shared_changes_are_not_missed():
    after = files(source_body="Changed without a revision")
    after["specs/OPEN_QUESTIONS.md"] = "Changed questions"
    entries = build_plan(files(), after, [])["affected"]
    assert len(entries) == 3
    source = next(entry for entry in entries if entry["ref"] == "source:D-01")
    assert "active_decision_changed" in source["reasons"]
    assert "shared_spec_changed" in source["reasons"]
    assert all(entry["mapping"] == "missing" for entry in entries)


def test_missing_removed_duplicate_and_ambiguous_mappings():
    before = files()
    after = files("r2", "Updated")
    del after["specs/modules/unrelated/spec.md"]
    after["specs/modules/new/spec.md"] = spec("new")
    entries = build_plan(before, after, [
        item("A-1", "[source D-01 r1]"),
        item("A-2", "[source D-01 r2]"),
        item("A-3", "[downstream D-01 r1]"),
        item("A-4", "source:D-01 and downstream:D-01"),
        item("A-5", "Unknown"),
    ])
    affected = {entry["ref"]: entry for entry in entries["affected"]}
    assert affected["source:D-01"]["mapping"] == "ambiguous"
    assert affected["source:D-01"]["issues"] == ["A-1", "A-2", "A-4"]
    assert affected["downstream:D-01"]["mapping"] == "ambiguous"
    assert affected["new:D-01"]["mapping"] == "missing"
    assert affected["unrelated:D-01"]["mapping"] == "removed_decision"
    assert entries["unmapped_issues"] == [{"key": "A-5", "refs": []}]

    duplicates = build_plan(before, after, [
        item("A-1", "[source D-01 r1]"),
        item("A-2", "Source work", ["source", "d-01"]),
    ])
    source = next(e for e in duplicates["affected"] if e["ref"] == "source:D-01")
    assert source["mapping"] == "duplicate"
    assert source["issues"] == ["A-1", "A-2"]


def test_invalid_or_partial_jira_snapshots_fail_explicitly(tmp_path):
    path = tmp_path / "issues.json"
    for data in (
        {"data": {"issues": [], "isLast": False}},
        {"data": {"issues": [], "isLast": True}},
        {"issues": []},
        {"complete": True, "issues": [{"key": "A-1", "summary": "Missing labels"}]},
        {"complete": True, "issues": [item("A-1", "x"), item("A-1", "y")]},
    ):
        path.write_text(json.dumps(data))
        with pytest.raises(ValueError):
            load_issues(path)
    path.write_text(json.dumps({"data": {"complete": True, "isLast": True, "issues": [
        {"key": "A-1", "fields": {"summary": "source:D-01", "labels": []}}
    ]}}))
    assert load_issues(path)[0]["key"] == "A-1"


def test_reads_git_ref_and_current_uncommitted_specs(tmp_path):
    subprocess.run(
        ["git", "init", "-b", "main", str(tmp_path)], check=True, capture_output=True
    )
    for name, content in files().items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    subprocess.run(["git", "add", "specs"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "-m", "baseline"],
        cwd=tmp_path, check=True, capture_output=True,
    )
    (tmp_path / "specs/modules/source/spec.md").write_text(spec("source", "r2"))
    new = tmp_path / "specs/modules/new/spec.md"
    new.parent.mkdir()
    new.write_text(spec("new"))
    result = build_plan(read_specs(tmp_path, "main"), read_specs(tmp_path, None), [])
    entries = {entry["ref"]: entry for entry in result["affected"]}
    assert entries["source:D-01"]["revision"] == "r2"
    assert entries["new:D-01"]["reasons"] == ["added"]
    with pytest.raises(ValueError):
        read_specs(tmp_path, "missing-ref")
