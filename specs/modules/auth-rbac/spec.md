# Module: auth-rbac

- **Status:** Active
- **Depends On:** `platform-foundation` (D-01, D-02)
- **Owned Paths:** `backend/app/modules/auth_rbac/`, `backend/tests/auth_rbac/`, `frontend/src/features/auth/`

## Decisions & Revisions

### D-01: Employee Identity and Organization

- **r1 (2026-12-04) [Active]:** The directory represents employees, departments,
  reporting-manager relationships, and employment status. Roles are
  `employee`, `manager`, and `hr_admin`. An employee may have one department
  and at most one direct reporting manager.
  - **Reason:** Establishes the identity and organization contract for the
    deterministic HRMS modules.
  - **Acceptance Criteria:** Validation rejects unknown roles and invalid
    reporting references; tests prove directory records preserve department,
    manager, and employment status.

### D-02: Verified Identity and Authorization

- **r1 (2026-12-04) [Active]:** API identity is derived only from a verified
  JWT. Server-created request context carries the authenticated user ID, role,
  and department into downstream services and agent tools. Authorization is
  enforced in the application and database layers.
  - **Acceptance Criteria:** Requests without valid credentials are rejected;
    role and user identifiers supplied in prompt text or request payloads
    cannot change the authenticated identity; tests cover employee,
    manager/direct-report, and HR-admin access boundaries.

### D-03: Audit Trail

- **r1 (2026-12-04) [Active]:** Authentication and authorization decisions
  affecting sensitive HR operations produce audit events without recording
  credentials, bearer tokens, or other authentication secrets.
  - **Acceptance Criteria:** Tests verify sensitive access is attributable to
    the authenticated actor and that secrets are absent from audit records.
