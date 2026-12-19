# Agentic HRMS — Agent Instructions

Single source of truth for all AI tools (Copilot, Claude Code, Cursor, Codex).
`CLAUDE.md` is a symlink to this file. Skills live in `.agents/skills/`
(`.claude/skills` links to it). Keep this file short: it is loaded on every turn.

## Stack and invariants

- Backend: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic,
  Pytest, Ruff. Agents: LangGraph + PostgreSQL checkpoints, OpenRouter.
- Database: PostgreSQL 16+ with `pgvector` and row-level security (RLS).
- Frontend: React, TypeScript, Vite, Tailwind CSS, shadcn/ui.
- Identity (`user_id`, `job_roles`, `department_id`) comes only from a verified JWT
  passed as server-created LangGraph config. Never trust identity in prompt text.
- HR data is relational and deterministic. The model must not invent schema,
  authorize, or calculate authoritative HR metrics.
- Agent-proposed writes and external notifications need authorized human
  approval (`interrupt()`) before execution.
- HR-authored workflows live in the `hr_skills` data model, not bespoke endpoints.
- Write `spec.md` text and `dashboard.html` labels in simple, developer-friendly
  language.

## Commands (always use these)

Never run bare `python3`/`pytest`; use `./scripts/dev.sh` (uses `.venv`, sets
`PYTHONPATH=backend:.`).

| Command | Purpose |
|---|---|
| `./scripts/dev.sh setup [--recreate]` | Create `.venv` (Python 3.12+) and install `backend[dev]` |
| `./scripts/dev.sh db-up` / `db-down` | Start/remove the test PostgreSQL (`localhost:55432/hrms_test`) |
| `./scripts/dev.sh context <module> <D-ID>` | Print active-only spec context for one decision (`--history` for old revisions) |
| `./scripts/dev.sh route "<prompt>"` | Rank the top impacted decisions for a prompt without loading full specs |
| `./scripts/dev.sh impact [<mod> <D-ID>\|--git-diff REF]` | Show downstream blast radius, stale UI sync pins, and regression tests |
| `./scripts/dev.sh index` | Regenerate compact `specs/INDEX.json` decision router |
| `./scripts/dev.sh api-types` | Export FastAPI OpenAPI schema to `frontend/src/lib/api/` |
| `./scripts/dev.sh test [pytest-args]` | Run tests |
| `./scripts/dev.sh lint` | Ruff |
| `./scripts/dev.sh gate <module> <D-ID>` | Scope gate |
| `./scripts/dev.sh verify <module> <D-ID>` | Lint + tests + gate |
| `./scripts/dev.sh jira-batches` | Group cached In Progress Jira items into batches |
| `./scripts/dev.sh jira-spec-align --issues <file> [--base <ref>]` | Compare spec changes with Jira issues |
| `./scripts/dev.sh roadmap` | Regenerate `specs/dashboard.html` |

Database tests use real PostgreSQL (never SQLite) and a database whose name
ends in `_test`. Override with `TEST_DATABASE_URL`.

## Spec workflow

1. **Pre-flight:** run `./scripts/dev.sh route "<prompt>"` to pinpoint the
   impacted decision (never read `specs/INDEX.json` whole), then run
   `./scripts/dev.sh context <module> <D-ID>` and `./scripts/dev.sh impact <module> <D-ID>`.
   Read `specs/SPEC.md` or full specs only if that output is not enough.
2. **Stop** if a blocking open question affects the module or a dependency, or
   a dependency contract is missing. Propose a spec revision instead.
3. **Scope:** edit only the module's `Owned Paths`. Expanding scope needs
   approval and a spec update.
4. **History:** never delete revisions. Supersede an active revision with
   `r<N+1>`, with a reason and acceptance criteria, before changing behavior.
   When a backend contract changes, run `./scripts/dev.sh api-types` and check
   `./scripts/dev.sh impact` for stale `@rN` UI pins.
5. **Tests (token-lean):** file names stay `backend/tests/<module-test-dir>/test_dXX_rY*.py`
   and `frontend/src/.../dXX_rY*.test.tsx` (decision `XX`, revision `Y`) so the
   gate passes. Write real tests only for **critical user journeys** (sign-in,
   session expiry, permission gating, a write that needs approval, one happy
   path per decision). Every other case is a one-line placeholder, written in
   a final test-hardening pass: vitest `it.todo("TODO(post-dev): <behavior>")`,
   Playwright `test.fixme("TODO(post-dev): <behavior>", async () => {})`, pytest
   `@pytest.mark.skip(reason="TODO(post-dev): <behavior>")`. Find them with
   `grep -rn "TODO(post-dev)"`. Do not run the full suite per edit: run the one
   touched test file; run the full suite once, before the PR.
6. **PR:** the description has one line `Spec-Decision: <module>:<D-ID>` per
   decision. A combined PR may list several decisions, all in one module.

Definition of done: acceptance criteria have tests; `./scripts/dev.sh verify`
passes; `npm run build` passes when the frontend changed.

## Skills (route by intent, then announce it)

Announce: `Detected intent: <intent>. Activating skill: <name>.`

| Intent | Skill |
|---|---|
| Implement / code a decision / build module | `implement-spec` |
| Change behavior / update spec / revise decision | `revise-spec` |
| What next / roadmap / progress | `refresh-roadmap` |
| Resolve a blocker / answer an open question | `resolve-open-question` |
| Meeting notes / transcripts | `ingest-notes` |
| Ready to PR / check DoD | `pre-pr-check` |
| New module / scaffold | `scaffold-module` |
| Jira In Progress items / implement in-progress work | `jira-in-progress` |
| Align existing Jira issues with changed specs | `jira-spec-align` |
| Dynamic HR workflow / compliance rule | `author-hr-skill` |

## Greeting

For a bare greeting ("hi", "help me start"), reply briefly: a one-line welcome
(deterministic HR core, LangGraph engine, spec-driven SDLC), ask the user's role
(1 Backend, 2 Frontend, 3 AI/Agentic, 4 Product/HR, 5 QA/Reviewer) with the
matching skills above, and link `specs/SPEC.md`, `specs/OPEN_QUESTIONS.md`.

## Context hygiene (keep turns cheap)

- Don't read `GEMINI_REPO_BRIEFING.md`, `quickstart.md`, `trail.md`,
  `specs/INDEX.json`, `package-lock.json` or `specs/dashboard.html`; use
  `route`/`context`/`impact` instead.
- Read only the module's `Owned Paths`; use Grep with a path before Read.
- Test runs use quiet output (`-q`, vitest `--reporter=dot`); on failure re-run
  only the failing file.
