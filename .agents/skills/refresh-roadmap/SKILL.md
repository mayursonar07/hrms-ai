---
name: refresh-roadmap
description: Regenerate the standalone spec roadmap dashboard (specs/dashboard.html) and interpret its readiness and evidence status.
---

# Workflow: Refresh Spec Roadmap Dashboard

Use this workflow after changing any `specs/modules/*/spec.md`, `specs/SPEC.md`, or `specs/OPEN_QUESTIONS.md`, or when asked to refresh, update, or check the roadmap dashboard.

`specs/dashboard.html` is a generated, git-ignored convenience file. It is not the source of truth and is never refreshed automatically on your machine. The `spec-roadmap` GitHub Actions workflow only publishes a fresh copy as a downloadable artifact after changes reach `main`. All dashboard presentation, status indicators, and summary text must remain simple, clear, and developer friendly.

## 1. Regenerate

Always use `./scripts/dev.sh` (never bare `python` or `pytest`).

### Pre-flight (database and sandbox)

Full verification runs acceptance tests on `main`, including PostgreSQL-backed tests (`localhost:55432`). If PostgreSQL is not running or is unreachable, `generate_roadmap.py` marks DB-backed decisions as `tests_failing`, still exits `0`, and overwrites `specs/dashboard.html` with false failures.

1. Ensure the test database is running:
   ```sh
   ./scripts/dev.sh db-up
   ```
2. Run the roadmap generator from the repository root:
   ```sh
   ./scripts/dev.sh roadmap
   ```
3. **Agent / sandbox note:** If `./scripts/dev.sh roadmap` prints `Mainline acceptance tests failed or could not run` with `PermissionError: [Errno 1] Operation not permitted` (loopback port `55432` blocked by the sandbox) or a database connection error, **do not** leave the overwritten `specs/dashboard.html` as the final result—re-run `./scripts/dev.sh roadmap` outside the sandbox (`BypassSandbox: true`, after ensuring `db-up` is running) so DB-backed tests can connect and report real verification status.

Options:
- `--skip-tests` — quick structural refresh that does not run the test suite (use when you only need dependency/spec updates without test evidence).
- `--ref <branch>` — read evidence from another ref. The default is `main`.
- `--output <path>` — write somewhere other than `specs/dashboard.html`.

Never edit `specs/dashboard.html` by hand. Presentation changes belong in `scripts/templates/dashboard.template.html`; parsing changes belong in `scripts/generate_roadmap.py` (both owned by `spec-roadmap`). Any updates to the template or dashboard HTML must maintain simple and developer-friendly language.

## 2. Check the result

Open `specs/dashboard.html` and confirm:
1. The "Generated" timestamp at the bottom is current.
2. Any new or changed module appears in the dependency graph with the correct dependencies.
3. Decisions show the expected readiness: **Ready**, **Waiting on prerequisites**, or **Blocked** by an open question in `specs/OPEN_QUESTIONS.md`, described in clear, developer-friendly terms.

## 3. Interpret evidence honestly

A decision is only **Verified** when its active-revision test file (`backend/tests/<module-test-dir>/test_dXX_rY*.py`) exists and passes on `main` in a clean checkout.

- `missing_tests` — no acceptance test file for the active revision.
- `worktree_dirty` — uncommitted changes; local results are not proof.
- Not on `main` — the branch's results are not reported as merged proof.

Do not report a decision as done unless the dashboard shows it as Verified.

## 4. If generation fails or looks wrong

- A module is missing: check its `spec.md` has `# Module:`, `Depends On`, `Owned Paths` (including a `backend/tests/...` path), and `### D-XX:` headings with an `[Active]` revision.
- Dependencies are missing: they must be written as `` `module-slug` (D-01, D-02) `` in `Depends On`.
- Run the parser tests: `./scripts/dev.sh test backend/tests/spec_roadmap`.
