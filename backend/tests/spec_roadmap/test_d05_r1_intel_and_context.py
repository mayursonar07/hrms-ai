import json
import subprocess
from pathlib import Path

from scripts import jira_batches, spec_gate, spec_intel

ROOT = Path(__file__).resolve().parents[3]


def _write_spec(modules_dir: Path, slug: str, body: str) -> None:
    path = modules_dir / slug / "spec.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body.strip() + "\n", encoding="utf-8")


def test_build_index_and_detect_stale_upstream_pin(tmp_path) -> None:
    modules_dir = tmp_path / "specs" / "modules"
    _write_spec(
        modules_dir,
        "auth-rbac",
        """
# Module: auth-rbac

- **Status:** Active
- **Depends On:** None
- **Owned Paths:** `backend/app/modules/auth_rbac/`, `backend/tests/auth_rbac/`"""
        """, `frontend/src/features/auth/`

## Decisions & Revisions

### D-02: Verified Identity and Authorization

- **r1 (2026-12-04) [Superseded]:** Old role model.
- **r2 (2026-12-16) [Active]:** Capability permissions by job role.
  - **Acceptance Criteria:** Tests cover permissions.

### D-04: Directory and Role Management UI

- **r1 (2026-12-18) [Active]:** React UI for role management.
  - **Upstream:** `auth-rbac:D-02@r1`
  - **Acceptance Criteria:** UI tests cover role management.
""",
    )

    index_data = spec_intel.build_index(modules_dir=modules_dir)
    by_id = {entry["id"]: entry for entry in index_data["decisions"]}

    assert by_id["auth-rbac:D-02"]["layer"] == "backend"
    assert by_id["auth-rbac:D-02"]["downstream"] == ["auth-rbac:D-04"]
    assert by_id["auth-rbac:D-04"]["layer"] == "frontend"
    assert by_id["auth-rbac:D-04"]["stale_upstream"] == [
        {"id": "auth-rbac:D-02", "pinned": "r1", "current": "r2"}
    ]

    impact = spec_intel.analyze_impact(
        ["auth-rbac:D-02"], index_data=index_data, root=tmp_path
    )
    assert impact["downstream"] == ["auth-rbac:D-04"]
    assert impact["impacted_frontend"] == ["auth-rbac:D-04"]
    assert impact["stale_sync"] == [
        {
            "decision": "auth-rbac:D-04",
            "id": "auth-rbac:D-02",
            "pinned": "r1",
            "current": "r2",
        }
    ]
    assert (
        "backend/tests/auth_rbac/test_d02_r2*.py"
        in impact["regression_patterns"]["backend"]
    )
    assert (
        "frontend/src/features/auth/__tests__/d04_r1*.test.tsx"
        in impact["regression_patterns"]["frontend"]
    )


def test_route_prompt_selects_relevant_layer_and_module() -> None:
    index_data = spec_intel.build_index()

    fe_hits = spec_intel.route_prompt(
        "Update the React approval inbox UI button for time-logs",
        limit=2,
        index_data=index_data,
    )
    assert fe_hits
    assert fe_hits[0]["id"] == "time-logs:D-04"
    assert fe_hits[0]["layer"] == "frontend"
    assert "./scripts/dev.sh context time-logs D-04" in fe_hits[0]["context_cmd"]

    be_hits = spec_intel.route_prompt(
        "Fix PostgreSQL RLS policy for auth-rbac job roles",
        limit=3,
        index_data=index_data,
    )
    assert any(hit["id"] == "auth-rbac:D-02" for hit in be_hits)


def test_context_prunes_superseded_revisions_by_default() -> None:
    default_run = subprocess.run(
        ["bash", str(ROOT / "scripts/dev.sh"), "context", "auth-rbac", "D-01"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert default_run.returncode == 0
    assert "r2 (2026-12-16) [Active]" in default_run.stdout
    assert "r1 (2026-12-04) [Superseded]" not in default_run.stdout
    assert "superseded revision(s) omitted" in default_run.stdout
    assert "Impacts (downstream):" in default_run.stdout
    assert "auth-rbac:D-04" in default_run.stdout

    history_run = subprocess.run(
        [
            "bash",
            str(ROOT / "scripts/dev.sh"),
            "context",
            "auth-rbac",
            "D-01",
            "--history",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert history_run.returncode == 0
    assert "r1 (2026-12-04) [Superseded]" in history_run.stdout


def test_spec_gate_supports_index_and_frontend_decision_tests() -> None:
    assert spec_gate.is_shared_spec_path("specs/INDEX.json")
    contract = spec_gate.parse_module_contract(
        ROOT / "specs/modules/frontend-foundation/spec.md"
    )
    active_revision = contract.active_revisions["D-01"]
    assert active_revision is not None

    missing_fe_test = spec_gate.validate(
        "frontend-foundation",
        "D-01",
        ["frontend/src/App.tsx"],
    )
    assert any(
        "Frontend implementation changes must include" in err
        for err in missing_fe_test
    )

    valid_fe_change = spec_gate.validate(
        "frontend-foundation",
        "D-01",
        [
            "frontend/src/App.tsx",
            f"frontend/src/__tests__/d01_{active_revision}_shell.test.tsx",
        ],
    )
    assert valid_fe_change == []


def test_existing_auth_rbac_jira_batches_remain_intact() -> None:
    cache_path = ROOT / "specs" / "jira_in_progress.json"
    if not cache_path.is_file():
        return
    issues = jira_batches.load_cache(cache_path)
    index_data = spec_intel.build_index()
    modules = {}
    for entry in index_data["decisions"]:
        modules.setdefault(entry["module"], []).append(
            {"id": entry["decision"], "readiness": "ready"}
        )
    module_list = [{"slug": slug, "decisions": decs} for slug, decs in modules.items()]
    result = jira_batches.build_batches(issues, module_list)

    auth_batch = next(b for b in result["batches"] if b["module"] == "auth-rbac")
    assert auth_batch["decisions"] == ["D-01", "D-02", "D-03"]
    assert {item["key"] for item in auth_batch["items"]} == {"KAN-3", "KAN-6", "KAN-7"}
    assert json.dumps(result)
