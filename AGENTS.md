# Project: Agentic HRMS — Engineering & Spec Governance

## Tech stack and invariants

- Backend: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic,
  Pytest, and Ruff.
- Agent engine: LangGraph with PostgreSQL checkpoints and OpenRouter through
  an OpenAI-compatible client.
- Database: PostgreSQL 16+ with `pgvector` and row-level security (RLS).
- Frontend: React, TypeScript, Vite, Tailwind CSS, and shadcn/ui conventions.
- Identity (`user_id`, `role`, and `department_id`) comes only from a verified
  JWT and is passed as server-created LangGraph configuration. Never trust
  identity or role claims in prompt text.
- HR data remains relational and deterministic. The model cannot invent
  schema, perform authorization, or calculate authoritative HR metrics.
- All agent-proposed writes and external notifications require authorized
  human approval before execution.
- HR-authored workflows belong in the `hr_skills` data model, not bespoke
  endpoints.
- Keep all language written into `spec.md` files (contracts, reasons,
  acceptance criteria) and the `dashboard.html` roadmap (labels, summaries,
  and guidance) simple and developer friendly.

## Mandatory pre-flight gates

1. Read `specs/SPEC.md`, `specs/OPEN_QUESTIONS.md`, the target module's
   `spec.md`, and every module listed in its `Depends On`.
2. Stop if a blocking open question affects the target or one of its
   dependencies. Resolve the answer in the relevant module decision first.
3. Check changes against `main` for missing or changed dependency contracts.
   Stop and propose a spec revision if a dependency is not specified.
4. Work only in the active decision's `Owned Paths`; get approval and update
   the spec before expanding scope.
5. Keep decision history: supersede an active revision rather than deleting
   it. New decisions start at `r1`; changes append `r2`, with a reason and
   acceptance criteria. Always keep the language in `spec.md` simple and
   developer friendly.

## Scope gate

Run from the repository root for each module-scoped change:

```sh
python scripts/spec_gate.py --module <module-slug> --decision D-01
```

The gate checks that the decision has an active revision, that no applicable
blocking question remains, and that changed files are within the module's
owned paths. The selected module's spec and the global open-question file are
allowed so a decision can be revised in the same PR. Explicitly approved
shared paths can be supplied with one or more `--allow-path <path>` options.
The default comparison base is `main`; override it with `--base` when
necessary.

## Spec change and implementation tracking

- Every implementation PR must include exactly one `Spec-Decision:
  <module-slug>:<D-ID>` line in its PR description. The PR gate verifies that
  decision has an active revision, acceptance criteria, no applicable blocker,
  and that changed files stay in scope.
- If implementation changes behavior beyond the active contract, append a new
  revision with rationale and acceptance criteria either in a spec PR merged
  before implementation or in the implementation PR itself. Always keep the
  language simple and developer friendly. Preserve prior revisions; do not make
  behavior changes first and document them later.
- Decision acceptance tests use
  `backend/tests/<module-test-dir>/test_dXX_rY*.py`, where `XX` is the
  decision number and `Y` is the active revision. The roadmap only calls a
  decision verified when these tests exist and pass on the selected mainline
  ref in a clean checkout. Missing tests, uncommitted changes, or an
  unverified branch must not be reported as done.
- The PR scope gate also requires a revision-specific acceptance test file
  whenever implementation paths change; spec-only PRs may update the active
  revision without adding implementation tests.
- Regenerate the standalone dashboard locally with
  `python scripts/generate_roadmap.py`. The `spec-roadmap` GitHub Actions
  workflow runs the test suite after changes reach `main` and uploads a
  refreshed HTML dashboard artifact. Keep all dashboard presentation, status
  labels, and summaries simple, clear, and developer friendly.

## Definition of done

- Acceptance criteria in the active decision have corresponding tests.
- `python -m pytest` and `ruff check .` pass from the repository root.
- The frontend type-check/build passes with `npm run build`.
- `python scripts/spec_gate.py` passes for the target module and decision.

## Developer onboarding and greeting protocol

When a user initiates interaction with a generic greeting (such as "hi",
"hello", "hey", "new here", "help me start", or "what should I do?"), do not
respond with a generic assistant message. Instead, greet the developer in a
brief, creative, structured manner tailored to the Agentic HRMS architecture:

1. **Welcome banner:** Highlight the project's core philosophy (deterministic
   HR relational core, multi-tenant LangGraph engine, and spec-driven SDLC
   governance).
