---
name: pre-pr-check
description: Run the repository Definition of Done, scope gate, test evidence checks, and generate PR metadata.
---

# Workflow: Pre-PR Verification & Definition of Done

Use this workflow before committing changes or opening a pull request to ensure all CI gates, tests, lint rules, and spec contracts pass.

## 1. Identify Target Decision

1. Check changed files using `git status`.
2. Identify the single module and decision being implemented (e.g., `auth-rbac:D-01`).
   - Every implementation PR targets one module. It may cover one decision or
     several, with one `Spec-Decision` line each.

## 2. Verify Acceptance Test Evidence

1. Check that an acceptance test file exists matching the active decision and revision:
   ```text
   backend/tests/<module-test-dir>/test_d<XX>_r<Y>*.py
   ```
   *Example: For `auth-rbac:D-01` at active revision `r1`, the file must be `backend/tests/auth_rbac/test_d01_r1*.py`.*
2. Ensure the test file is added to git (untracked or skipped tests do not count as proof).

## 3. Run Pre-Flight Checks

Run each check from the repository root:

### A. Python Linter
```sh
ruff check .
```

### B. Unit & Acceptance Tests
```sh
PYTHONPATH=. pytest
```
*Verify that the specific `test_d<XX>_r<Y>*.py` file passes with zero failures and zero skips.*

### C. Frontend Build & Typecheck (if frontend files were modified)
```sh
npm --prefix frontend run build
```

### D. Spec Scope Gate
```sh
python scripts/spec_gate.py --module <module-slug> --decision <D-ID>
```
*If shared infrastructure files were touched with approval, append `--allow-path <path>`.*

## 4. Generate Pull Request Metadata

Format the PR description according to `.github/pull_request_template.md` (ensure any summary, rationale, or spec revision text is simple and developer friendly):

```markdown
## Spec contract

Spec-Decision: <module-slug>:<D-ID>

## Summary

- <Bulleted summary of changes made>
- <Rationale for contract evolution if revision was incremented>

## Verification

- [x] Decision acceptance tests pass (`backend/tests/<module>/test_d<XX>_r<Y>*.py`).
- [x] Spec gate passes (`python scripts/spec_gate.py --module <module-slug> --decision <D-ID>`).
- [x] Ruff check and pytest pass cleanly.
- [x] Frontend build passes (if applicable).
```

Do not submit or push the PR if any check in Step 3 fails.
