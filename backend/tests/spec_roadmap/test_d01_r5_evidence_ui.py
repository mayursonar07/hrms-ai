import copy

import pytest
import test_d01_r2_story as story_tests
from scripts import generate_roadmap


def walk(node: dict):
    yield node
    for child in node["children"]:
        yield from walk(child)


def graph_node(rendered: dict, decision_id: str) -> dict:
    anchor = next(
        node for node in walk(rendered["graph"])
        if node.get("href") == f"#{decision_id}"
    )
    return anchor["children"][0]


def roadmap_with_separate_evidence() -> dict:
    roadmap = generate_roadmap.build_roadmap(ref="main", skip_tests=True)
    roadmap["ref"] = "release"
    roadmap["mainline"] = copy.deepcopy(roadmap)
    for module in roadmap["mainline"]["modules"]:
        for decision in module["decisions"]:
            decision.update(evidence_status="not_run", readiness="waiting")
            if module["slug"] == "auth-rbac":
                if decision["id"] in ("D-01", "D-02"):
                    decision.update(
                        revision="r1", evidence_status="verified", readiness="complete"
                    )
                elif decision["id"] == "D-03":
                    decision.update(readiness="ready")
    roadmap["mainline"]["stats"]["verified"] = 2
    for module in roadmap["modules"]:
        if module["slug"] == "auth-rbac":
            first = next(item for item in module["decisions"] if item["id"] == "D-01")
            first.update(
                revision="r2",
                evidence_status="worktree_dirty",
                readiness="blocked",
                open_questions=["OQ-99"],
            )
            extra = copy.deepcopy(first)
            extra.update(id="D-99", title="Local only", readiness="ready")
            module["decisions"].append(extra)
            module["decisions"] = [
                item for item in module["decisions"] if item["id"] != "D-02"
            ]
    return roadmap


def test_ref_evidence_agrees_across_graph_filter_cards_and_story() -> None:
    rendered = story_tests.render_story(roadmap_with_separate_evidence())
    first = graph_node(rendered, "auth-rbac-D-01")
    missing_local = graph_node(rendered, "auth-rbac-D-02")
    assert first["className"] == "graph-node complete"
    assert "r1 · Verified" in story_tests.text_content(first)
    assert missing_local["className"] == "graph-node complete"
    assert not any(
        node.get("href") == "#auth-rbac-D-99" for node in walk(rendered["graph"])
    )
    assert "2 Verified on release" in story_tests.text_content(rendered["stats"])
    cards = story_tests.text_content(rendered["modules"])
    assert "release r1 · Verified" in cards
    assert "Checkout active r2" in cards
    assert "Checkout: Blocked by open question" in cards
    assert "Not in checkout" in cards
    filtered = story_tests.text_content(rendered["verifiedFilter"])
    assert "Employee Identity and Organization" in filtered
    assert "Verified Identity and Authorization" in filtered
    assert "Local only" not in filtered
    ready = story_tests.text_content(rendered["ready"])
    assert "auth-rbac · D-03" in ready
    assert "auth-rbac · D-01" not in ready
    assert "auth-rbac · D-99" not in ready
    role_links = list(walk(rendered["roleEvidence"]))
    assert sum(
        node.get("className") == "story-link verified" for node in role_links
    ) == 2
    assert "release r1 · Verified" in story_tests.text_content(rendered["steps"])
    assert "OQ-99" in story_tests.text_content(rendered["steps"])


@pytest.mark.parametrize(
    ("evidence", "skipped"),
    [
        ("not_run", False),
        ("missing_tests", False),
        ("tests_failing", False),
        ("verified", True),
    ],
)
def test_unverified_or_skipped_evidence_never_appears_green(
    evidence: str, skipped: bool
) -> None:
    roadmap = roadmap_with_separate_evidence()
    roadmap["mainline"]["testsSkipped"] = skipped
    for module in roadmap["mainline"]["modules"]:
        if module["slug"] == "auth-rbac":
            first = next(item for item in module["decisions"] if item["id"] == "D-01")
            first.update(evidence_status=evidence, readiness="complete")
    rendered = story_tests.render_story(roadmap)
    node = graph_node(rendered, "auth-rbac-D-01")
    assert node["className"] != "graph-node complete"
    assert "Employee Identity and Organization" not in story_tests.text_content(
        rendered["verifiedFilter"]
    )
    role_link = next(
        item for item in walk(rendered["roleEvidence"])
        if item.get("href") == "#auth-rbac-D-01"
    )
    assert role_link.get("className") != "story-link verified"
    if skipped:
        assert "Not run Verified on release" in story_tests.text_content(
            rendered["stats"]
        )
        assert "Story verification unavailable" in story_tests.text_content(
            rendered["summary"]
        )
