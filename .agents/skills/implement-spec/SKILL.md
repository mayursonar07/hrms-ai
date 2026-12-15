---
name: implement-spec
description: Implement an active module decision with open-question, dependency, scope, and test gates.
---

# Workflow: Spec-driven module implementation

When asked to implement a module or decision:

1. Run `./scripts/dev.sh context <module-slug> <D-ID>`. It prints the active
   revision, owned paths, dependency status, the decision text and the
   open questions that apply. Read `specs/SPEC.md` or other files only if
   this output is not enough. If it prints `STOP`, go to step 2.
2. Stop if a blocking open question affects the target module or a dependency.
   Ask for resolution before changing code.
3. Compare required interfaces, database contracts, and shared helpers with
   `main`. If a required contract is missing or outdated, stop and present a
   dependency spec proposal for approval.
4. Map active decision acceptance criteria to changes and tests before coding.
   Preserve superseded revisions and stay within the decision's owned paths.
   Every behavior change must be covered by an active spec revision. If the
   active contract does not cover it, append a revision with rationale and
   acceptance criteria written in simple, developer-friendly language, either
   in a separate spec PR merged first or in this implementation PR before the
   code change. Keep the PR's `Spec-Decision: <module-slug>:<D-ID>` metadata
   accurate.
5. Implement and verify the change. Create missing test directories first.
   Run `./scripts/dev.sh db-up` once if tests need PostgreSQL, then
   `./scripts/dev.sh verify <module> <D-ID>` (lint, tests, scope gate in one
   call). Also run the frontend type-check/build when applicable.
6. Report changed behavior, tests run, and any unresolved limitations.

Decision acceptance tests use
`backend/tests/<module-test-dir>/test_dXX_rY*.py`, matching the decision ID
and active revision. Do not report a decision complete until its evidence
tests pass on `main`.
