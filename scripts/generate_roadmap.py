"""Generate a standalone spec implementation dashboard from repository evidence.

Keep rendered dashboard presentation and underlying spec criteria simple, clear,
and developer friendly.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from scripts.jira_batches import build_batches, load_cache
except ImportError:
    from jira_batches import build_batches, load_cache

ROOT = Path(__file__).resolve().parents[1]
SPECS_DIR = ROOT / "specs" / "modules"
TEMPLATE_PATH = ROOT / "scripts" / "templates" / "dashboard.template.html"
DEFAULT_OUTPUT = ROOT / "specs" / "dashboard.html"
JIRA_CACHE_PATH = ROOT / "specs" / "jira_in_progress.json"

DECISION_RE = re.compile(r"^###\s+(D-\d+):\s*(.+)$", re.MULTILINE)
ACTIVE_REVISION_RE = re.compile(
    r"^- \*\*(r\d+)\s+\(([^)]+)\)\s+\[Active\]:\*\*(.*)$", re.MULTILINE
)
DEPENDENCY_RE = re.compile(
    r"`([a-z0-9-]+)`(?:\s*\(([^)]*)\))?"
)
@dataclass
class Decision:
    id: str
    title: str
    revision: str | None
    revision_date: str | None
    acceptance_criteria: str
    prerequisites: list[str] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    evidence_tests: list[str] = field(default_factory=list)
    evidence_status: str = "not_assessed"
    readiness: str = "waiting"
    evidence_commit: str | None = None
    evidence_date: str | None = None
    evidence_author: str | None = None


@dataclass
class Module:
    slug: str
    title: str
    dependencies: list[str]
    test_directory: str
    decisions: list[Decision]


def git(*args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout.strip()


def extract_field(text: str, field_name: str) -> str:
    match = re.search(
        rf"^- \*\*{re.escape(field_name)}:\*\*(.*)$", text, re.MULTILINE
    )
    return match.group(1).strip() if match else ""


def parse_module(path: Path) -> Module:
    text = path.read_text(encoding="utf-8")
    title_match = re.search(r"^# Module:\s*(.+)$", text, re.MULTILINE)
    title = title_match.group(1).strip() if title_match else path.parent.name
    dependencies: list[str] = []
    for match in DEPENDENCY_RE.finditer(extract_field(text, "Depends On")):
        module_slug = match.group(1)
        if module_slug != "None":
            dependencies.append(module_slug)

    owned_paths = extract_field(text, "Owned Paths")
    test_directory_match = re.search(
        r"`(backend/tests/[^`,]+)`", owned_paths
    )
    test_directory = test_directory_match.group(1) if test_directory_match else ""

    headings = list(DECISION_RE.finditer(text))
    decisions: list[Decision] = []
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        block = text[heading.end():end]
        revisions = list(ACTIVE_REVISION_RE.finditer(block))
        active = revisions[-1] if revisions else None
        acceptance = ""
        revision = active.group(1) if active else None
        revision_date = active.group(2) if active else None
        if active:
            revision_text = block[active.end():]
            next_revision = re.search(r"^- \*\*r\d+", revision_text, re.MULTILINE)
            if next_revision:
                revision_text = revision_text[:next_revision.start()]
            criteria_match = re.search(
                r"^\s*-\s+\*\*Acceptance Criteria:\*\*(.*?)(?=^\s*-\s+\*\*|\Z)",
                revision_text,
                re.MULTILINE | re.DOTALL,
            )
            if criteria_match:
                acceptance = " ".join(criteria_match.group(1).split())

        decisions.append(
            Decision(
                id=heading.group(1),
                title=heading.group(2).strip(),
                revision=revision,
                revision_date=revision_date,
                acceptance_criteria=acceptance,
            )
        )

    for decision in decisions:
        if decision.revision:
            decision.prerequisites = [
                f"{dep.group(1)}:{required_id}"
                for dep in DEPENDENCY_RE.finditer(
                    extract_field(text, "Depends On")
                )
                if dep.group(1) != "None"
                for required_id in re.findall(r"D-\d+", dep.group(2) or "")
            ]

    return Module(
        slug=path.parent.name,
        title=title,
        dependencies=dependencies,
        test_directory=test_directory,
        decisions=decisions,
    )


def parse_blocking_questions(path: Path) -> dict[str, list[str]]:
    text = path.read_text(encoding="utf-8")
    blocking = re.search(
        r"^## Blocking\b(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL
    )
    if not blocking:
        return {}

    results: dict[str, list[str]] = {}
    entries = re.split(r"(?=^- \*\*\[OQ-\d+\])", blocking.group(1), flags=re.MULTILINE)
    for entry in entries:
        question_match = re.search(r"\*\*\[(OQ-\d+)\]", entry)
        if not question_match:
            continue
        question_id = question_match.group(1)
        modules = set(re.findall(r"`([a-z0-9-]+)`", entry))
        for module in modules:
            results.setdefault(module, []).append(question_id)
    return results


def decision_test_files(module: Module, decision: Decision) -> list[Path]:
    if not module.test_directory or not decision.revision:
        return []
    decision_number = decision.id.lower().replace("-", "")
    revision_number = decision.revision.removeprefix("r")
    expected_prefix = f"test_{decision_number}_r{revision_number}"
    directory = ROOT / module.test_directory
    if not directory.is_dir():
        return []
    return sorted(
        path for path in directory.glob(f"{expected_prefix}*.py") if path.is_file()
    )


def latest_evidence_commit(test_files: list[Path], ref: str) -> dict[str, str] | None:
    relative_paths = [path.relative_to(ROOT).as_posix() for path in test_files]
    if not relative_paths:
        return None
    result = subprocess.run(
        [
            "git",
            "log",
            "--first-parent",
            "-1",
            "--format=%H%x1f%cI%x1f%an",
            ref,
            "--",
            *relative_paths,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode or not result.stdout.strip():
        return None
    parts = result.stdout.strip().split("\x1f", 2)
    if len(parts) != 3:
        return None
    return {"sha": parts[0], "date": parts[1], "author": parts[2]}


def tests_tracked_on_ref(test_files: list[Path], ref: str) -> bool:
    relative_paths = [path.relative_to(ROOT).as_posix() for path in test_files]
    if not relative_paths:
        return False
    result = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", ref, "--", *relative_paths],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    tracked = set(result.stdout.splitlines()) if result.returncode == 0 else set()
    return set(relative_paths).issubset(tracked)


def run_evidence_tests(test_files: list[Path]) -> bool:
    with tempfile.TemporaryDirectory(prefix="spec-roadmap-") as directory:
        report_path = Path(directory) / "junit.xml"
        env = os.environ.copy()
        existing = env.get("PYTHONPATH", "")
        backend_path = str(ROOT / "backend")
        root_path = str(ROOT)
        env["PYTHONPATH"] = (
            f"{backend_path}:{root_path}:{existing}".strip(":")
            if existing
            else f"{backend_path}:{root_path}"
        )
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                f"--junitxml={report_path}",
                *(str(path.relative_to(ROOT)) for path in test_files),
            ],
            cwd=ROOT,
            env=env,
            check=False,
        )
        if result.returncode != 0 or not report_path.is_file():
            return False
        try:
            test_cases = ET.parse(report_path).getroot().iter("testcase")
            test_cases = list(test_cases)
        except ET.ParseError:
            return False
        return bool(test_cases) and all(
            case.find("failure") is None
            and case.find("error") is None
            and case.find("skipped") is None
            for case in test_cases
        )


def build_roadmap(
    *,
    ref: str,
    skip_tests: bool = False,
) -> dict[str, Any]:
    modules = [parse_module(path) for path in sorted(SPECS_DIR.glob("*/spec.md"))]
    blocking_questions = parse_blocking_questions(ROOT / "specs" / "OPEN_QUESTIONS.md")
    head = git("rev-parse", "HEAD")
    ref_commit = git("rev-parse", "--verify", ref, check=False)
    on_ref = bool(ref_commit) and head == ref_commit
    worktree_clean = not git("status", "--porcelain", "--untracked-files=normal")
    decisions_by_id = {
        f"{module.slug}:{decision.id}": decision
        for module in modules
        for decision in module.decisions
    }

    for module in modules:
        for decision in module.decisions:
            decision.evidence_tests = [
                path.relative_to(ROOT).as_posix()
                for path in decision_test_files(module, decision)
            ]
            decision.open_questions = sorted(
                {
                    question
                    for affected_module in [module.slug, *module.dependencies]
                    for question in blocking_questions.get(affected_module, [])
                }
            )

            if not decision.revision:
                decision.evidence_status = "no_active_revision"
                continue
            if not on_ref:
                decision.evidence_status = "not_on_ref"
                continue
            if not decision.evidence_tests:
                decision.evidence_status = "missing_tests"
                continue
            if not worktree_clean:
                decision.evidence_status = "worktree_dirty"
                continue
            test_paths = [ROOT / path for path in decision.evidence_tests]
            if not tests_tracked_on_ref(test_paths, ref):
                decision.evidence_status = "tests_not_on_ref"
                continue

            if skip_tests:
                decision.evidence_status = "not_run"
                continue
            else:
                passed = run_evidence_tests(test_paths)

            if passed:
                decision.evidence_status = "verified"
                evidence = latest_evidence_commit(
                    [ROOT / path for path in decision.evidence_tests], ref
                )
                if evidence:
                    decision.evidence_commit = evidence["sha"]
                    decision.evidence_date = evidence["date"]
                    decision.evidence_author = evidence["author"]
            else:
                decision.evidence_status = "tests_failing"

    for module in modules:
        for decision in module.decisions:
            if not decision.revision:
                decision.readiness = "no_active_revision"
            elif decision.evidence_status == "verified":
                decision.readiness = "complete"
            elif decision.open_questions:
                decision.readiness = "blocked"
            elif any(
                decisions_by_id.get(prerequisite) is None
                or decisions_by_id[prerequisite].evidence_status != "verified"
                for prerequisite in decision.prerequisites
            ):
                decision.readiness = "waiting"
            else:
                decision.readiness = "ready"

    total = sum(len(module.decisions) for module in modules)
    verified = sum(
        decision.evidence_status == "verified"
        for module in modules
        for decision in module.decisions
    )
    ready = sum(
        decision.readiness == "ready"
        for module in modules
        for decision in module.decisions
    )
    blocked = sum(
        decision.readiness == "blocked"
        for module in modules
        for decision in module.decisions
    )
    module_dicts = [asdict(module) for module in modules]
    try:
        jira_issues = load_cache(JIRA_CACHE_PATH)
    except (OSError, ValueError):
        jira_issues = []
    return {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "jira": build_batches(jira_issues, module_dicts) if jira_issues else None,
        "ref": ref,
        "onRef": on_ref,
        "worktreeClean": worktree_clean,
        "modules": module_dicts,
        "stats": {
            "total": total,
            "verified": verified,
            "remaining": total - verified,
            "ready": ready,
            "blocked": blocked,
        },
    }


def render_html(data: dict[str, Any], template: str) -> str:
    marker = "__ROADMAP_DATA_JSON__"
    if template.count(marker) != 1:
        raise ValueError(f"Template must contain exactly one {marker} placeholder")
    embedded_json = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c")
    return template.replace(marker, embedded_json)


def build_mainline(ref: str, *, skip_tests: bool = False) -> dict[str, Any]:
    commit = git("rev-parse", "--verify", f"{ref}^{{commit}}", check=False)
    if not commit:
        raise ValueError(f"Cannot resolve evidence ref: {ref}")
    with tempfile.TemporaryDirectory(prefix="spec-roadmap-mainline-") as directory:
        snapshot = Path(directory) / "snapshot"
        output = Path(directory) / "roadmap.html"
        commands = [
            ["git", "clone", "--quiet", "--no-hardlinks", "--no-checkout",
             "--", str(ROOT), str(snapshot)],
            ["git", "-C", str(snapshot), "checkout", "--quiet", "--detach", commit],
            [sys.executable, str(snapshot / "scripts" / "generate_roadmap.py"),
             "--ref", commit, "--output", str(output)],
        ]
        if skip_tests:
            commands[-1].append("--skip-tests")
        for command in commands:
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            if result.returncode:
                details = result.stderr.strip() or result.stdout.strip()
                raise RuntimeError(f"Mainline snapshot failed: {details}")
        html = output.read_text(encoding="utf-8")
        match = re.search(
            r'<script id="roadmap-data" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        if not match:
            raise ValueError("Mainline snapshot did not produce roadmap data")
        baseline = json.loads(match.group(1))
        if not baseline.get("onRef") or not baseline.get("worktreeClean"):
            raise ValueError("Mainline snapshot is not a clean checkout of the ref")
        if any(
            decision["evidence_status"] == "tests_failing"
            for module in baseline.get("modules", [])
            for decision in module["decisions"]
        ):
            print(
                f"Mainline acceptance tests failed or could not run:\n{result.stdout}",
                file=sys.stderr,
            )
        baseline["ref"] = ref
        baseline["commit"] = commit
        baseline["testsSkipped"] = skip_tests
        return baseline


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="main", help="Git ref used as the mainline")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output HTML path (default: specs/dashboard.html)",
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Do not run acceptance tests; evidence remains unverified",
    )
    args = parser.parse_args()

    try:
        data = build_roadmap(
            ref=args.ref,
            skip_tests=args.skip_tests,
        )
        if data["onRef"] and data["worktreeClean"]:
            data["mainline"] = {
                **data,
                "commit": git("rev-parse", "HEAD"),
                "testsSkipped": args.skip_tests,
            }
        else:
            data["mainline"] = build_mainline(args.ref, skip_tests=args.skip_tests)
        template = TEMPLATE_PATH.read_text(encoding="utf-8")
        rendered = render_html(data, template)
        output = args.output if args.output.is_absolute() else ROOT / args.output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
    except (OSError, RuntimeError, ValueError) as error:
        print(f"generate_roadmap: {error}", file=sys.stderr)
        return 2

    print(f"Generated {output.relative_to(ROOT) if output.is_relative_to(ROOT) else output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
