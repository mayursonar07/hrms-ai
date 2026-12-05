# Module: spec-roadmap

- **Status:** Active
- **Depends On:** None
- **Owned Paths:** `scripts/generate_roadmap.py`, `scripts/templates/`, `scripts/spec_gate.py`, `backend/tests/spec_roadmap/`, `backend/tests/test_spec_gate.py`, `.github/workflows/`, `.github/pull_request_template.md`, `AGENTS.md`, `.agents/skills/`, `README.md`, `specs/SPEC.md`, `.gitignore`

## Decisions & Revisions

### D-01: Spec Implementation Roadmap and Evidence

- **r1 (2026-12-04) [Active]:** Generate a standalone HTML roadmap from the
  module specs, dependencies, and blocking open questions. Keep HTML structure
  and presentation in a separately editable template; the generator injects
  serialized data only. Keep all language written into `spec.md` files and the
  dashboard HTML simple, clear, and developer friendly. A decision is complete
  only when its active-revision acceptance tests exist and pass on the selected
  mainline ref. PRs identify one active module decision, and the scope gate
  permits a relevant spec revision in the same PR or an already-merged active
  revision.
  - **Reason:** Make parallel work and verified completion visible while
    keeping product decisions and their history authoritative in versioned
    specs.
  - **Acceptance Criteria:** The generated HTML works without a server or
    network access and has a clickable dependency graph; readiness reflects
    declared dependencies and blocking questions; dashboard presentation and
    spec criteria use simple, developer-friendly language; a decision is not
    marked complete without passing tests named `test_dXX_rY*.py` on the
    selected mainline in a clean checkout; the PR gate requires exactly one
    `Spec-Decision` and validates its active revision, acceptance criteria,
    blockers, changed-path scope, and a decision/revision-specific test file
    for implementation changes; tests cover parsing, evidence selection, and
    safe JSON embedding.
