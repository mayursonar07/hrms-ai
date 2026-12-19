# Module: auth-rbac

- **Status:** Active
- **Depends On:** `platform-foundation` (D-01, D-02)
- **Owned Paths:** `backend/app/modules/auth_rbac/`, `backend/tests/auth_rbac/`, `frontend/src/features/auth/`, `backend/alembic/versions/`

## Decisions & Revisions

### D-01: Employee Identity and Organization

- **r1 (2026-12-04) [Superseded]:** The directory represents employees, departments,
  reporting-manager relationships, and employment status. Roles are
  `employee`, `manager`, and `hr_admin`. An employee may have one department
  and at most one direct reporting manager.
  - **Reason:** Establishes the identity and organization contract for the
    deterministic HRMS modules.
  - **Acceptance Criteria:** Validation rejects unknown roles and invalid
    reporting references; tests prove directory records preserve department,
    manager, and employment status.

- **r2 (2026-12-16) [Active]:** Every person is an employee record with one
  department (optional), at most one direct reporting manager, and an
  employment status. An employee holds one or more job roles. Job roles live in
  a lookup table, so new roles are data, not code. Starting roles:
  `software_developer`, `software_tester`, `engineering_manager`,
  `engineering_head`, `hr_staff`, `hr_head`, and `ceo`. The old `employee`,
  `manager`, and `hr_admin` roles are retired; "employee" now means everyone.
  - **Single holders:** `ceo`, `hr_head`, and `engineering_head` can have only
    one active holder each. The database enforces this, and the API returns a
    clear error. The system must always keep one `ceo`.
  - **Reporting lines:** `ceo` has no manager. `engineering_head` and `hr_head`
    report to the `ceo`. `engineering_manager` reports to the
    `engineering_head`. `software_developer` and `software_tester` report to an
    `engineering_manager`. `hr_staff` reports to the `hr_head`. When a person
    has several roles, their highest-ranking role decides who they may report
    to. Rank, high to low: `ceo`; `engineering_head` and `hr_head`;
    `engineering_manager`; `hr_staff`, `software_developer`, and
    `software_tester`. Nobody may report to themselves, and cycles are
    rejected. Team size (2-4 reports per manager) is demo data, not a rule.
  - **Who can change roles:** Only the `ceo` can assign or remove any job role.
    Handing over a single-holder role is one atomic transfer by the `ceo`, so
    there is never a second holder. The `ceo` role itself is seeded and cannot
    be changed through the app (see OQ-05). Every change is audited (D-03).
  - **Reason:** Access will depend on what people do, and people can do more
    than one thing. A role lookup and a clear company tree let HR decide
    access later without changing the data model.
  - **Acceptance Criteria:** Validation rejects unknown job roles, an employee
    with no job role, a missing or self reporting manager, reporting cycles,
    and a wrong reporting line for the highest-ranking role. Tests prove a
    second `ceo`, `hr_head`, or `engineering_head` is rejected by both the API
    and the database; a transfer is atomic; removing the only `ceo` is
    rejected; an employee can hold several roles and all are returned; a
    non-`ceo` cannot assign or remove roles; and directory records preserve
    department, manager, job roles, and employment status.

### D-02: Verified Identity and Authorization

- **r1 (2026-12-04) [Superseded]:** API identity is derived only from a verified
  JWT. Server-created request context carries the authenticated user ID, role,
  and department into downstream services and agent tools. Authorization is
  enforced in the application and database layers.
  - **Acceptance Criteria:** Requests without valid credentials are rejected;
    role and user identifiers supplied in prompt text or request payloads
    cannot change the authenticated identity; tests cover employee,
    manager/direct-report, and HR-admin access boundaries.