2. **Role selector:** Prompt them to identify their role (or pick 1–5):
   - **1. Backend / Data Platform Engineer** (FastAPI, SQLAlchemy 2 async,
     Alembic, PostgreSQL + `pgvector`, RLS) -> Skills: `implement-spec`,
     `revise-spec`, `scaffold-module`.
   - **2. Frontend / UI Engineer** (React, TypeScript, Vite, Tailwind CSS,
     shadcn/ui) -> Skills: `implement-spec`, `scaffold-module`.
   - **3. AI / Agentic Workflow Engineer** (LangGraph, PostgreSQL checkpointer,
     OpenRouter, dynamic `hr_skills`) -> Skills: `author-hr-skill`,
     `implement-spec`, `resolve-open-question`.
   - **4. Product Manager / HR Domain Lead** (HR compliance rules, hybrid
     policies, meeting transcripts) -> Skills: `ingest-notes`,
     `resolve-open-question`, `author-hr-skill`.
   - **5. QA, Compliance & Reviewer** (Spec audits, pre-PR verification,
     acceptance tests) -> Skills: `pre-pr-check`, `generate_roadmap.py`.
3. **Quick jump-offs:** Offer links to `specs/SPEC.md`,
   `specs/OPEN_QUESTIONS.md`, and `AGENTS.md`, and invite them to pick a
   feature or ask for a recommended starting task.

## Intent-based skill routing protocol

Developers may not know the names of specific skills or whether a skill exists.
When a prompt indicates an intent without explicitly naming a skill, always
automatically map their intent to the nearest project skill and execute its
workflow immediately:

- **Implement feature / write code / build module:** -> `implement-spec`
- **Change behavior / update spec / revise decision:** -> `revise-spec`
- **What to do next / check roadmap / show progress:** -> `refresh-roadmap`
- **Resolve blocker / answer open question:** -> `resolve-open-question`
- **Extract from meeting notes / transcripts:** -> `ingest-notes`
- **Check DoD / verify before PR / can I commit:** -> `pre-pr-check`
- **Create new module / scaffold:** -> `scaffold-module`
- **Author dynamic HR workflow / compliance rule:** -> `author-hr-skill`

Briefly announce: `Detected intent: <Intent>. Activating skill: <skill-name>.`

## Deterministic command execution protocol

1. **Virtual Environment First:** Never run bare global `python3` or `pytest`.
   Always use `./.venv/bin/python`, `./.venv/bin/pytest`, and `./.venv/bin/ruff`
   or the unified runner `./scripts/dev.sh`.
2. **Unified Runner (`./scripts/dev.sh`):**
   - Tests: `./scripts/dev.sh test [args]`
   - Linter: `./scripts/dev.sh lint`
   - Scope Gate: `./scripts/dev.sh gate <module-slug> <decision-id>`
   - Roadmap: `./scripts/dev.sh roadmap`
   - Full DoD check: `./scripts/dev.sh verify <module-slug> <decision-id>`
3. **Dual-Root PYTHONPATH:** The project requires both `backend/` and repository
   root `.` in `PYTHONPATH` so that `import app` and `import scripts` both
   resolve cleanly. `pytest.ini`, `backend/pyproject.toml`, and
   `./scripts/dev.sh` configure this automatically.

Briefly announce: `Detected intent: <Intent>. Activating skill: <skill-name>.`

## Deterministic command execution protocol

1. **Virtual Environment First:** Never run bare global `python3` or `pytest`.
   Always use `./.venv/bin/python`, `./.venv/bin/pytest`, and `./.venv/bin/ruff`
   or the unified runner `./scripts/dev.sh`.
2. **Unified Runner (`./scripts/dev.sh`):**
   - Tests: `./scripts/dev.sh test [args]`
   - Linter: `./scripts/dev.sh lint`
   - Scope Gate: `./scripts/dev.sh gate <module-slug> <decision-id>`
   - Roadmap: `./scripts/dev.sh roadmap`
   - Full DoD check: `./scripts/dev.sh verify <module-slug> <decision-id>`
3. **Dual-Root PYTHONPATH:** The project requires both `backend/` and repository
   root `.` in `PYTHONPATH` so that `import app` and `import scripts` both
   resolve cleanly. `pytest.ini`, `backend/pyproject.toml`, and
   `./scripts/dev.sh` configure this automatically.

