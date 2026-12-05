---
name: scaffold-module
description: Scaffold a new module end-to-end across specs, backend, frontend, and tests while preserving spec governance.
---

# Workflow: Module Scaffolding

Use this workflow to add a new functional module to the Agentic HRMS platform.

## 1. Naming & Path Conventions

- Module slug: kebab-case (e.g., `payroll-compensation`)
- Python package name: snake_case (e.g., `payroll_compensation`)
- Frontend feature directory: kebab-case (e.g., `payroll-compensation`)
- Test directory: snake_case (e.g., `backend/tests/payroll_compensation/`)

## 2. Register Module in Global Spec

1. Open `specs/SPEC.md`.
2. Locate the `## Modules and dependencies` table.
3. Append the new module row:
   ```markdown
   | `<module-slug>` | <One-sentence responsibility description> | `<dependencies>` |
   ```

## 3. Create Module Specification

Create `specs/modules/<module-slug>/spec.md` with standard frontmatter. Always keep the language in `spec.md` simple, clear, and developer friendly:

```markdown
# Module: <module-slug>

- **Status:** Active
- **Depends On:** <Comma-separated list of dependencies, or None>
- **Owned Paths:** `backend/app/modules/<module_name>/`, `backend/tests/<module_name>/`, `frontend/src/features/<module-slug>/`

## Decisions & Revisions

### D-01: <Core Capability Title>

- **r1 (YYYY-MM-DD) [Active]:** <Contract description defining core functionality, schemas, and invariants in simple, developer-friendly language.>
  - **Reason:** Establishes the foundational contract for <module-slug>.
  - **Acceptance Criteria:** <Specific testable criteria verifying the module's core behavior.>
```

## 4. Scaffold Code & Test Directories

Create the skeleton directory structure:
1. Backend module:
   ```sh
   mkdir -p backend/app/modules/<module_name>
   touch backend/app/modules/<module_name>/__init__.py
   ```
2. Backend tests:
   ```sh
   mkdir -p backend/tests/<module_name>
   touch backend/tests/<module_name>/test_d01_r1_scaffold.py
   ```
3. Frontend feature:
   ```sh
   mkdir -p frontend/src/features/<module-slug>
   ```

## 5. Verify Integration

1. Validate the spec scope gate:
   ```sh
   python scripts/spec_gate.py --module <module-slug> --decision D-01
   ```
2. Verify DAG generation:
   ```sh
   python scripts/generate_roadmap.py
   ```
3. Check `specs/dashboard.html` to confirm the new module is rendered in the DAG with simple, developer-friendly titles, dependencies, and status.