- **r2 (2026-12-16) [Active]:** API identity comes only from a verified JWT,
  which proves the user ID (and department). Job roles are read from the
  directory on every request, so a role change applies immediately and old
  tokens cannot keep old roles. The server-created request context carries
  user ID, job roles, and department into services and agent tools. Role or
  user values in prompts or request payloads are ignored. Permissions belong
  to job roles, not people. A permission is an area (`attendance`, `leave`,
  `salary`, `performance`, `directory`, `policy`, `audit`), an action (`read`,
  `write`, `approve`), and a scope (`self`, `direct_reports`, `subtree`,
  `all`). `subtree` means everyone below the person in the reporting line.
  - **Rules:** A person with several roles gets the union of their
    permissions; for the same area and action, the widest scope wins. There
    are no deny rules: a missing permission is a denial. Nobody can approve
    their own attendance or leave. The same check runs in the application and
    in the database (row-level security).
  - **Starting permissions:**
    - Everyone (every job role): own attendance and leave (read, write), own
      salary (read), own performance (read) and self-assessment (write).
      Everyone can read active policies. `software_developer` and
      `software_tester` have nothing more for now.
    - `engineering_manager`: `direct_reports` read for attendance, leave,
      salary, and performance; approve attendance and leave; rate performance.
    - `engineering_head`: the same as `engineering_manager`, with `subtree`
      scope, so managers and everyone under them.
    - `hr_staff`: `all` read for attendance and leave only. No salary,
      performance, or write access.
    - `hr_head`: `all` read and write for attendance, leave, salary, and
      performance; approve HR items; read directory data. Cannot assign roles.
    - `ceo`: `all` read, write, and approve everything, and the only role that
      can assign or remove job roles.
  - **Reason:** The company has a clear tree, people can wear several hats,
    and HR must be able to give each hat exactly the data it needs.
  - **Acceptance Criteria:** Requests without valid credentials are rejected;
    role and user values in prompts or payloads cannot change identity. Tests
    cover each job role's allowed and denied access (employee-level self
    access, `engineering_manager` direct reports only, `engineering_head`
    managers and their reports but not HR, `hr_staff` read-only attendance and
    leave with salary and performance denied, `hr_head` read and write on all,
    `ceo` everything); a user with several roles gets the union and never
    more; self-approval is rejected; a role change takes effect on the next
    request; and the database layer blocks out-of-scope rows even if the
    application check is skipped.
  - **Follow-up (frontend-foundation):** `GET /auth-rbac/me` currently returns
    only `user_id`, `job_roles`, and `department_id`. The portal also needs the
    employee's capabilities (`area`, `action`, `scope`). Until the endpoint
    returns them, the portal adds a temporary baseline in
    `frontend/src/lib/mockSession.ts`. When capabilities ship: run
    `./scripts/dev.sh api-types`, make the portal session use the real response
    and delete `mockSession.ts`.

### D-03: Audit Trail

- **r1 (2026-12-04) [Superseded]:** Authentication and authorization decisions
  affecting sensitive HR operations produce audit events without recording
  credentials, bearer tokens, or other authentication secrets.
  - **Acceptance Criteria:** Tests verify sensitive access is attributable to
    the authenticated actor and that secrets are absent from audit records.

- **r2 (2026-12-16) [Active]:** Authentication and authorization decisions on
  sensitive HR operations produce audit events. This includes every read,
  write, approval, and denial of sensitive data by any privileged job role
  (`engineering_manager`, `engineering_head`, `hr_staff`, `hr_head`, `ceo`),
  every `hr_head` write, and every job-role assign, remove, or transfer. An
  event records the actor, the job roles used, the action, the area, the
  target employee, allowed or denied, and the time. Credentials, bearer
  tokens, and other secrets are never recorded.
  - **Reason:** HR Head and CEO can change sensitive data, so every action
    must be traceable and reviewable.
  - **Acceptance Criteria:** Tests verify each privileged read, write, approve,
    and role change creates an attributable event; denied attempts are logged;
    role transfers record before and after; and secrets are absent from audit
    records.

### D-04: Employee Directory, Org Tree, and Role Management UI

- **r1 (2026-12-18) [Superseded]:** Inside `frontend/src/features/auth/`, provide the sign-in flow, employee directory view, reporting-line org view, and job-role management panel. Directory fields and actions obey server-returned capabilities from `/auth/me`; role assignment and single-holder transfers (`hr_head`, `engineering_head`) appear only when the user holds role-assignment capability (`ceo`), never show `ceo` reassignment in the app (see OQ-05), and surface clear server validation errors on cycle or reporting-line violations.
  - **Upstream:** `auth-rbac:D-01@r2`, `auth-rbac:D-02@r2`, `auth-rbac:D-03@r2`, `frontend-foundation:D-01@r1`, `frontend-foundation:D-02@r1`, `frontend-foundation:D-03@r1`
  - **Reason:** Gives employees, managers, HR, and the CEO a capability-safe UI over the multi-role directory without duplicating RBAC logic in the browser.
  - **Acceptance Criteria:** Tests in `frontend/src/features/auth/__tests__/d04_r1*.test.tsx` verify directory rendering from typed API responses, hiding role-assignment controls when capability is absent, rendering multi-role badges and atomic single-holder transfer confirmation when authorized, and displaying clear API validation errors without leaking secrets.

