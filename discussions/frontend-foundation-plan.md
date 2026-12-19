# Plan: frontend-foundation D-01..D-05 (+ Playwright)

Status: draft for approval. No code written yet.
PR lines: `Spec-Decision: frontend-foundation:D-01` … `:D-05` (one combined PR, one module).

## 0. Minimalism rules (apply to every step)

Goal: smallest code that meets the acceptance criteria, so future work stays cheap to read and edit.

1. Build only what an acceptance criterion needs. No speculative props, variants, themes, or "future" components.
2. One small file per primitive, no barrel/index re-exports, no wrapper components that only forward props.
3. Plain Tailwind utility classes. Do not install shadcn/ui wholesale; add a shadcn primitive only when a decision needs it (expected: none beyond `Button`, and only if plain `<button>` is not enough).
4. Delete the scaffold: current `App.tsx` welcome page, module-card grid, footer, and most of `style.css` (149 lines) go away. `style.css` keeps only `@import "tailwindcss"` plus anything Tailwind cannot express.
5. No state library, no form library, no UI icon pack, no i18n. React state + context + `react-router-dom` only.
6. Hand-written `fetch` client (~40 lines). No axios/react-query.
7. Types come from generated `schema.d.ts`; never hand-write DTOs.
8. Tests: one test file per decision revision, only the acceptance criteria. No snapshot tests, no tests of Tailwind classes.
9. No comments that restate code; no docs files; no storybook.
10. New dependency needs a one-line justification in the PR.

## 1. Current state (verified)

- `frontend/`: React 18, Vite 6, Tailwind 4, TS 5.7. `npm run build` = `tsc -b && vite build`.
- Missing: router, Vitest, React Testing Library, jsdom, `openapi-typescript`, Playwright. No `src/lib/`, no `src/__tests__/`, no `backend/tests/frontend_foundation/`.
- `src/features/{auth,chat,compliance-reports,hr-skills,kras,time-logs}/` hold only `.gitkeep`.
- Backend: `app/modules/auth_rbac` has no `/auth/me` route yet; `./scripts/dev.sh api-types` exists and writes `openapi.json`, and emits `schema.d.ts` only if `openapi-typescript` is installed in `frontend/`.
- No blocking open questions. OQ-07 non-blocking (default: keyboard entry opens assistance only).

## 2. Spec change needed first (Playwright)

Playwright is not covered by any active revision. D-04 r1 only names Vitest + RTL, and Playwright files live outside Owned Paths. Per CLAUDE.md step 4 this needs a revision before code:

- Append **D-04 r2** (supersede r1, keep history): "Add browser acceptance tests with Playwright for critical journeys, named `dXX_rY*.spec.ts` under `frontend/e2e/`. They run against the Vite dev server with all API calls mocked via `page.route`, so they need no backend or network."
  - Acceptance: Playwright specs run headless with one command, need no backend, map 1-to-1 to decision revisions, and fail the gate if they fail.
- Add to module Owned Paths: `frontend/playwright.config.ts`, `frontend/e2e/`, `frontend/vitest.config.ts` (only if not folded into `vite.config.ts`).
- D-04 r2 renames the active test file to `d04_r2*`. Update `./scripts/dev.sh index` and check `./scripts/dev.sh impact frontend-foundation D-04` for stale pins.

Needs your approval (scope expansion).

## 3. Test strategy

| Layer | Tool | Location | Purpose |
|---|---|---|---|
| Component/unit | Vitest + RTL + jsdom | `frontend/src/__tests__/dXX_rY*.test.tsx` | Every acceptance criterion. Fast, no network. |
| Browser journey | Playwright (chromium only) | `frontend/e2e/dXX_rY*.spec.ts` | Few real-browser checks that jsdom cannot prove: narrow viewport, drawer, keyboard shortcut, redirect on 401. |
| Type contract | `tsc -b` | `npm run build` | Schema drift (D-03). |

Rules:
- Order per decision: write the tests from the acceptance criteria, see them fail, implement, see them pass (TDD).
- API is always mocked from `schema.d.ts`-typed fixtures. Vitest uses a `fetch` stub. Playwright uses `page.route`.
- Playwright covers only 4 journeys (below). Everything else stays in Vitest. Chromium only, one worker in CI, no visual/screenshot assertions.
- Shared test helper: a single `frontend/src/__tests__/helpers.tsx` (render with router + session provider, fixture builders). Nothing else.

## 4. Implementation order and per-decision plan

Order: D-04 → D-03 → D-01 → D-02 → D-05. Run `./scripts/dev.sh verify frontend-foundation <D-ID>` and `npm run build` after each.

### D-04 — test convention (r2 if approved)
Files: `package.json`, `vite.config.ts` (add `test` block), `playwright.config.ts`, `src/__tests__/helpers.tsx`, `src/__tests__/d04_r2_convention.test.tsx`.
- Add devDeps: `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`, `@playwright/test`.
- Scripts: `test` (`vitest run`), `test:e2e` (`playwright test`).
- Playwright `webServer` starts `vite`; install chromium only (`npx playwright install chromium`).
- Tests: a filename-convention check (every `d*_r*` file matches an active revision in `specs/INDEX.json`), no-network guard (fetch stub throws on unmocked URL), `tsc -b` clean via build.

### D-03 — typed API client
Files: `src/lib/api/client.ts`, `src/lib/api/schema.d.ts` (generated), `src/__tests__/d03_r1_api_client.test.tsx`.
- Add devDep `openapi-typescript`; run `./scripts/dev.sh api-types`; commit generated `schema.d.ts`.
- `client.ts` (~40 lines): `api<P extends keyof paths>(path, init)` using `schema.d.ts` types; attaches `Authorization: Bearer <token>`; throws one `ApiError {status, message, fieldErrors?}`; normalizes FastAPI 422 `detail[]` into `fieldErrors`; never exposes stack/raw body.
- Tests: auth header attached; 422 normalized; 401/403/500 become `ApiError` with safe message; determinism check that re-running `api-types` yields no diff.
- Risk: the backend has no `/auth/me` yet, so the generated schema will not contain it. See "Open risks".

