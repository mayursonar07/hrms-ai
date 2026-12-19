# Module: frontend-foundation

- **Status:** Active
- **Depends On:** None
- **Owned Paths:** `frontend/package.json`, `frontend/package-lock.json`, `frontend/components.json`, `frontend/index.html`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/src/App.tsx`, `frontend/src/main.tsx`, `frontend/src/style.css`, `frontend/src/components/`, `frontend/src/lib/`, `frontend/src/__tests__/`, `frontend/e2e/`, `frontend/playwright.config.ts`, `backend/tests/frontend_foundation/`

## Decisions & Revisions

### D-01: Portal Shell, Routing, and Shared UI Primitives

- **r1 (2026-12-18) [Superseded]:** The React and TypeScript portal provides one shared application shell with client-side routing, a responsive navigation sidebar, shared Tailwind/shadcn UI primitives, and consistent loading, empty, and API error states. Domain features mount as lazy-loaded routes inside `frontend/src/features/<feature>/` and never edit the shared shell to register business logic.
  - **Reason:** Mirrors `platform-foundation` on the frontend so feature teams work in isolated directories without colliding on `App.tsx`, shared components, or build configuration.
  - **Acceptance Criteria:** Tests verify that routes render inside the shared shell layout, unknown routes show a clear fallback view, API errors render user-safe messages without raw stack traces, and `npm run build` (`tsc -b && vite build`) passes cleanly.

- **r2 (2026-12-19) [Active]:** Keep the r1 routing, feature boundaries, shared primitives, responsive behavior, and loading, empty, and error states. The shell has a top bar, a capability-filtered navigation sidebar, and a main workspace. It also provides an on-demand right drawer for contextual content; the workspace remains usable when the drawer is closed. Feature content in the drawer follows its owning module's contract.
  - **Reason:** Gives users a consistent place for navigation, work, and contextual assistance without moving domain rules into the shell.
  - **Acceptance Criteria:** Tests verify the top bar, sidebar, and routed workspace render together; the drawer opens and closes on demand; the shell remains usable at narrow viewport sizes; unknown routes show a fallback; API errors do not expose stack traces; and `npm run build` passes.

### D-02: Capability-Driven Session and Route Guards

- **r1 (2026-12-18) [Superseded]:** Authenticated user state comes strictly from the verified backend session endpoint (`/auth/me`), which returns the signed-in employee profile, active job roles, and resolved UI capabilities (`area`, `action`, `scope`). Frontend navigation links and action controls check `<RequireCapability>` against those server-computed capabilities and never hardcode job-role names (such as `engineering_head` or `hr_staff`). Backend authorization remains authoritative on every request.
  - **Upstream:** `auth-rbac:D-02@r2`
  - **Reason:** Prevents frontend role drift and eliminates UI rewrites when HR adds new job roles (see OQ-04) or when an employee holds multiple roles.
  - **Acceptance Criteria:** Tests verify that unauthenticated users are redirected to login, navigation items and protected controls hide or disable when capabilities are absent, multi-role capability unions from `/auth/me` are honored without role-name checks in feature components, and unauthorized API responses (`401`/`403`) are handled cleanly.

- **r2 (2026-12-19) [Active]:** Keep the r1 session, capability checks, and server-side authorization rules. Where a feature displays access context, show the relevant scope returned by the server; do not infer a data boundary from a persona or prompt. Employee, manager, HR, and system-administration labels describe example journeys, not new authorization roles. Every person is an employee and may hold multiple job roles. Personas do not grant capabilities.
  - **Upstream:** `auth-rbac:D-02@r2`
  - **Reason:** Makes access boundaries visible while keeping the directory and server-computed permissions authoritative.
  - **Acceptance Criteria:** Tests verify login redirect and `401`/`403` handling; navigation and controls use server-returned capabilities, including multi-role unions; the displayed scope matches the relevant server response and is not invented when unavailable; and changing a persona label or prompt does not grant access.

### D-03: Typed API Contract Sync

- **r1 (2026-12-18) [Active]:** All frontend HTTP calls use a shared typed client (`frontend/src/lib/api/`) backed by TypeScript definitions (`frontend/src/lib/api/schema.d.ts`) generated from FastAPI's OpenAPI schema (`./scripts/dev.sh api-types`). Feature components must consume generated request and response types rather than duplicating manual DTO interfaces.
  - **Upstream:** `platform-foundation:D-01@r1`
  - **Reason:** Turns backend Pydantic or endpoint changes into immediate TypeScript compile errors (`tsc -b`) instead of silent runtime UI bugs or expensive manual regression hunting.
  - **Acceptance Criteria:** Running `./scripts/dev.sh api-types` deterministically produces `frontend/src/lib/api/schema.d.ts`, `tsc -b` fails when a backend schema field used by a component is renamed or removed, and the shared API client attaches auth credentials and normalizes validation errors.

### D-04: Frontend Verification and Acceptance Test Convention

- **r1 (2026-12-18) [Superseded]:** Every frontend decision has Vitest + React Testing Library acceptance tests named `dXX_rY*.test.tsx` (matching backend's `test_dXX_rY*.py` convention) inside the owning `frontend/src/__tests__/` or `frontend/src/features/<feature>/__tests__/` folder, verified alongside `npm run build`.
  - **Reason:** Ensures UI behavior and capability guards have deterministic, decision-linked regression proof and supports selective test execution during impact analysis.
  - **Acceptance Criteria:** Tests run deterministically without network access using mocked API responses matching `schema.d.ts`, test filenames map 1-to-1 to active decision revisions, and `npm run build` succeeds with zero TypeScript errors.

- **r2 (2026-12-19) [Active]:** Keep the r1 Vitest + React Testing Library convention. Also add a few browser tests with Playwright for journeys jsdom cannot prove (narrow screens, keyboard shortcuts, redirects). Playwright specs are named `dXX_rY*.spec.ts` and live in `frontend/e2e/`. They run against the Vite dev server with every API call mocked, so they need no backend or network.
  - **Reason:** Component tests cannot prove real browser behavior such as viewport changes and keyboard shortcuts, and a small browser suite catches these cheaply.
  - **Acceptance Criteria:** One command runs the Playwright specs headless with no backend; spec filenames map 1-to-1 to active decision revisions; all API calls are mocked with data matching `schema.d.ts`; Vitest tests still run without network; and `npm run build` succeeds with zero TypeScript errors.

### D-05: Shared Context and Review Primitives

- **r1 (2026-12-19) [Active]:** Provide reusable presentation primitives for server-returned scope, source citations, action review, and contextual skill entry points. Feature modules own their data, behavior, and authorization. A review presentation must clearly distinguish a proposed action from one that has completed; it must not execute a write by rendering. Show citations or audit references only when supplied by the owning service. Offer a keyboard entry point for supported assistance; navigation commands are out of scope until OQ-07 is resolved.
  - **Upstream:** `frontend-foundation:D-01@r2`, `frontend-foundation:D-02@r2`
  - **Reason:** Gives features consistent building blocks without making shared components an authority on HR access or agent actions.
  - **Acceptance Criteria:** Tests verify supplied scope and citation details render accurately, missing details are not invented, proposed and completed states are distinct, rendering a review does not invoke a mutation, and the keyboard entry point opens only supported assistance. Module-specific approval and authorization tests remain with their owning decisions.
