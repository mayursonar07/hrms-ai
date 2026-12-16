"""Compare spec decisions with a read-only Jira issue snapshot."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from scripts.generate_roadmap import (
    ACTIVE_REVISION_RE,
    DECISION_RE,
    DEPENDENCY_RE,
    extract_field,
)
from scripts.jira_batches import DECISION_REF_RE

ROOT = Path(__file__).resolve().parents[3]
SHARED_SPECS = ("specs/SPEC.md", "specs/OPEN_QUESTIONS.md")
NEXT_REVISION_RE = re.compile(r"^- \*\*r\d+\s+\(", re.MULTILINE)


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=False
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout


def read_specs(root: Path, ref: str | None) -> dict[str, str]:
    if ref is None:
        paths = sorted((root / "specs" / "modules").glob("*/spec.md"))
        if not paths:
            raise ValueError("No current module specs found")
        paths += [root / path for path in SHARED_SPECS]
        missing = [str(path) for path in paths if not path.is_file()]
        if missing:
            raise ValueError(f"Missing shared spec: {', '.join(missing)}")
        return {path.relative_to(root).as_posix(): path.read_text() for path in paths}

    git(root, "rev-parse", "--verify", f"{ref}^{{commit}}")
    names = git(root, "ls-tree", "-r", "--name-only", ref, "--", "specs").splitlines()
    paths = sorted(
        name for name in names
        if re.fullmatch(r"specs/modules/[^/]+/spec\.md", name) or name in SHARED_SPECS
    )
    if any(path not in paths for path in SHARED_SPECS):
        raise ValueError(f"{ref}: missing shared spec")
    if not any(path.startswith("specs/modules/") for path in paths):
        raise ValueError(f"{ref}: no module specs found")
    return {path: git(root, "show", f"{ref}:{path}") for path in paths}


def parse_specs(files: dict[str, str]) -> dict[str, dict[str, Any]]:
    decisions: dict[str, dict[str, Any]] = {}
    for path, text in sorted(files.items()):
        match = re.fullmatch(r"specs/modules/([^/]+)/spec\.md", path)
        if not match:
            continue
        module = match.group(1)
        headings = list(DECISION_RE.finditer(text))
        metadata = text[:headings[0].start()] if headings else text
        dependencies = extract_field(text, "Depends On")
        prerequisites = sorted({
            f"{dep.group(1)}:{decision}"
            for dep in DEPENDENCY_RE.finditer(dependencies)
            for decision in re.findall(r"D-\d+", dep.group(2) or "")
        })
        for index, heading in enumerate(headings):
            ref = f"{module}:{heading.group(1)}"
            if ref in decisions:
                raise ValueError(f"Duplicate decision {ref} in {path}")
            end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
            block = text[heading.end():end]
            active = list(ACTIVE_REVISION_RE.finditer(block))
            if len(active) > 1:
                raise ValueError(f"Multiple active revisions for {ref}")
            revision = active[0].group(1) if active else None
            active_text = ""
            if active:
                tail = block[active[0].start():]
                following = NEXT_REVISION_RE.search(tail, active[0].end() - active[0].start())
                active_text = tail[:following.start() if following else None].strip()
            decisions[ref] = {
                "module": module,
                "id": heading.group(1),
                "title": heading.group(2).strip(),
                "revision": revision,
                "active_text": active_text,
                "metadata": metadata,
                "prerequisites": prerequisites,
                "spec": path,
            }
    return decisions


def load_issues(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("data"), dict):
        data = data["data"]
    if not isinstance(data, dict) or not isinstance(data.get("issues"), list):
        raise TypeError("Jira snapshot must contain an 'issues' list")
    if (
        data.get("isLast") is False
        or data.get("nextPageToken")
        or data.get("complete") is not True
    ):
        raise ValueError("Jira snapshot is not marked complete; fetch every page")
    issues = []
    seen: set[str] = set()
    for item in data["issues"]:
        if not isinstance(item, dict):
            raise TypeError("Each Jira issue must be an object")
        fields = item.get("fields", item)
        if not isinstance(fields, dict):
            raise TypeError("Jira issue fields must be an object")
        key, summary, labels = item.get("key"), fields.get("summary"), fields.get("labels")
        if not isinstance(key, str) or not key or not isinstance(summary, str):
            raise ValueError("Each Jira issue needs a key and summary")
        if not isinstance(labels, list) or not all(isinstance(label, str) for label in labels):
            raise ValueError(f"{key}: labels must be a list of strings")
        if key in seen:
            raise ValueError(f"Duplicate Jira key: {key}")
        seen.add(key)
        issues.append({"key": key, "summary": summary, "labels": labels})
    return issues


def issue_refs(issue: dict[str, Any], known: set[str]) -> set[str]:
    refs = {
        f"{module.lower()}:{decision.upper()}"
        for value in [issue["summary"], *issue["labels"]]
        for module, decision in DECISION_REF_RE.findall(value)
    }
    modules = {ref.split(":")[0] for ref in known}
    labels = {label.lower() for label in issue["labels"]}
    refs.update(
        ref for ref in known
        if ref.split(":")[0] in modules & labels and ref.split(":")[1].lower() in labels
    )
    return refs


def build_plan(
    before: dict[str, str], after: dict[str, str], issues: list[dict[str, Any]]
) -> dict[str, Any]:
    old, current = parse_specs(before), parse_specs(after)
    all_refs = set(old) | set(current)
    reasons: dict[str, set[str]] = {}
    for ref in all_refs:
        previous, present = old.get(ref), current.get(ref)
        if previous is None:
            reasons.setdefault(ref, set()).add("added")
        elif present is None:
            reasons.setdefault(ref, set()).add("removed")
        else:
            if (previous["title"], previous["revision"], previous["active_text"]) != (
                present["title"], present["revision"], present["active_text"]
            ):
                reasons.setdefault(ref, set()).add("active_decision_changed")
            if previous["metadata"] != present["metadata"]:
                reasons.setdefault(ref, set()).add("module_contract_changed")
    for path in SHARED_SPECS:
        if before.get(path) != after.get(path):
            for ref in current:
                reasons.setdefault(ref, set()).add("shared_spec_changed")

    pending = list(reasons)
    visited = set(pending)
    while pending:
        changed = pending.pop()
        for ref, decision in current.items():
            if changed in decision["prerequisites"]:
                reasons.setdefault(ref, set()).add(f"upstream:{changed}")
                if ref not in visited:
                    visited.add(ref)
                    pending.append(ref)

    matches: dict[str, list[str]] = {ref: [] for ref in all_refs}
    ambiguous, unmapped = [], []
    for issue in issues:
        refs = issue_refs(issue, all_refs)
        if len(refs) > 1:
            ambiguous.append({"key": issue["key"], "refs": sorted(refs)})
        elif not refs or not refs <= all_refs:
            unmapped.append({"key": issue["key"], "refs": sorted(refs)})
        else:
            matches[next(iter(refs))].append(issue["key"])

    affected = []
    for ref in sorted(reasons):
        previous, present = old.get(ref), current.get(ref)
        keys = sorted(matches[ref])
        conflicts = sorted(item["key"] for item in ambiguous if ref in item["refs"])
        if present is None:
            mapping = "removed_decision"
        elif present["revision"] is None:
            mapping = "no_active_revision"
        elif conflicts:
            mapping = "ambiguous"
        elif len(keys) > 1:
            mapping = "duplicate"
        elif not keys:
            mapping = "missing"
        else:
            mapping = "matched"
        affected.append({
            "ref": ref,
            "spec": (present or previous)["spec"],
            "old_revision": previous["revision"] if previous else None,
            "revision": present["revision"] if present else None,
            "reasons": sorted(reasons[ref]),
            "mapping": mapping,
            "issues": sorted(set(keys + conflicts)),
        })
    return {"affected": affected, "ambiguous_issues": ambiguous, "unmapped_issues": unmapped}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="main", help="Git ref to compare (default: main)")
    parser.add_argument("--issues", required=True, type=Path, help="Complete Jira JSON snapshot")
    args = parser.parse_args()
    try:
        before = read_specs(ROOT, args.base)
        after = read_specs(ROOT, None)
        issues = load_issues(args.issues)
        plan = build_plan(before, after, issues)
    except (OSError, TypeError, ValueError) as error:
        print(f"jira-spec-align: {error}", file=sys.stderr)
        return 2
    print(json.dumps({"base": args.base, **plan}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
