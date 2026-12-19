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
