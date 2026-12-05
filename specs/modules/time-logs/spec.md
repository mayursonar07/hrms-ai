# Module: time-logs

- **Status:** Active
- **Depends On:** `auth-rbac` (D-01, D-02), `policy-vault` (D-01)
- **Owned Paths:** `backend/app/modules/time_logs/`, `backend/tests/time_logs/`, `frontend/src/features/time-logs/`

## Decisions & Revisions

### D-01: Attendance Entry

- **r1 (2026-12-04) [Active]:** An attendance entry records an employee's
  check-in and check-out timestamps and a `work_mode` of `office`, `remote`,
  or `field`. Entries are associated with their authenticated employee.
  - **Acceptance Criteria:** API validation rejects missing or unsupported
    work modes and invalid timestamp order; an employee cannot create an
    entry for another employee by supplying a different employee ID.

### D-02: Manager Approval and Edit Window

- **r1 (2026-12-04) [Active]:** Managers approve or reject attendance for
  authorized direct reports only. Employees cannot edit entries older than
  seven days unless an authorized HR administrator overrides the restriction.
  - **Acceptance Criteria:** Tests cover manager scope, employee edit cutoff,
    and authorized HR override; unauthorized approval and edits are rejected.

### D-03: Attendance and Leave Calculations

- **r1 (2026-12-04) [Active]:** Attendance totals and leave balances are
  calculated deterministically from persisted records, never estimated by an
  LLM.
  - **Acceptance Criteria:** Unit tests verify totals and balances for the
    supported attendance and leave records.