### D-01 — shell, routing, primitives (r2)
Files: `src/main.tsx`, `src/App.tsx`, `src/components/{Shell,TopBar,Sidebar,Drawer,State}.tsx`, `src/__tests__/d01_r2_shell.test.tsx`, `e2e/d01_r2_shell.spec.ts`.
- Add dep `react-router-dom`.
- `Shell`: top bar + sidebar + `<Outlet/>` workspace + on-demand right `Drawer` (open/close state in Shell; content passed by feature via a small context hook `useDrawer()`).
- Routes: lazy `features/<feature>/routes.tsx` (React.lazy). Shell never imports feature logic. `*` → `NotFound`.
- `State.tsx`: one file exporting `Loading`, `Empty`, `ErrorState` (3 tiny components). `ErrorState` shows only a safe message.
- Responsive: sidebar collapses under `md` (Tailwind classes only, no JS media queries).
- Vitest: top bar + sidebar + workspace render together; drawer toggles; unknown route fallback; error state shows no stack.
- Playwright journey 1: at 375px width the shell is usable and the drawer opens/closes.

### D-02 — session and guards (r2)
Files: `src/lib/session.tsx`, `src/components/{RequireAuth,RequireCapability}.tsx`, `src/features/auth/Login.tsx`, `src/__tests__/d02_r2_session.test.tsx`, `e2e/d02_r2_session.spec.ts`.
- `SessionProvider` fetches `/auth/me` through the D-03 client → `{employee, job_roles, capabilities[{area,action,scope}]}`. Token held in memory + `sessionStorage` (no cookies/localStorage).
- `useCan(area, action)` returns the server-supplied capability (and scope) or `undefined`. No role-name checks anywhere. Multi-role union is whatever the server returns.
- `RequireAuth`: no session → redirect `/login`. `401` clears session and redirects; `403` renders `ErrorState` "not permitted".
- Sidebar filters items by `useCan`. Scope text is displayed only when the server supplied it.
- `Login.tsx`: minimal token entry form (the real login flow is owned by auth-rbac; keep this a stub).
- Vitest: redirect, 401/403, nav hidden without capability, multi-role union, scope shown only when supplied, persona label or prompt text grants nothing.
- Playwright journey 2: unauthenticated visit → `/login`; `401` mid-session → back to `/login`.

### D-05 — context and review primitives (r1)
Files: `src/components/{ScopeBadge,Citations,ActionReview,SkillEntry}.tsx`, `src/__tests__/d05_r1_primitives.test.tsx`, `e2e/d05_r1_assist.spec.ts`.
- `ScopeBadge({scope?})`: renders nothing when `scope` is absent.
- `Citations({items?})`: renders nothing when empty or absent; no invented labels.
- `ActionReview({action, status})`: `status` is `"proposed" | "completed"`; visibly different text and style; props only (no `onConfirm` mutation wiring here, owning modules supply their own buttons via `children`). Rendering calls no function.
- `SkillEntry`: button plus global shortcut `Ctrl/Cmd+K` that opens the D-01 drawer with supported assistance only. No navigation commands (OQ-07).
- Vitest: scope and citations render exactly, missing data not invented, proposed vs completed distinct, mutation spy never called on render, shortcut opens assistance only.
- Playwright journey 3: `Ctrl/Cmd+K` opens assistance drawer; no navigation command appears. Journey 4 (optional, only if time): proposed vs completed review states visible in a demo route. Skip the demo route if it needs extra code; Vitest already covers it.

## 5. Playwright summary (4 journeys max)

| # | Spec file | Proves |
|---|---|---|
| 1 | `d01_r2_shell.spec.ts` | Shell usable at narrow width, drawer opens and closes |
| 2 | `d02_r2_session.spec.ts` | Login redirect, mid-session `401` |
| 3 | `d05_r1_assist.spec.ts` | Keyboard shortcut opens assistance only |
| 4 | `d04_r2_runner.spec.ts` | Smoke: app boots with mocked API, no console errors |

All use `page.route('**/api/**', …)` with typed fixtures. No backend, no database. CI: `npx playwright install --with-deps chromium && npm run test:e2e`.

## 6. Verification (definition of done)

Per decision: acceptance tests exist and pass; `./scripts/dev.sh verify frontend-foundation <D-ID>`; `npm run build` has zero TS errors.
Final: `npm test`, `npm run test:e2e`, `./scripts/dev.sh impact --git-diff main` (check stale `@rN` pins in downstream modules), `./scripts/dev.sh roadmap`.
A decision counts as done only once its tests pass on a clean `main`.

## 7. Open risks and decisions needed

1. **Approve the D-04 r2 spec revision and Owned Paths expansion** (Playwright). Without it, the Playwright work must be dropped.
2. **`/auth/me` does not exist in the backend.** D-02 depends on `auth-rbac:D-02@r2`. Options: (a) mock it from a hand-defined fixture and flag the gap in the PR; (b) wait for auth-rbac. I recommend (a). The shape is defined by the D-02 r2 spec, and the client stays untouched when the real endpoint lands.
3. **shadcn/ui:** spec text mentions shadcn primitives. Plan is to add none until a criterion needs one. Confirm this is acceptable.
4. **Playwright install size:** chromium download is roughly 150 MB. Local and CI only; nothing goes into the bundle.
5. **Existing scaffold removal:** the welcome page and module cards are deleted. Confirm nothing links to them.
