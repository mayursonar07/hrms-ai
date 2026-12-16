"""Group In Progress Jira work items into implementation batches.

Input is a small cache file (default: specs/jira_in_progress.json) written by the
`jira-in-progress` skill:

    {"fetchedAt": "...", "issues": [{"key": "HRMS-1", "summary": "...",
      "status": "In Progress", "labels": [], "text": "optional description"}]}

An issue maps to a decision when its labels, summary, or text contain
`<module-slug>:<D-ID>` or `<module-slug> <D-ID>` (e.g. a title like
`[auth-rbac D-01 r1]`).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CACHE = ROOT / "specs" / "jira_in_progress.json"
DECISION_REF_RE = re.compile(
    r"\b([a-z0-9]+(?:-[a-z0-9]+)*)(?::|\s+)(D-\d+)\b", re.IGNORECASE
)


def load_cache(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    issues = data.get("issues") if isinstance(data, dict) else None
    if not isinstance(issues, list):
        raise ValueError(f"{path}: expected an object with an 'issues' list")  # noqa: TRY004
    return issues


def decision_refs(issue: dict[str, Any], known: set[str]) -> list[str]:
    haystack = " ".join(
        [*map(str, issue.get("labels") or []), str(issue.get("summary") or ""),
         str(issue.get("text") or "")]
    )
    refs: list[str] = []
    for module, decision in DECISION_REF_RE.findall(haystack):
        ref = f"{module.lower()}:{decision.upper()}"
        if ref in known and ref not in refs:
            refs.append(ref)
    return refs


def build_batches(
    issues: list[dict[str, Any]], modules: list[dict[str, Any]]
) -> dict[str, Any]:
    """Club issues by module so one spec context load serves the whole batch."""
    readiness = {
        f"{module['slug']}:{decision['id']}": decision["readiness"]
        for module in modules
        for decision in module["decisions"]
    }
    by_module: dict[str, dict[str, Any]] = {}
    unmapped: list[dict[str, str]] = []
    for issue in issues:
        item = {"key": str(issue.get("key", "")), "summary": str(issue.get("summary", ""))}
        refs = decision_refs(issue, set(readiness))
        if not refs:
            unmapped.append(item)
            continue
        module = refs[0].split(":")[0]
        batch = by_module.setdefault(module, {"module": module, "items": []})
        for ref in refs:
            batch["items"].append(
                {**item, "decision": ref.split(":")[1], "readiness": readiness[ref]}
            )
    batches = []
    for batch in by_module.values():
        batch["items"].sort(key=lambda item: (item["decision"], item["key"]))
        batch["decisions"] = sorted({item["decision"] for item in batch["items"]})
        batch["notReady"] = [i["key"] for i in batch["items"] if i["readiness"] != "ready"]
        batch["canClub"] = len(batch["items"]) > 1
        batches.append(batch)
    batches.sort(key=lambda b: (-len(b["items"]), b["module"]))
    return {
        "total": len(issues),
        "batches": batches,
        "unmapped": unmapped,
        "separateRuns": len(batches) + len(unmapped),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--json", action="store_true", help="Print JSON, not text")
    args = parser.parse_args()

    sys.path.insert(0, str(ROOT))
    from scripts.generate_roadmap import SPECS_DIR, parse_module

    try:
        issues = load_cache(args.cache)
    except (OSError, ValueError) as error:
        print(f"jira_batches: {error}", file=sys.stderr)
        return 2
    modules = [
        {"slug": m.slug, "decisions": [{"id": d.id, "readiness": "ready"} for d in m.decisions]}
        for m in map(parse_module, sorted(SPECS_DIR.glob("*/spec.md")))
    ]
    result = build_batches(issues, modules)
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print(f"{result['total']} In Progress item(s) -> {result['separateRuns']} implementation run(s)")
    for batch in result["batches"]:
        keys = ", ".join(item["key"] for item in batch["items"])
        print(f"- {batch['module']} [{', '.join(batch['decisions'])}]: {keys}")
    for item in result["unmapped"]:
        print(f"- unmapped: {item['key']} {item['summary']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
