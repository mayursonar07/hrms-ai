"""Token-efficient spec indexing, intent routing, and impact analysis."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import deque
from pathlib import Path
from typing import Any

try:
    from scripts.spec_gate import (
        ACTIVE_REVISION_ID_RE,
        MODULES_DIR,
        ROOT,
        changed_files,
        parse_module_contract,
        path_is_allowed,
    )
except ImportError:
    from spec_gate import (
        ACTIVE_REVISION_ID_RE,
        MODULES_DIR,
        ROOT,
        changed_files,
        parse_module_contract,
        path_is_allowed,
    )

DEFAULT_INDEX_PATH = ROOT / "specs" / "INDEX.json"

DECISION_TITLE_RE = re.compile(r"^###\s+(D-\d+):\s*(.+)$", re.MULTILINE)
UPSTREAM_LINE_RE = re.compile(r"^\s*-\s+\*\*Upstream:\*\*(.*)$", re.MULTILINE)
UPSTREAM_REF_RE = re.compile(r"`([a-z0-9-]+):(D-\d+)(?:@(r\d+))?`")
MODULE_DEP_RE = re.compile(r"`([a-z0-9-]+)`(?:\s*\(([^)]*)\))?")
TOKEN_RE = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
        "for", "from", "has", "have", "in", "into", "is", "it", "its", "may",
        "must", "not", "of", "on", "only", "or", "other", "own", "per", "that",
        "the", "their", "them", "they", "this", "to", "use", "using", "when",
        "where", "which", "who", "with", "without",
    }
)

FRONTEND_HINTS = frozenset(
    {
        "browser", "button", "card", "chat", "component", "css", "dashboard",
        "dialog", "form", "frontend", "inbox", "layout", "modal", "nav",
        "navigation", "page", "portal", "react", "route", "routing", "screen",
        "sidebar", "table", "tailwind", "tsx", "typescript", "ui", "ux", "view",
        "vite", "vitest",
    }
)

BACKEND_HINTS = frozenset(
    {
        "alembic", "api", "async", "checkpoint", "database", "db", "endpoint",
        "fastapi", "http", "jwt", "langgraph", "migration", "model", "orm",
        "pgvector", "postgres", "postgresql", "pydantic", "pytest", "rls",
        "schema", "sql", "sqlalchemy", "table",
    }
)


def _tokenize(text: str) -> list[str]:
    return [
        tok
        for tok in TOKEN_RE.findall(text.lower())
        if len(tok) > 1 and tok not in STOPWORDS
    ]


def _extract_active_block(decision_body: str) -> tuple[str | None, str]:
    matches = list(ACTIVE_REVISION_ID_RE.finditer(decision_body))
    if not matches:
        return None, ""
    active = matches[-1]
    rev = active.group(1)
    tail = decision_body[active.end() :]
    next_rev = re.search(r"^- \*\*r\d+\b", tail, re.MULTILINE)
    if next_rev:
        tail = tail[: next_rev.start()]
    return rev, tail.strip()


def _first_sentence(active_block: str) -> str:
    clean = re.sub(
        r"^\s*-\s+\*\*(?:Reason|Acceptance Criteria|Upstream):.*$",
        "",
        active_block,
        flags=re.MULTILINE | re.DOTALL,
    )
    text = " ".join(clean.lstrip("*: ").split())
    if not text:
        return ""
    period = text.find(". ")
    summary = text[: period + 1] if 0 < period < 180 else text[:180]
    return summary.strip()


def _parse_upstream_refs(decision_body: str) -> list[dict[str, str | None]]:
    line = UPSTREAM_LINE_RE.search(decision_body)
    if not line:
        return []
    return [
        {"id": f"{mod}:{did}", "pin": pin or None}
        for mod, did, pin in UPSTREAM_REF_RE.findall(line.group(1))
    ]


def _parse_module_prereqs(spec_text: str) -> list[str]:
    dep_match = re.search(r"^- \*\*Depends On:\*\*(.*)$", spec_text, re.MULTILINE)
    if not dep_match:
        return []
    prereqs: list[str] = []
    for mod, raw_ids in MODULE_DEP_RE.findall(dep_match.group(1)):
        if mod == "None":
            continue
        for did in re.findall(r"D-\d+", raw_ids or ""):
            prereqs.append(f"{mod}:{did}")
    return prereqs


def _infer_layer(module: str, title: str, decision_body: str) -> str:
    if module == "spec-roadmap":
        return "governance"
    if module == "frontend-foundation":
        return "frontend"
    if title.endswith("UI") or "frontend/src/" in decision_body:
        return "frontend"
    return "backend"


def _expected_test_patterns(
    module: str,
    decision_id: str,
    revision: str | None,
    layer: str,
    owned_paths: tuple[str, ...],
    decision_body: str,
) -> list[str]:
    if not revision:
        return []
    d_num = decision_id.lower().replace("-", "")
    r_num = revision.removeprefix("r")
    patterns: list[str] = []
    if layer == "frontend":
        explicit = re.findall(r"`(frontend/[^`]+d\d+_r\d+[^`]*\.test\.tsx?)`", decision_body)
        if explicit:
            patterns.extend(explicit)
        else:
            fe_dirs = [
                p.rstrip("/") for p in owned_paths if p.startswith("frontend/src/") and p.endswith("/")
            ]
            dedicated_test_dir = next(
                (p for p in fe_dirs if p.endswith("__tests__")),
                None,
            )
            if dedicated_test_dir:
                patterns.append(f"{dedicated_test_dir}/{d_num}_r{r_num}*.test.tsx")
            else:
                for fe_dir in fe_dirs:
                    patterns.append(f"{fe_dir}/__tests__/{d_num}_r{r_num}*.test.tsx")
    else:
        be_test_dir = next(
            (p.rstrip("/") for p in owned_paths if p.startswith("backend/tests/") and p.endswith("/")),
            None,
        )
        if be_test_dir:
            patterns.append(f"{be_test_dir}/test_{d_num}_r{r_num}*.py")
    return patterns


def build_index(modules_dir: Path = MODULES_DIR) -> dict[str, Any]:
    """Build a compact decision index and dependency graph from module specs."""
    modules_meta: dict[str, list[str]] = {}
    entries: dict[str, dict[str, Any]] = {}

    for spec_path in sorted(modules_dir.glob("*/spec.md")):
        module = spec_path.parent.name
        text = spec_path.read_text(encoding="utf-8")
        contract = parse_module_contract(spec_path)
        modules_meta[module] = list(contract.owned_paths)
        module_prereqs = _parse_module_prereqs(text)

        headings = list(DECISION_TITLE_RE.finditer(text))
        for idx, match in enumerate(headings):
            did = match.group(1)
            title = match.group(2).strip()
            end = headings[idx + 1].start() if idx + 1 < len(headings) else len(text)
            body = text[match.end() : end]

            rev, active_block = _extract_active_block(body)
            layer = _infer_layer(module, title, body)
            explicit_upstream = _parse_upstream_refs(body)

            # Module-level prerequisites apply to backend decisions unless overridden.
            upstream_map: dict[str, str | None] = {}
            if layer != "frontend":
                for prereq in module_prereqs:
                    upstream_map[prereq] = None
            for ref in explicit_upstream:
                upstream_map[str(ref["id"])] = ref["pin"]

            full_id = f"{module}:{did}"
            summary = _first_sentence(active_block)

            entries[full_id] = {
                "id": full_id,
                "module": module,
                "decision": did,
                "title": title,
                "rev": rev,
                "layer": layer,
                "summary": summary,
                "upstream": [
                    f"{uid}@{pin}" if pin else uid
                    for uid, pin in sorted(upstream_map.items())
                ],
                "downstream": [],
                "stale_upstream": [],
                "test_patterns": _expected_test_patterns(
                    module, did, rev, layer, contract.owned_paths, body
                ),
            }

    # Populate reverse edges and detect @rX pin drift.
    for full_id, entry in entries.items():
        for raw_ref in entry["upstream"]:
            target_id, _, pin = raw_ref.partition("@")
            target = entries.get(target_id)
            if target is None:
                continue
            if full_id not in target["downstream"]:
                target["downstream"].append(full_id)
            if pin and target["rev"] and pin != target["rev"]:
                entry["stale_upstream"].append(
                    {
                        "id": target_id,
                        "pinned": pin,
                        "current": target["rev"],
                    }
                )

    for entry in entries.values():
        entry["downstream"].sort()

    return {
        "version": 1,
        "modules": modules_meta,
        "decisions": [entries[key] for key in sorted(entries)],
    }


def write_index(
    output: Path = DEFAULT_INDEX_PATH, modules_dir: Path = MODULES_DIR
) -> dict[str, Any]:
    data = build_index(modules_dir=modules_dir)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Keep each module/decision on one compact line so reading INDEX.json uses minimal tokens.
    lines = ['{', '  "version": 1,', '  "modules": {']
    mod_items = list(data["modules"].items())
    for idx, (mod, paths) in enumerate(mod_items):
        comma = "," if idx + 1 < len(mod_items) else ""
        lines.append(f"    {json.dumps(mod)}: {json.dumps(paths, ensure_ascii=True)}{comma}")
    lines.append('  },')
    lines.append('  "decisions": [')
    for idx, entry in enumerate(data["decisions"]):
        comma = "," if idx + 1 < len(data["decisions"]) else ""
        lines.append("    " + json.dumps(entry, ensure_ascii=True) + comma)
    lines.append("  ]")
    lines.append("}")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return data


def load_index(
    index_path: Path = DEFAULT_INDEX_PATH, modules_dir: Path = MODULES_DIR
) -> dict[str, Any]:
    if index_path.is_file():
        return json.loads(index_path.read_text(encoding="utf-8"))
    return build_index(modules_dir=modules_dir)


def route_prompt(
    prompt: str,
    files: list[str] | None = None,
    limit: int = 3,
    index_data: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Rank only the most relevant decisions for a prompt or changed file list."""
    data = index_data or load_index()
    prompt_lower = prompt.lower()
    prompt_tokens = set(_tokenize(prompt))
    wants_frontend = bool(prompt_tokens & FRONTEND_HINTS)
    wants_backend = bool(prompt_tokens & BACKEND_HINTS)
    file_list = files or []

    explicit_refs = {
        f"{m.lower()}:{d.upper()}"
        for m, d in re.findall(r"\b([a-z0-9-]+)(?::|\s+)(D-\d+)\b", prompt, re.IGNORECASE)
    }

    modules_map = data.get("modules", {})
    scored: list[tuple[int, dict[str, Any], list[str]]] = []
    for entry in data.get("decisions", []):
        score = 0
        if entry["id"].lower() in explicit_refs:
            score += 60
        if entry["module"] in prompt_lower:
            score += 18

        title_tokens = set(_tokenize(entry["title"]))
        mod_tokens = set(_tokenize(entry["module"].replace("-", " ")))
        summary_tokens = set(_tokenize(entry.get("summary", "")))

        score += 7 * len(prompt_tokens & title_tokens)
        score += 4 * len(prompt_tokens & mod_tokens)
        score += 3 * len(prompt_tokens & (summary_tokens - title_tokens - mod_tokens))

        if wants_frontend and entry["layer"] == "frontend":
            score += 6
        if wants_backend and entry["layer"] == "backend":
            score += 6
        owned = modules_map.get(entry["module"], [])
        if file_list and any(path_is_allowed(f, tuple(owned)) for f in file_list):
            score += 30

        if score > 0:
            scored.append((score, entry, owned))

    scored.sort(key=lambda item: (-item[0], item[1]["id"]))
    results = []
    for score, entry, owned in scored[:limit]:
        results.append(
            {
                "id": entry["id"],
                "score": score,
                "rev": entry["rev"],
                "layer": entry["layer"],
                "title": entry["title"],
                "summary": entry["summary"],
                "context_cmd": f"./scripts/dev.sh context {entry['module']} {entry['decision']}",
                "downstream": entry["downstream"],
                "owned_paths": owned,
            }
        )
    return results


