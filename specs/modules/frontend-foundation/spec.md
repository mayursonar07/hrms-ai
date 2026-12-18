# Module: frontend-foundation

- **Status:** Active
- **Depends On:** None
- **Owned Paths:** `frontend/package.json`, `frontend/index.html`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/src/App.tsx`, `frontend/src/main.tsx`, `frontend/src/style.css`, `frontend/src/components/`, `frontend/src/lib/`, `frontend/src/__tests__/`, `backend/tests/frontend_foundation/`

## Decisions & Revisions

### D-01: Portal Shell, Routing, and Shared UI Primitives

- **r1 (2026-12-18) [Active]:** The React and TypeScript portal provides one shared application shell with client-side routing, a responsive navigation sidebar, shared Tailwind/shadcn UI primitives, and consistent loading, empty, and API error states. Domain features mount as lazy-loaded routes inside `frontend/src/features/<feature>/` and never edit the shared shell to register business logic.
  - **Reason:** Mirrors `platform-foundation` on the frontend so feature teams work in isolated directories without colliding on `App.tsx`, shared components, or build configuration.
  - **Acceptance Criteria:** Tests verify that routes render inside the shared shell layout, unknown routes show a clear fallback view, API errors render user-safe messages without raw stack traces, and `npm run build` (`tsc -b && vite build`) passes cleanly.

### D-02: Capability-Driven Session and Route Guards

- **r1 (2026-12-18) [Active]:** Authenticated user state comes strictly from the verified backend session endpoint (`/auth/me`), which returns the signed-in employee profile, active job roles, and resolved UI capabilities (`area`, `action`, `scope`). Frontend navigation links and action controls check `<RequireCapability>` against those server-computed capabilities and never hardcode job-role names (such as `engineering_head` or `hr_staff`). Backend authorization remains authoritative on every request.
  - **Upstream:** `auth-rbac:D-02@r2`
  - **Reason:** Prevents frontend role drift and eliminates UI rewrites when HR adds new job roles (see OQ-04) or when an employee holds multiple roles.
  - **Acceptance Criteria:** Tests verify that unauthenticated users are redirected to login, navigation items and protected controls hide or disable when capabilities are absent, multi-role capability unions from `/auth/me` are honored without role-name checks in feature components, and unauthorized API responses (`401`/`403`) are handled cleanly.

### D-03: Typed API Contract Sync

- **r1 (2026-12-18) [Active]:** All frontend HTTP calls use a shared typed client (`frontend/src/lib/api/`) backed by TypeScript definitions (`frontend/src/lib/api/schema.d.ts`) generated from FastAPI's OpenAPI schema (`./scripts/dev.sh api-types`). Feature components must consume generated request and response types rather than duplicating manual DTO interfaces.
  - **Upstream:** `platform-foundation:D-01@r1`
  - **Reason:** Turns backend Pydantic or endpoint changes into immediate TypeScript compile errors (`tsc -b`) instead of silent runtime UI bugs or expensive manual regression hunting.
  - **Acceptance Criteria:** Running `./scripts/dev.sh api-types` deterministically produces `frontend/src/lib/api/schema.d.ts`, `tsc -b` fails when a backend schema field used by a component is renamed or removed, and the shared API client attaches auth credentials and normalizes validation errors.

### D-04: Frontend Verification and Acceptance Test Convention

- **r1 (2026-12-18) [Active]:** Every frontend decision has Vitest + React Testing Library acceptance tests named `dXX_rY*.test.tsx` (matching backend's `test_dXX_rY*.py` convention) inside the owning `frontend/src/__tests__/` or `frontend/src/features/<feature>/__tests__/` folder, verified alongside `npm run build`.
  - **Reason:** Ensures UI behavior and capability guards have deterministic, decision-linked regression proof and supports selective test execution during impact analysis.
  - **Acceptance Criteria:** Tests run deterministically without network access using mocked API responses matching `schema.d.ts`, test filenames map 1-to-1 to active decision revisions, and `npm run build` succeeds with zero TypeScript errors.
