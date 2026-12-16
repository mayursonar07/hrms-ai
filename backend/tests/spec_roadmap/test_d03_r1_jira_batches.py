import json

from scripts import generate_roadmap
from scripts.jira_batches import build_batches, load_cache

MODULES = [
    {"slug": "kras", "decisions": [{"id": "D-01", "readiness": "ready"},
                                   {"id": "D-02", "readiness": "waiting"}]},
    {"slug": "time-logs", "decisions": [{"id": "D-01", "readiness": "ready"}]},
]


def issue(key: str, text: str) -> dict:
    return {"key": key, "summary": text, "labels": []}


def test_same_module_items_form_one_batch_and_others_stay_separate() -> None:
    result = build_batches(
        [issue("H-1", "kras:D-01 goals"), issue("H-2", "kras:D-02 scoring"),
         issue("H-3", "time-logs:D-01 entry"), issue("H-4", "no link")],
        MODULES,
    )
    kras = next(b for b in result["batches"] if b["module"] == "kras")
    assert [i["key"] for i in kras["items"]] == ["H-1", "H-2"]
    assert kras["canClub"] and kras["notReady"] == ["H-2"]
    assert len(result["batches"]) == 2
    assert [i["key"] for i in result["unmapped"]] == ["H-4"]
    assert result["separateRuns"] == 3


def test_unknown_decision_is_unmapped_and_missing_cache_is_empty(tmp_path) -> None:
    assert build_batches([issue("H-1", "kras:D-99")], MODULES)["unmapped"]
    assert load_cache(tmp_path / "missing.json") == []


def test_dashboard_embeds_batches_when_cache_exists(tmp_path, monkeypatch) -> None:
    cache = tmp_path / "jira.json"
    cache.write_text(json.dumps({"issues": [issue("H-1", "spec-roadmap:D-01")]}))
    monkeypatch.setattr(generate_roadmap, "JIRA_CACHE_PATH", cache)
    data = generate_roadmap.build_roadmap(ref="HEAD", skip_tests=True)
    assert data["jira"]["batches"][0]["module"] == "spec-roadmap"
