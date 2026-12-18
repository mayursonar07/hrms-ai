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

### D-02: Approval by Scope and Edit Window

- **r1 (2026-12-04) [Superseded]:** Managers approve or reject attendance for
  authorized direct reports only. Employees cannot edit entries older than
  seven days unless an authorized HR administrator overrides the restriction.
  - **Acceptance Criteria:** Tests cover manager scope, employee edit cutoff,
    and authorized HR override; unauthorized approval and edits are rejected.

- **r2 (2026-12-16) [Active]:** Approving or rejecting attendance and leave
  follows the approver's scope from `auth-rbac` D-02 r2, not only direct
  reports. `engineering_manager` approves for direct reports;
  `engineering_head` approves for managers and everyone under them (subtree);
  `hr_head` approves HR items; `ceo` approves for everyone. Nobody approves
  their own entry. `hr_staff` can read attendance and leave but cannot approve
  or edit. Employees cannot edit entries older than seven days unless the
  `hr_head` or `ceo` overrides the restriction. Every approval, rejection,
  and override is audited (`auth-rbac` D-03 r2).
  - **Reason:** The company now has several approval levels, and the Engineering
    Head must approve managers' leave. Leave approval was not covered before.
  - **Acceptance Criteria:** Tests cover approval by each job role in and out
    of scope (manager direct reports only, engineering head subtree, CEO all),
    rejection of self-approval and of `hr_staff` writes, the seven-day edit
    cutoff, override by `hr_head` and `ceo` only, and audit events for each
    approval and override. Leave requests themselves are specified separately
    (suggested follow-up decision).


### D-03: Attendance and Leave Calculations

- **r1 (2026-12-04) [Active]:** Attendance totals and leave balances are
  calculated deterministically from persisted records, never estimated by an
  LLM.
  - **Acceptance Criteria:** Unit tests verify totals and balances for the
    supported attendance and leave records.

### D-04: Attendance Entry, Totals, and Scoped Approval Inbox UI

- **r1 (2026-12-18) [Active]:** Inside `frontend/src/features/time-logs/`, provide employees a check-in/check-out form with `office`, `remote`, and `field` work modes, read-only deterministic totals and leave balances, and a seven-day edit-window notice. Provide an approval inbox gated by attendance/leave `approve` capability that lists only server-scoped pending entries (`direct_reports`, `subtree`, or `all`), disables self-approval, keeps `hr_staff` strictly read-only, and exposes an audited override control only when override capability is present (`hr_head`, `ceo`).
  - **Upstream:** `time-logs:D-01@r1`, `time-logs:D-02@r2`, `time-logs:D-03@r1`, `frontend-foundation:D-01@r1`, `frontend-foundation:D-02@r1`, `frontend-foundation:D-03@r1`
  - **Reason:** Connects attendance recording, deterministic balances, and multi-level approval workflows to one capability-driven screen without client-side calculations.
  - **Acceptance Criteria:** Tests in `frontend/src/features/time-logs/__tests__/d04_r1*.test.tsx` verify work-mode validation, seven-day cutoff state, read-only view for `hr_staff` capability sets, absence of self-approval actions, scoped approval/override dispatch, and exact rendering of server-calculated totals.