- **r2 (2026-12-19) [Active]:** Keep all r1 sign-in, directory, reporting-line,
  role-management, and authorization behavior in the revised shared shell.
  Personas are examples only; directory controls use server capabilities,
  not persona labels, including for employees with multiple job roles.
  - **Upstream:** `auth-rbac:D-01@r2`, `auth-rbac:D-02@r2`, `auth-rbac:D-03@r2`, `frontend-foundation:D-01@r2`, `frontend-foundation:D-02@r2`, `frontend-foundation:D-03@r1`
  - **Reason:** Aligns the directory UI with the revised shell and
    capability-driven scope display without changing permissions.
  - **Acceptance Criteria:** Tests in `frontend/src/features/auth/__tests__/d04_r2*.test.tsx` retain r1 checks and verify persona labels cannot grant directory or role-management access.

### D-05: Username and Password Login, Sessions, and Account Creation

- **r1 (2026-12-20) [Active]:** People sign in with a username and password and
  get a short-lived access token. The token proves who they are (D-02); it does
  not replace the job-role checks.
  - **Accounts:** A login account belongs to one employee: a unique lowercase
    username (3-64 characters: `a-z`, `0-9`, `.`, `_`, `-`) and a password
    hash. Passwords are at least 12 characters. They are stored only as a salted
    scrypt hash, never in plain text, logs, audit events, or API responses.
  - **Creating accounts:** Only holders of `directory:write` (the `ceo`) can
    create an account. `POST /auth-rbac/employees` accepts an optional
    `username` and `temporary_password` (both or neither). `PUT
    /auth-rbac/employees/{id}/credentials` adds a login to an existing employee
    or resets it. A temporary password forces a change at first sign-in; until
    it is changed the only calls allowed are `me`, `logout`, and
    `change-password`. A reset also ends all of that person's sessions.
  - **Sign in:** `POST /auth-rbac/login` returns `access_token` (a 15-minute
    JWT), `expires_in`, and `must_change_password`. It also sets a `HttpOnly`,
    `SameSite=Strict` cookie holding an opaque refresh token. A wrong username,
    wrong password, terminated employee, or employee with no active job role
    all get the same `401 Invalid username or password`. After 5 wrong
    passwords in a row the account is locked for 15 minutes (`429`); a correct
    login clears the counter.
  - **Sessions:** Each login creates a session that lasts at most 8 hours. The
    server stores only a hash of the refresh token. `POST /auth-rbac/refresh`
    swaps the cookie for a new one and returns a new access token. Reusing an
    already-swapped refresh token ends the session. `POST /auth-rbac/logout`
    ends the session and clears the cookie. An access token tied to an ended
    session is rejected on the next request. `POST /auth-rbac/change-password`
    needs the current password and ends the person's other sessions.
  - **Audit:** Login success and failure (for a known employee), logout,
    password change, and account create or reset are audit events (D-03). The
    unknown-username case is not recorded because there is no actor.
  - **Portal:** `GET /auth-rbac/me` also returns the caller's capabilities
    (`area`, `action`, `scope`), as planned in D-02. The sign-in page uses
    username and password, renews the access token once on a `401`, and signs
    out on the server. A "People" page lets a person with `directory:write`
    create an employee and an account. The temporary
    `frontend/src/lib/mockSession.ts` is removed. The sign-in flow touches the
    `frontend-foundation` files `Login.tsx`, `session.tsx`, `api/client.ts`.
  - **Dev tooling:** `./scripts/dev.sh seed-demo` creates one demo account per
    job role (local databases only). `./scripts/dev.sh migrate` runs the
    database migrations.
  - **Reason:** The portal only accepted a hand-made token, and there was no way
    to create accounts. Short access tokens plus server-side sessions give real
    sign-out and quick revocation without trusting the browser.
  - **Acceptance Criteria:** Tests in `backend/tests/auth_rbac/test_d05_r1*.py`
    and `frontend/src/features/auth/__tests__/d05_r1*.test.tsx` verify: a correct login
    returns a token that `me` accepts and a refresh cookie that is `HttpOnly`;
    wrong password, unknown user, and terminated employee give the same `401`;
    the 5th wrong password locks the account and a locked account rejects the
    right password; the password is never stored or returned in plain text and
    never appears in audit events; refresh rotates the token and reusing the old
    one ends the session; logout makes the old access token fail; a temporary
    password blocks everything except `me`, `logout`, and `change-password`
    until changed; only `directory:write` holders can create or reset accounts;
    duplicate usernames and short passwords are rejected; `me` returns
    capabilities as a union across roles; the sign-in page posts username and
    password and the client renews once on `401`; and the People page is hidden
    without the `directory:write` capability.
