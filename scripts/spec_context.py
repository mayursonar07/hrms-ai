"""Print the minimum spec context needed to work on one module decision.

Usage: python scripts/spec_context.py <module-slug> <D-ID>

Replaces reading SPEC.md, OPEN_QUESTIONS.md and every module spec in full.
It only reports; `spec_gate.py` remains the enforcing gate.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    from scripts.spec_gate import (
        ACTIVE_REVISION_ID_RE,
        DECISION_RE,
        MODULES_DIR,
        ROOT,
        blocking_modules,
        parse_module_contract,
    )
    from scripts.spec_intel import build_index
except ImportError:
    from spec_gate import (
        ACTIVE_REVISION_ID_RE,
        DECISION_RE,
        MODULES_DIR,
        ROOT,
        blocking_modules,
        parse_module_contract,
    )
    from spec_intel import build_index

OPEN_QUESTIONS = ROOT / "specs" / "OPEN_QUESTIONS.md"
REVISION_HEADING_RE = re.compile(r"^- \*\*(r\d+)\b", re.MULTILINE)


def decision_text(spec: Path, decision: str, *, include_history: bool = False) -> str | None:
    text = spec.read_text(encoding="utf-8")
    matches = list(DECISION_RE.finditer(text))
    for index, match in enumerate(matches):
        if match.group(1) != decision:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.start() : end].strip()
        if include_history:
            return block
        return _prune_superseded_revisions(block)
    return None


def _prune_superseded_revisions(block: str) -> str:
    """Keep only the heading and active revision(s) to minimize context tokens."""
    active_matches = list(ACTIVE_REVISION_ID_RE.finditer(block))
    if not active_matches:
        return block
    rev_matches = list(REVISION_HEADING_RE.finditer(block))
    if len(rev_matches) <= len(active_matches):
        return block

    heading_end = rev_matches[0].start()
    header = block[:heading_end].rstrip()
    active_chunks: list[str] = []
    for idx, rev_match in enumerate(rev_matches):
        start = rev_match.start()
        end = rev_matches[idx + 1].start() if idx + 1 < len(rev_matches) else len(block)
        chunk = block[start:end].strip()
        if ACTIVE_REVISION_ID_RE.match(chunk):
            active_chunks.append(chunk)
    superseded_count = len(rev_matches) - len(active_chunks)
    pruned_note = f"_({superseded_count} superseded revision(s) omitted; pass --history to view)_"
    return "\n\n".join([header, pruned_note, *active_chunks])


def question_blocks(section: str) -> list[str]:
    return [
        block.strip()
        for block in re.split(r"(?=^- \*\*\[OQ-)", section, flags=re.MULTILINE)
        if block.strip().startswith("- **[OQ-")
    ]


def open_questions_for(modules: set[str]) -> tuple[list[str], list[str]]:
    text = OPEN_QUESTIONS.read_text(encoding="utf-8")
    blocking_section = re.search(
        r"^## Blocking\b(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL
    )
    non_blocking_section = re.search(
        r"^## Non-Blocking\b(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL
    )

    def relevant(section: re.Match[str] | None) -> list[str]:
        if not section:
            return []
        found = []
        for block in question_blocks(section.group(1)):
            header = block.splitlines()[0]
            if any(f"`{module}`" in header for module in modules):
                found.append(block)
        return found

    return relevant(blocking_section), relevant(non_blocking_section)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module")
    parser.add_argument("decision")
    parser.add_argument(
        "--history",
        action="store_true",
        help="Include [Superseded] revisions in output",
    )
    args = parser.parse_args()

    spec = MODULES_DIR / args.module / "spec.md"
    if not spec.is_file():
        print(f"Unknown module: {args.module}", file=sys.stderr)
        return 2
    section = decision_text(spec, args.decision, include_history=args.history)
    if section is None:
        print(f"{args.decision} not found in {spec.relative_to(ROOT)}", file=sys.stderr)
        return 2

    contract = parse_module_contract(spec)
    revision = contract.active_revisions.get(args.decision)
    scope = {args.module, *contract.dependencies}
    blocking, non_blocking = open_questions_for(scope)
    # Mirror spec_gate: a blocking question on the module or a dependency stops work.
    blocked_by = blocking_modules(OPEN_QUESTIONS) & scope

    index_data = build_index(MODULES_DIR)
    entry = next(
        (item for item in index_data["decisions"] if item["id"] == f"{args.module}:{args.decision}"),
        None,
    )

    print(f"# {args.module} {args.decision} (active revision: {revision or 'NONE'})")
    print(f"Spec: {spec.relative_to(ROOT)}")
    print(f"Depends On: {', '.join(contract.dependencies) or 'None'}")
    print("Owned Paths: " + ", ".join(contract.owned_paths))
    if entry and entry.get("test_patterns"):
        print("Acceptance tests: " + ", ".join(entry["test_patterns"]))
    elif revision:
        test_dir = args.module.replace("-", "_")
        number = args.decision.removeprefix("D-")
        print(
            f"Acceptance tests: backend/tests/{test_dir}/"
            f"test_d{number}_{revision}*.py"
        )
    print(f"PR line: Spec-Decision: {args.module}:{args.decision}")
    if entry and entry.get("downstream"):
        print("Impacts (downstream): " + ", ".join(entry["downstream"]))
    if entry and entry.get("stale_upstream"):
        stale_desc = ", ".join(
            f"{s['id']} (pinned {s['pinned']}, current {s['current']})"
            for s in entry["stale_upstream"]
        )
        print("Needs UI/Upstream Sync: " + stale_desc)

    print("\n## Decision\n" + section)

    for dependency in contract.dependencies:
        dep_spec = MODULES_DIR / dependency / "spec.md"
        if not dep_spec.is_file():
            print(f"\n## Dependency {dependency}: SPEC MISSING (stop, propose spec)")
            continue
        dep = parse_module_contract(dep_spec)
        states = ", ".join(
            f"{d}={'active' if ok else 'NO ACTIVE REVISION'}"
            for d, ok in dep.decisions.items()
        )
        print(f"\n## Dependency {dependency}: {states}")

    print("\n## Blocking open questions")
    print("\n".join(blocking) if blocking else "None apply.")
    if blocked_by:
        print("\nSTOP: blocking questions affect: " + ", ".join(sorted(blocked_by)))
    if non_blocking:
        print("\n## Non-blocking (use documented default)")
        print("\n".join(non_blocking))
    return 1 if blocked_by else 0


if __name__ == "__main__":
    raise SystemExit(main())
