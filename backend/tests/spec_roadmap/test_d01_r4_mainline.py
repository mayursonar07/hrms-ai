import copy
import subprocess

import pytest
import test_d01_r2_story as story_tests
from scripts import generate_roadmap


def test_snapshot_ignores_dirty_and_other_branch(tmp_path, monkeypatch) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "scripts").mkdir()
    (root / "revision").write_text("r1", encoding="utf-8")
    (root / "scripts" / "generate_roadmap.py").write_text(
        """
import argparse, json, pathlib, subprocess
p = argparse.ArgumentParser()
p.add_argument("--ref")
p.add_argument("--output")
p.add_argument("--skip-tests", action="store_true")
args = p.parse_args()
root = pathlib.Path(__file__).resolve().parents[1]
clean = not subprocess.check_output(
    ["git", "status", "--porcelain"], cwd=root, text=True
).strip()
data = {"onRef": True, "worktreeClean": clean,
        "revision": (root / "revision").read_text(),
        "skipped": args.skip_tests}
pathlib.Path(args.output).write_text(
    '<script id="roadmap-data" type="application/json">'
    + json.dumps(data) + '</script>', encoding="utf-8")
""",
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=Test",
         "-c", "user.email=test@example.com", "commit", "-qm", "baseline"],
        check=True,
    )
    subprocess.run(["git", "-C", str(root), "switch", "-qc", "feature"], check=True)
    (root / "revision").write_text("r2", encoding="utf-8")
    monkeypatch.setattr(generate_roadmap, "ROOT", root)

    baseline = generate_roadmap.build_mainline("main")
    assert baseline["revision"] == "r1"
    assert baseline["worktreeClean"]
    assert not baseline["testsSkipped"]
    assert (root / "revision").read_text(encoding="utf-8") == "r2"
    assert generate_roadmap.build_mainline("main", skip_tests=True)["skipped"]
    with pytest.raises(ValueError, match="Cannot resolve evidence ref"):
        generate_roadmap.build_mainline("missing-ref")


def test_mainline_counts_and_revisions_are_separate_from_local() -> None:
    roadmap = generate_roadmap.build_roadmap(ref="main", skip_tests=True)
    roadmap["mainline"] = copy.deepcopy(roadmap)
    roadmap["mainline"]["stats"]["verified"] = 3
    for module in roadmap["mainline"]["modules"]:
        for decision in module["decisions"]:
            if module["slug"] == "auth-rbac" and decision["id"] == "D-01":
                decision.update(revision="r1", evidence_status="verified")
    for module in roadmap["modules"]:
        for decision in module["decisions"]:
            if module["slug"] == "auth-rbac" and decision["id"] == "D-01":
                decision.update(revision="r2", evidence_status="worktree_dirty")

    rendered = story_tests.render_story(roadmap)
    assert "3 Verified on main" in story_tests.text_content(rendered["stats"])
    assert "1 of 10 story decisions verified on main" in story_tests.text_content(
        rendered["summary"]
    )
    details = story_tests.text_content(rendered["modules"])
    assert "Checkout active r2" in details
    assert "main r1 · Verified" in details
    assert "Uncommitted changes" in details

    roadmap["mainline"]["testsSkipped"] = True
    skipped = story_tests.render_story(roadmap)
    assert "Not run Verified on main" in story_tests.text_content(skipped["stats"])
    assert "Story verification unavailable" in story_tests.text_content(
        skipped["summary"]
    )
