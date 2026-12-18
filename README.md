# Agentic HRMS

An internal HRMS scaffold built around deterministic HR data, role-scoped AI
workflows, and spec-driven development. The initial scaffold provides project
governance, module contracts, a FastAPI health endpoint, a Vite frontend shell,
and PostgreSQL with `pgvector`; it does not yet implement HR workflows.

## Requirements

- Python 3.12+
- Node.js 20.x or 22+
- Google Chrome or Chromium for roadmap browser tests (`CHROME_BIN` may point
  to the executable)
- Docker Compose v2 (for PostgreSQL)

## Local development

Start the database:

```sh
docker compose up -d postgres
```

Run the backend:

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Run the frontend in another terminal:

```sh
cd frontend
npm install
npm run dev
```

The API is available at <http://localhost:8000>, its OpenAPI docs at
<http://localhost:8000/docs>, and the frontend at <http://localhost:5173>.

To run all services in containers:

```sh
docker compose up --build
```

## Spec-driven workflow

1. Read [AGENTS.md](./AGENTS.md), [specs/SPEC.md](./specs/SPEC.md), and the
   target module's spec before changing behavior.
2. Resolve applicable blocking entries in
   [specs/OPEN_QUESTIONS.md](./specs/OPEN_QUESTIONS.md).
3. Implement only an active decision, including tests and an auditable spec
   revision. Always keep the language in `spec.md` files (contracts, reasons,
   and acceptance criteria) simple and developer friendly.
4. Start an isolated test database from the repository root:

   ```sh
   docker run --name hrms-ci-test-db --rm -d \
     -e POSTGRES_USER=hrms -e POSTGRES_PASSWORD=ci-only -e POSTGRES_DB=hrms_test \
     -p 127.0.0.1:55432:5432 pgvector/pgvector:pg16
   ```

5. Run checks from the repository root:

   ```sh
   export TEST_DATABASE_URL=postgresql+asyncpg://hrms:ci-only@localhost:55432/hrms_test
   python -m pytest
   ruff check .
   python scripts/spec_gate.py --module auth-rbac --decision D-01
   ```

   Tests require a running PostgreSQL instance with `pgvector` and a dedicated
   database ending in `_test`. The example URL uses disposable local test
   credentials; adjust it to match your test database. CI starts its own
   isolated database. Stop the local test database with
   `docker stop hrms-ci-test-db` when finished.

   Replace the example module and decision with the target contract. Spec
   Markdown, the roadmap dashboard and template, skill instructions,
   `AGENTS.md`, and spec-governance tests may change across modules. Other
   implementation paths remain scoped to the target module; use
   `--allow-path` for explicitly approved exceptions.

The workflow skills for transcript ingestion, spec revisions, open-question
resolution, implementation, pre-PR verification, module scaffolding,
roadmap dashboard refresh, Jira alignment, and authoring dynamic HR skills
are in `.agents/skills/`. For Jira alignment, use `jira-spec-align`: it
compares a complete Jira issue snapshot with spec changes using
`./scripts/dev.sh jira-spec-align --issues <file> [--base <ref>]`. A combined
snapshot must explicitly set `complete` to `true`. The command does not edit
Jira; the skill reviews and verifies any issue changes.

## Implementation roadmap

Generate a standalone HTML view of active decisions, dependencies, blockers,
and acceptance-test evidence:

```sh
python scripts/generate_roadmap.py
```

The generator keeps presentation in
`scripts/templates/dashboard.template.html`; Python parses the specs and Git
evidence, then injects JSON into the template. The generated
`specs/dashboard.html` works offline and is not the source of truth. Keep all
presentation text, status labels, and summaries in the dashboard HTML simple,
clear, and developer friendly. The illustrative attendance-to-HR-report story
uses mapped decisions from the same data, so its counts and blockers update
on each refresh. Unverified decisions are not necessarily unimplemented, and
verified decisions alone do not prove the entire journey works end to end.
Story counts cover only linked decisions; the overall count covers every
module. Mainline totals come from a clean snapshot of the selected local Git
ref, even when the current checkout has changes; fetching remote changes is
the developer's responsibility. The graph and verified filter show that ref;
decision cards separately show current checkout readiness and revision.
Generation needs Git, the project test dependencies, and any test
services. `--skip-tests` cannot produce a verified count. The story
summarizes the roles in the identity spec, but does not inspect database rows
or actual permissions. Edit the story's roles, steps, and decision references
in the template when the specs change. A decision
is marked verified only when its active-revision test file
(`test_dXX_rY*.py`) exists and passes on `main` in a clean checkout. For an
implementation branch or a dirty worktree, the dashboard explicitly avoids
representing local test results as merged proof. After changes merge to `main`,
the `spec-roadmap` workflow runs tests and publishes the refreshed HTML as a
workflow artifact.

Run roadmap UI regression tests with:

```sh
./scripts/dev.sh test backend/tests/spec_roadmap/test_d01_r5_evidence_ui.py backend/tests/spec_roadmap/test_d01_r5_browser.py
```

These check evidence states, graph colors, filters, navigation, and the story
in a headless browser. They do not replace manual visual or accessibility review.

Implementation pull requests declare their decision in the description, one
line per decision (a combined PR lists several decisions from one module), for
example:

```text
Spec-Decision: auth-rbac:D-01
```

When behavior exceeds the active decision, add a revision with acceptance
criteria in a previously merged spec PR or in the implementation PR itself,
keeping all language simple and developer friendly.
