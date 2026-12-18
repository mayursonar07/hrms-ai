#!/usr/bin/env python3
"""Validate module decision, open-question, and changed-path scope."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MODULES_DIR = ROOT / "specs" / "modules"
DECISION_RE = re.compile(r"^###\s+(D-\d+):", re.MULTILINE)
ACTIVE_REVISION_RE = re.compile(r"^-\s+\*\*r\d+[^\n]*\[Active\]", re.MULTILINE)
ACTIVE_REVISION_ID_RE = re.compile(
    r"^-\s+\*\*(r\d+)[^\n]*\[Active\]", re.MULTILINE
)
MODULES_RE = re.compile(
    r"(?:\|\s*Modules:\*\*|\*\*Modules:\*\*)\s*([^|]+)"
)


@dataclass(frozen=True)
class ModuleContract:
    dependencies: tuple[str, ...]
    owned_paths: tuple[str, ...]
    decisions: dict[str, bool]
    active_revisions: dict[str, str | None]
    has_acceptance_criteria: dict[str, bool]


def parse_module_contract(path: Path) -> ModuleContract:
    text = path.read_text(encoding="utf-8")
    dependency_match = re.search(r"^- \*\*Depends On:\*\*(.*)$", text, re.MULTILINE)
    dependencies = (
        tuple(re.findall(r"`([a-z0-9-]+)`", dependency_match.group(1)))
        if dependency_match
        else ()
    )

    owned_match = re.search(r"^- \*\*Owned Paths:\*\*(.*)$", text, re.MULTILINE)
    owned_paths = (
        tuple(
            path.strip().strip("`")
            for path in owned_match.group(1).split(",")
            if path.strip()
        )
        if owned_match
        else ()
    )

    decision_matches = list(DECISION_RE.finditer(text))
    decisions: dict[str, bool] = {}
    active_revisions: dict[str, str | None] = {}
    acceptance_criteria: dict[str, bool] = {}
    for index, match in enumerate(decision_matches):
        end = (
            decision_matches[index + 1].start()
            if index + 1 < len(decision_matches)
            else len(text)
        )
        decision_text = text[match.end():end]
        active_match = ACTIVE_REVISION_ID_RE.search(decision_text)
        decisions[match.group(1)] = bool(active_match)
        active_revisions[match.group(1)] = (
            active_match.group(1) if active_match else None
        )
        acceptance_criteria[match.group(1)] = bool(
            re.search(r"^\s*-\s+\*\*Acceptance Criteria:\*\*", decision_text, re.MULTILINE)
        )
    return ModuleContract(
        dependencies, owned_paths, decisions, active_revisions, acceptance_criteria
    )


def blocking_modules(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    blocking = re.search(
        r"^## Blocking\b(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL
    )
    if not blocking:
        return set()
    modules: set[str] = set()
    for match in MODULES_RE.finditer(blocking.group(1)):
        modules.update(re.findall(r"`([a-z0-9-]+)`", match.group(1)))
    return modules


def changed_files(base: str, root: Path = ROOT) -> list[str]:
    def git(*args: str) -> list[str]:
        result = subprocess.run(
            ["git", *args],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
        return [line for line in result.stdout.splitlines() if line]

    paths = set(
        git("diff", "--name-only", "--diff-filter=ACMRTD", f"{base}...HEAD")
    )
    paths.update(git("diff", "--name-only", "--diff-filter=ACMRTD", "HEAD"))
    paths.update(git("ls-files", "--others", "--exclude-standard"))
    return sorted(paths)


def path_is_allowed(path: str, prefixes: tuple[str, ...]) -> bool:
    normalized = path.replace("\\", "/")
    normalized = normalized.removeprefix("./")
    normalized = normalized.lstrip("/")
    return any(
        normalized == prefix.rstrip("/")
        or normalized.startswith(prefix.rstrip("/") + "/")
        for prefix in prefixes
    )


def is_shared_spec_path(path: str) -> bool:
    normalized = path.replace("\\", "/").removeprefix("./")
    parts = PurePosixPath(normalized).parts
    if ".." in parts:
        return False
    return (
        (len(parts) >= 2 and parts[0] == "specs" and parts[-1].endswith(".md"))
        or normalized in {
            "AGENTS.md",
            "backend/tests/test_spec_gate.py",
            "scripts/templates/dashboard.template.html",
            "specs/dashboard.html",
            "specs/INDEX.json",
        }
        or (
            len(parts) == 4
            and parts[:2] == (".agents", "skills")
            and parts[-1] == "SKILL.md"
        )
        or (
            len(parts) == 4
            and parts[:3] == ("backend", "tests", "spec_roadmap")
            and parts[-1].startswith("test_")
            and parts[-1].endswith(".py")
        )
    )


def validate(
    module: str,
    decision: str,
    paths: list[str],
    extra_allowed: tuple[str, ...] = (),
) -> list[str]:
    spec_path = MODULES_DIR / module / "spec.md"
    if not spec_path.is_file():
        return [f"Unknown module or missing spec: {module}"]

    contract = parse_module_contract(spec_path)
    errors: list[str] = []
    if not contract.owned_paths:
        errors.append(f"No Owned Paths are defined in {spec_path.relative_to(ROOT)}")
    if decision not in contract.decisions:
        errors.append(f"{decision} is not defined in {spec_path.relative_to(ROOT)}")
    elif not contract.decisions[decision]:
        errors.append(f"{decision} has no [Active] revision")
    elif not contract.has_acceptance_criteria.get(decision, False):
        errors.append(f"{decision} has no Acceptance Criteria")

    affected_modules = {module, *contract.dependencies}
    unresolved = sorted(
        affected_modules
        & blocking_modules(ROOT / "specs" / "OPEN_QUESTIONS.md")
    )
    if unresolved:
        errors.append(
            "Blocking open questions affect: " + ", ".join(unresolved)
        )

    allowed = (
        *contract.owned_paths,
        f"specs/modules/{module}/spec.md",
        "specs/OPEN_QUESTIONS.md",
        *extra_allowed,
    )
    for path in paths:
        if not path_is_allowed(path, allowed) and not is_shared_spec_path(path):
            errors.append(f"Changed path is outside owned/approved paths: {path}")

    active_revision = contract.active_revisions.get(decision)
    test_directory = next(
        (
            path.rstrip("/")
            for path in contract.owned_paths
            if path.startswith("backend/tests/") and path.endswith("/")
        ),
        None,
    )
    frontend_dirs = tuple(
        path.rstrip("/")
        for path in contract.owned_paths
        if path.startswith("frontend/")
    )
    if active_revision and (test_directory or frontend_dirs):
        decision_number = decision.lower().replace("-", "")
        revision_number = active_revision.removeprefix("r")
        backend_changed = any(
            path_is_allowed(path, contract.owned_paths)
            and not path.replace("\\", "/").startswith("backend/tests/")
            and not path.replace("\\", "/").startswith("frontend/")
            for path in paths
        )
        frontend_changed = any(
            path_is_allowed(path, contract.owned_paths)
            and path.replace("\\", "/").startswith("frontend/")
            and "__tests__" not in path.replace("\\", "/")
            and ".test." not in Path(path).name
            for path in paths
        )
        if backend_changed and test_directory:
            test_directory_prefix = test_directory + "/"
            expected_prefix = f"test_{decision_number}_r{revision_number}"
            has_decision_test = any(
                path.replace("\\", "/").startswith(test_directory_prefix)
                and Path(path).name.startswith(expected_prefix)
                and Path(path).suffix == ".py"
                for path in paths
            )
            if not has_decision_test:
                errors.append(
                    "Implementation changes must include an acceptance test in "
                    f"{test_directory_prefix}{expected_prefix}*.py"
                )
        if frontend_changed and frontend_dirs:
            expected_fe_prefix = f"{decision_number}_r{revision_number}"
            has_fe_test = any(
                path_is_allowed(path, frontend_dirs)
                and Path(path).name.startswith(expected_fe_prefix)
                and ".test.ts" in Path(path).name
                for path in paths
            )
            if not has_fe_test:
                errors.append(
                    "Frontend implementation changes must include an acceptance test "
                    f"matching {expected_fe_prefix}*.test.tsx inside owned frontend paths"
                )
    return errors


def decisions_from_pr_event(event_path: Path) -> tuple[str, tuple[str, ...]]:
    """Return the module and the decisions declared in the PR body.

    A PR may declare one decision or several, but all must be in one module
    and none may repeat."""
    try:
        event = json.loads(event_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read GitHub pull request event: {error}") from error
    body = event.get("pull_request", {}).get("body") or ""
    matches = re.findall(
        r"(?m)^\s*Spec-Decision:\s*([a-z0-9-]+)\s*:\s*(D-\d+)\s*$",
        body,
    )
    if not matches:
        raise ValueError(
            "Pull request body must contain at least one line in the form "
            "`Spec-Decision: <module-slug>:<D-ID>`."
        )
    modules = {module for module, _ in matches}
    if len(modules) > 1:
        raise ValueError(
            "Spec-Decision lines must all name the same module; found: "
            + ", ".join(sorted(modules))
        )
    decisions = tuple(decision for _, decision in matches)
    if len(set(decisions)) != len(decisions):
        raise ValueError("Spec-Decision lines must not repeat a decision.")
    return matches[0][0], decisions


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--module",
        choices=sorted(path.name for path in MODULES_DIR.iterdir() if path.is_dir()),
        help="Target module slug",
    )
    parser.add_argument(
        "--decision",
        action="append",
        help="Decision ID, for example D-01; repeat for a combined PR",
    )
    parser.add_argument(
        "--from-pr-event",
        action="store_true",
        help="Read Spec-Decision metadata from GITHUB_EVENT_PATH",
    )
    parser.add_argument(
        "--base", default="main", help="Git comparison base (default: main)"
    )
    parser.add_argument(
        "--allow-path",
        action="append",
        default=[],
        help="Additional approved path prefix; may be supplied more than once",
    )
    args = parser.parse_args()

    try:
        if args.from_pr_event:
            if args.module or args.decision:
                parser.error("--from-pr-event cannot be combined with --module/--decision")
            event_path_value = os.environ.get("GITHUB_EVENT_PATH")
            if not event_path_value:
                raise ValueError("GITHUB_EVENT_PATH is not set")
            event_path = Path(event_path_value)
            module, decisions = decisions_from_pr_event(event_path)
        else:
            if not args.module or not args.decision:
                parser.error("--module and --decision are required without --from-pr-event")
            module, decisions = args.module, tuple(args.decision)

        if module not in {path.name for path in MODULES_DIR.iterdir() if path.is_dir()}:
            raise ValueError(f"Unknown module: {module}")
        paths = changed_files(args.base)
        errors = list(
            dict.fromkeys(
                error
                for decision in decisions
                for error in validate(module, decision, paths, tuple(args.allow_path))
            )
        )
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"spec_gate: {error}", file=sys.stderr)
        return 2
    except ValueError as error:
        print(f"spec_gate: {error}", file=sys.stderr)
        return 2

    if errors:
        print("Spec gate failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        f"Spec gate passed for {module} {', '.join(decisions)} "
        f"({len(paths)} changed paths)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
