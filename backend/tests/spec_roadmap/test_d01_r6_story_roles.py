import re

import test_d01_r2_story as story_tests
from scripts import generate_roadmap


def test_story_evidence_cases_remain_supported() -> None:
    story_tests.test_story_tracks_verified_blocked_and_missing_decisions()
    story_tests.test_story_shows_verified_decisions_without_claiming_full_completion()


def test_roles_are_specified_without_claiming_database_presence() -> None:
    template = generate_roadmap.TEMPLATE_PATH.read_text(encoding="utf-8")
    match = re.search(
        r'<section class="story-roles".*?</section>', template, re.DOTALL
    )
    assert match
    roles = re.sub(r"<[^>]+>", "", match.group())
    assert "software_developer and software_tester — sign in and record" in roles
    assert "engineering_manager — approves or rejects attendance and leave" in roles
    assert "engineering_head — approves for engineering managers" in roles
    assert "hr_staff — reads attendance and leave for all employees" in roles
    assert "hr_head — reads and writes HR data" in roles
    assert "ceo — sees and approves everything" in roles
    assert "one person can hold several job roles" in roles
    assert "hr_admin" not in roles
    assert "does not define a separate approver role" in roles
    assert "cannot check role rows, assignments, or actual permissions" in roles


def test_checkout_and_story_counts_are_explained_separately() -> None:
    roadmap = generate_roadmap.build_roadmap(ref="main", skip_tests=True)
    roadmap.update(onRef=True, worktreeClean=False)
    roadmap["stats"]["verified"] = 3
    for module in roadmap["modules"]:
        for decision in module["decisions"]:
            decision.update(evidence_status="not_run", readiness="ready")
            if module["slug"] == "auth-rbac" and decision["id"] == "D-01":
                decision["evidence_status"] = "worktree_dirty"

    rendered = story_tests.render_story(roadmap)
    assert "0 of 10 story decisions verified" in story_tests.text_content(
        rendered["summary"]
    )
    assert "3" in story_tests.text_content(rendered["stats"])
    assert "clean snapshot of main" in story_tests.text_content(rendered["notice"])
    assert "Local changes are not mainline evidence" in story_tests.text_content(
        rendered["notice"]
    )
    assert "auth-rbac:D-01 · Uncommitted changes" in story_tests.text_content(
        rendered["roleEvidence"]
    )
    assert "auth-rbac:D-02 · Tests not run" in story_tests.text_content(
        rendered["roleEvidence"]
    )
