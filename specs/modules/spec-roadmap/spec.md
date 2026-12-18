# Module: spec-roadmap

- **Status:** Active
- **Depends On:** None
- **Owned Paths:** `scripts/generate_roadmap.py`, `scripts/templates/`, `scripts/spec_gate.py`, `scripts/spec_context.py`, `scripts/spec_intel.py`, `scripts/dev.sh`, `specs/INDEX.json`, `backend/tests/spec_roadmap/`, `backend/tests/test_spec_gate.py`, `.github/workflows/`, `.github/pull_request_template.md`, `.github/copilot-instructions.md`, `.claude/skills`, `AGENTS.md`, `.agents/skills/`, `README.md`, `specs/SPEC.md`, `.gitignore`

## Decisions & Revisions

### D-01: Spec Implementation Roadmap and Evidence

- **r1 (2026-12-04) [Superseded]:** Generate a standalone HTML roadmap from the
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
- **r2 (2026-12-16) [Superseded]:** Keep the r1 roadmap, evidence, and scope gate
  behavior. Add an illustrative HR workflow story to the dashboard. Map its
  steps to the active decisions they need and refresh their status from the
  same evidence and blockers used by the roadmap.
  - **Reason:** Help readers understand an end-to-end product journey and
    identify the work that still needs verified evidence.
  - **Acceptance Criteria:** The offline dashboard describes the journey in
    order and links each step to its decisions. It shows verified and remaining
    decision counts, each step's evidence and blockers, and missing decision
    references. Only verified evidence counts as complete; unverified does
    not mean unimplemented, and decision counts do not claim end-to-end
    verification. The existing roadmap and r1 acceptance criteria still apply.
    Tests cover changes in evidence, blockers, and missing references.
- **r3 (2026-12-16) [Superseded]:** Keep r2 behavior. Explain that overall and
  story counts cover different decisions, and why an unclean checkout cannot
  report verification. Show the roles specified for the story, their permitted
  scope, and the fact that the offline dashboard cannot check database roles.
  - **Reason:** Make progress and responsibility clear without claiming that
    unverified work is absent or that roles are already stored in the database.
  - **Acceptance Criteria:** The dashboard distinguishes overall counts from
    story counts and explains the effect of uncommitted changes. It names
    `employee`, `manager`, and `hr_admin`, describes their story tasks and
    scope, and identifies the approver as an authorized person rather than a
    separate role. It shows the identity decision's current evidence and says
    database role rows and permissions are not checked. Tests cover these
    explanations and the r2 evidence cases.
- **r4 (2026-12-16) [Superseded]:** Keep the story and role explanations. Report
  mainline progress from an isolated clean checkout of the selected ref, even
  when the current checkout is dirty or on another branch. Keep current
  checkout decisions and readiness separate from mainline evidence.
  - **Reason:** Local work must not hide verified progress already on main.
  - **Acceptance Criteria:** Overall counts use passing active-revision tests
    on the selected ref, independently of local changes. Each local decision
    shows its mainline revision and evidence separately when available.
    Local revisions are not marked verified by a different mainline revision.
    A missing ref or failed snapshot is reported as an error; skipped tests
    are not shown as a verified count. Tests cover dirty checkouts, different
    revisions, unavailable refs, and skipped evidence.
- **r5 (2026-12-16) [Superseded]:** Keep r4 behavior. Use the same selected-ref
  evidence for the summary, dependency graph, verified filter, and mainline
  status badges. Keep local readiness and local revisions clearly separate.
  - **Reason:** Verified decisions must look verified throughout the dashboard
    without implying that different local revisions have passed.
  - **Acceptance Criteria:** The graph shows all decisions on the selected
    ref, with verified decisions in green and their verified revision named.
    Mainline badges, story links, the verified filter, and ready list agree
    with the selected-ref evidence. Decisions missing locally remain visible;
    new local decisions are not called verified. Missing, failing, and skipped
    evidence is never marked verified. Different local revisions and blockers
    remain visible and clearly labeled. Tests cover these cases and the
    selected ref need not be named `main`.
- **r6 (2026-12-16) [Superseded]:** Keep r5 behavior. Allow cross-module changes
  to spec Markdown, the generated roadmap and its template, agent skill
  instructions, `AGENTS.md`, and spec-governance tests. Other implementation
  files remain limited to the selected module's owned or approved paths. The
  dashboard story and role explanations use the job roles from `auth-rbac`
  D-01 r2 instead of `employee`, `manager`, and `hr_admin`. It explains that
  everyone is an employee who can hold several job roles, names the roles and
  their scope (including that `ceo`, `hr_head`, and `engineering_head` have a
  single holder, only the `ceo` assigns roles, and `hr_staff` reads only
  attendance and leave), and still says database roles and permissions are
  not checked.
  - **Reason:** Allow related specification and governance updates without
    changing another module's implementation, and keep the dashboard aligned
    with the approved access model.
  - **Acceptance Criteria:** The scope gate accepts shared spec and governance
    files for any module. It still rejects out-of-scope application code,
    general tests, and executable governance scripts unless explicitly
    approved. Decision validation, blocker checks, and acceptance-test
    requirements remain in effect. The dashboard names the new job roles,
    their story tasks and scope, and no longer names `manager` or `hr_admin` as
    roles. It shows the identity decision's current evidence. Tests cover
    allowed files, rejected implementation paths, role explanations, and the
    r5 evidence cases.