def _resolve_glob_files(patterns: list[str], root: Path) -> list[str]:
    matched: list[str] = []
    for pattern in patterns:
        if "*" in pattern:
            found = sorted(
                p.relative_to(root).as_posix()
                for p in root.glob(pattern)
                if p.is_file()
            )
            matched.extend(found)
        elif (root / pattern).is_file():
            matched.append(pattern)
    return sorted(dict.fromkeys(matched))


def analyze_impact(
    targets: list[str],
    index_data: dict[str, Any] | None = None,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Compute downstream blast radius, UI sync flags, and selective regression tests."""
    data = index_data or load_index()
    by_id = {entry["id"]: entry for entry in data.get("decisions", [])}

    unknown = [t for t in targets if t not in by_id]
    if unknown:
        raise ValueError(f"Unknown decision(s): {', '.join(unknown)}")

    visited: set[str] = set(targets)
    queue: deque[str] = deque(targets)
    downstream: list[str] = []

    while queue:
        current = queue.popleft()
        for nxt in by_id[current].get("downstream", []):
            if nxt not in visited:
                visited.add(nxt)
                downstream.append(nxt)
                queue.append(nxt)

    downstream.sort()
    all_affected = sorted(visited)
    impacted_frontend = [
        did for did in downstream if by_id[did]["layer"] == "frontend"
    ]
    stale_sync = []
    for did in all_affected:
        for stale in by_id[did].get("stale_upstream", []):
            stale_sync.append({"decision": did, **stale})

    backend_patterns: list[str] = []
    frontend_patterns: list[str] = []
    owned_paths: set[str] = set()

    modules_map = data.get("modules", {})
    for did in all_affected:
        entry = by_id[did]
        owned_paths.update(modules_map.get(entry["module"], []))
        if entry["layer"] == "frontend":
            frontend_patterns.extend(entry.get("test_patterns", []))
        else:
            backend_patterns.extend(entry.get("test_patterns", []))

    return {
        "targets": sorted(targets),
        "downstream": downstream,
        "impacted_frontend": impacted_frontend,
        "stale_sync": stale_sync,
        "impacted_owned_paths": sorted(owned_paths),
        "regression_patterns": {
            "backend": sorted(dict.fromkeys(backend_patterns)),
            "frontend": sorted(dict.fromkeys(frontend_patterns)),
        },
        "existing_regression_tests": {
            "backend": _resolve_glob_files(backend_patterns, root),
            "frontend": _resolve_glob_files(frontend_patterns, root),
        },
    }


def _targets_from_git_diff(base_ref: str, index_data: dict[str, Any]) -> list[str]:
    paths = changed_files(base_ref, ROOT)
    modules_map = index_data.get("modules", {})
    targets: set[str] = set()
    for entry in index_data.get("decisions", []):
        owned = tuple(modules_map.get(entry["module"], []))
        spec_rel = f"specs/modules/{entry['module']}/spec.md"
        for path in paths:
            if path == spec_rel:
                diff = subprocess.run(
                    ["git", "diff", base_ref, "--", spec_rel],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if entry["decision"] in diff.stdout:
                    targets.add(entry["id"])
            elif path_is_allowed(path, owned) and not path.startswith("specs/"):
                targets.add(entry["id"])
    return sorted(targets)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    idx_cmd = sub.add_parser("index", help="Regenerate specs/INDEX.json")
    idx_cmd.add_argument("--output", type=Path, default=DEFAULT_INDEX_PATH)

    route_cmd = sub.add_parser("route", help="Route a prompt to minimal impacted specs")
    route_cmd.add_argument("prompt", help="User prompt or task summary")
    route_cmd.add_argument("--files", nargs="*", default=[], help="Optional changed paths")
    route_cmd.add_argument("--limit", type=int, default=3)
    route_cmd.add_argument("--json", action="store_true")

    imp_cmd = sub.add_parser("impact", help="Analyze downstream blast radius & regression scope")
    imp_cmd.add_argument("module", nargs="?", help="Module slug (optional if --git-diff)")
    imp_cmd.add_argument("decision", nargs="?", help="Decision ID (optional if --git-diff)")
    imp_cmd.add_argument("--git-diff", dest="git_diff", help="Infer targets from diff against ref")
    imp_cmd.add_argument("--json", action="store_true")

    args = parser.parse_args()

    if args.command == "index":
        data = write_index(output=args.output)
        rel = args.output.relative_to(ROOT) if args.output.is_relative_to(ROOT) else args.output
        print(f"Indexed {len(data['decisions'])} decisions into {rel}")
        return 0

    index_data = build_index()

    if args.command == "route":
        hits = route_prompt(args.prompt, files=args.files, limit=args.limit, index_data=index_data)
        if args.json:
            print(json.dumps({"hits": hits}, indent=2))
            return 0
        if not hits:
            print("No matching decisions found. Inspect specs/INDEX.json or specify <module> <D-ID>.")
            return 0
        print(f"Top {len(hits)} impacted decision(s):")
        for hit in hits:
            downstream = ", ".join(hit["downstream"]) or "none"
            print(
                f"- {hit['id']} ({hit['rev'] or 'NONE'}, {hit['layer']}): {hit['title']}\n"
                f"  Load context: {hit['context_cmd']}\n"
                f"  Downstream: {downstream}"
            )
        return 0

    if args.command == "impact":
        if args.git_diff:
            targets = _targets_from_git_diff(args.git_diff, index_data)
            if not targets:
                if args.json:
                    print(json.dumps({"targets": [], "downstream": [], "impacted_frontend": [], "stale_sync": []}, indent=2))
                else:
                    print(f"No spec decisions matched changes against {args.git_diff}.")
                return 0
        elif args.module and args.decision:
            targets = [f"{args.module}:{args.decision}"]
        else:
            parser.error("impact requires <module> <D-ID> or --git-diff <ref>")

        try:
            report = analyze_impact(targets, index_data=index_data)
        except ValueError as err:
            print(f"spec_intel: {err}", file=sys.stderr)
            return 2

        if args.json:
            print(json.dumps(report, indent=2))
            return 0

        print("Targets: " + ", ".join(report["targets"]))
        print("Downstream impacted: " + (", ".join(report["downstream"]) or "none"))
        print("Impacted frontend UI: " + (", ".join(report["impacted_frontend"]) or "none"))
        if report["stale_sync"]:
            print("Stale UI/Upstream pins (Needs Sync):")
            for item in report["stale_sync"]:
                print(
                    f"  - {item['decision']} pinned to {item['id']}@{item['pinned']} "
                    f"(current: {item['current']})"
                )
        else:
            print("Stale UI/Upstream pins: none")
        print("Selective backend tests: " + (", ".join(report["regression_patterns"]["backend"]) or "none"))
        print("Selective frontend tests: " + (", ".join(report["regression_patterns"]["frontend"]) or "none"))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