- **r7 (2026-12-16) [Active]:** Keep r6 behavior. A pull request may declare
  one decision or several. Add one `Spec-Decision: <module>:<D-ID>` line per
  decision. All lines must name the same module, and a decision may not
  repeat. The gate checks every declared decision.
  - **Reason:** Closely related decisions, such as one module's identity,
    access, and audit work, are often built and reviewed together.
  - **Acceptance Criteria:** The gate accepts one or more `Spec-Decision`
    lines in one module. It rejects a PR with none, lines from different
    modules, or a repeated decision. Each declared decision is checked for an
    active revision, acceptance criteria, blockers, changed-path scope, and its
    own `test_dXX_rY*.py` file when implementation changes. Tests cover single
    and combined declarations and each rejection.

### D-02: Developer Spec Context and Commands

- **r1 (2026-12-14) [Active]:** Provide a development command that shows a
  decision, its active revision, owned paths, dependencies, and relevant open
  questions. It reports blockers but does not replace the spec scope gate.
  The shared development runner also offers setup and local test database
  commands.
  - **Reason:** Make the information and commands needed for spec-driven work
    easier to find and use.
  - **Acceptance Criteria:** The context command reports the requested active
    decision and dependency information, returns a nonzero status for a
    relevant blocker or an unknown module or decision, and ignores unrelated
    blockers. The development runner exposes this command.

### D-03: Jira In Progress Batching

- **r1 (2026-12-16) [Active]:** Read In Progress Jira items from a local
  cache file (`specs/jira_in_progress.json`, git-ignored) and group items that
  map to decisions in the same module into one implementation batch. Items map
  to a decision through a `<module-slug>:<D-ID>` reference in labels, summary,
  or text. The dashboard shows the batches in a small section and hides it when
  the cache is missing.
  - **Reason:** Implementing related items in one session loads spec context
    once and saves tokens.
  - **Acceptance Criteria:** Items for the same module form one batch; items
    for different modules form separate batches; items without a known
    decision are listed as unmapped; a missing cache gives no batches; the
    generated dashboard embeds the batches when the cache exists.

### D-04: Jira Spec Alignment

- **r1 (2026-12-16) [Active]:** Provide a skill and a local comparison command
  for aligning existing Jira work items with changed specs. Compare the current
  checkout, including uncommitted changes, with a chosen Git ref. Identify
  changed decisions and potentially affected downstream decisions, then match
  Jira items by their explicit module and decision references. Report missing,
  removed, duplicate, and ambiguous mappings instead of guessing. The command
  reads a supplied Jira snapshot and never writes to Jira.
  - **Reason:** Reduce repeated investigation and token use while keeping
    Jira descriptions faithful to the current spec.
  - **Acceptance Criteria:** Tests cover changed active revisions, unchanged
    decisions, downstream impacts, shared spec changes, missing or removed
    decisions, ambiguous and duplicate mappings, and invalid input. The skill
    requires semantic review before editing existing issues, preserves
    unrelated Jira content and workflow fields, verifies saved edits, and
    separates local branch revisions from verified mainline evidence. It does
    not create, transition, or delete issues without a separate user request.

### D-05: Token-Efficient Context Routing and Impact Analysis

- **r1 (2026-12-18) [Active]:** Generate a compact decision index (`specs/INDEX.json`) from all module specs and expose `./scripts/dev.sh route "<prompt>"` and `./scripts/dev.sh impact [<module> <D-ID> | --git-diff <ref>]`. `spec_context.py` omits `[Superseded]` revisions by default (available with `--history`) and prints downstream impacts. Downstream UI or dependent decisions may pin upstream contracts with `Upstream: <module>:<D-ID>@rN`; when an upstream active revision moves ahead, `impact` flags the stale pin as needing UI/upstream sync and lists only the affected regression test patterns (`backend/tests/.../test_dXX_rY*.py` and `frontend/.../dXX_rY*.test.tsx`).
  - **Reason:** Keeps agent context loading minimal as specs grow, prevents backend-to-frontend drift, and focuses regression testing on the exact impacted slice.
  - **Acceptance Criteria:** Tests verify compact `INDEX.json` generation, prompt intent routing to impacted decisions, active-only pruning in `spec_context.py` (with `--history` opt-in), downstream blast-radius walking, `@rN` stale-pin detection, selective backend and frontend regression patterns, and `spec_gate.py` support for `specs/INDEX.json` and frontend decision tests.
