# Module: agent-skills-engine

- **Status:** Active
- **Depends On:** `auth-rbac` (D-02), `time-logs` (D-01), `policy-vault` (D-01, D-02), `kras-performance` (D-01, D-02)
- **Owned Paths:** `backend/app/modules/agent_engine/`, `backend/tests/agent_engine/`, `frontend/src/features/chat/`, `frontend/src/features/compliance-reports/`, `frontend/src/features/hr-skills/`

## Decisions & Revisions

### D-01: Role-Scoped Read Tools

- **r1 (2026-12-04) [Superseded]:** The agent uses named, validated tools for
  scoped HR-record queries, policy search, loading approved HR skills, and
  report generation. Data access is authorized using server-verified identity
  and tool-layer checks; the model cannot issue arbitrary SQL.
  - **Acceptance Criteria:** Tests prove tool input validation and employee,
    manager, and HR-admin data scopes; tests reject prompt-supplied identity
    overrides.

- **r2 (2026-12-16) [Active]:** The agent uses named, validated tools for
  scoped HR-record queries, policy search, loading approved HR skills, and
  report generation. Each tool checks the caller's job roles and permissions
  from `auth-rbac` D-02 r2 (union of all their roles, widest scope wins). The
  model cannot issue arbitrary SQL.
  - **Reason:** Roles changed from three fixed roles to multiple job roles.
  - **Acceptance Criteria:** Tests prove tool input validation and data scope
    for each job role, including a person with several roles; `hr_staff` is
    denied salary and performance data; tests reject prompt-supplied identity
    or role overrides.


### D-02: Human Approval for Actions

- **r1 (2026-12-04) [Superseded]:** Any proposed database mutation or external
  notification pauses in a durable human-in-the-loop approval state. Only an
  authorized approver can resume execution.
  - **Acceptance Criteria:** Tests verify a proposed action has no side effect
    before approval and that unauthorized users cannot approve or resume it.

- **r2 (2026-12-16) [Active]:** Any proposed database mutation or external
  notification pauses in a durable human-in-the-loop approval state. Only a
  person whose job roles have `approve` permission for that area and scope
  (`auth-rbac` D-02 r2) can resume it, and never for their own request.
  - **Reason:** Approval rights now depend on job role and reporting line.
  - **Acceptance Criteria:** Tests verify no side effect before approval; an
    engineering head can approve for their subtree but not outside it; a CEO
    can approve any; `hr_staff` and the requester cannot approve; and each
    approval is audited.


### D-03: Dynamic HR Skills

- **r1 (2026-12-04) [Superseded]:** HR-authored workflow instructions are stored
  as Markdown records and loaded at runtime. Skills do not grant permissions;
  tool authorization remains independent of skill text.
  - **Acceptance Criteria:** Tests verify skill access is role-authorized and
    untrusted skill instructions cannot widen tool access.

- **r2 (2026-12-16) [Active]:** HR-authored workflow instructions are stored
  as Markdown records and loaded at runtime. Each skill lists the job roles
  allowed to call it (one or more). Skills do not grant permissions; tool
  authorization remains independent of skill text.
  - **Reason:** Allowed callers are now job roles, and a person may have
    several.
  - **Acceptance Criteria:** Tests verify skill access by job role (including
    multiple roles), and that untrusted skill instructions cannot widen tool
    access.


### D-04: Structured Reports and Audit

- **r1 (2026-12-04) [Active]:** Report results use validated structured data
  and may be exported as downloadable artifacts. Sensitive report generation
  and action approvals are auditable.
  - **Acceptance Criteria:** Tests validate report output schemas, CSV escaping,
    and actor attribution in the audit trail.

### D-05: Scoped HR Assistant Chat and Human Approval UI

- **r1 (2026-12-18) [Active]:** Inside `frontend/src/features/chat/`, provide the HR assistant conversation workspace backed by server-verified identity (never passing user IDs or roles from client state as authority). When the agent pauses on a LangGraph `interrupt()` for a mutation or external notification, render a clear pending-action review card showing proposed changes and allow Approve or Reject actions only when the user holds the matching `approve` capability and is not the requester.
  - **Upstream:** `agent-skills-engine:D-01@r2`, `agent-skills-engine:D-02@r2`, `frontend-foundation:D-01@r1`, `frontend-foundation:D-02@r1`, `frontend-foundation:D-03@r1`
  - **Reason:** Makes durable human-in-the-loop approvals transparent and safe while keeping policy and tool authorization strictly server-side.
  - **Acceptance Criteria:** Tests in `frontend/src/features/chat/__tests__/d05_r1*.test.tsx` verify that chat requests omit client-asserted role fields, cited policy/data responses render cleanly, pending `interrupt()` approval cards show proposed payloads, and Approve/Reject buttons are disabled or hidden for the requester and unauthorized users.

### D-06: Dynamic HR Skills Runner and Structured Reports UI

- **r1 (2026-12-18) [Active]:** Inside `frontend/src/features/hr-skills/` and `frontend/src/features/compliance-reports/`, provide a catalog of HR-authored dynamic skills filtered by server-permitted job roles, a schema-driven runner that collects validated inputs without bespoke per-workflow UI pages, and a structured report viewer with safe CSV export for authorized users.
  - **Upstream:** `agent-skills-engine:D-03@r2`, `agent-skills-engine:D-04@r1`, `frontend-foundation:D-01@r1`, `frontend-foundation:D-02@r1`, `frontend-foundation:D-03@r1`
  - **Reason:** Lets HR introduce new dynamic workflows through `hr_skills` data rather than custom React screens, minimizing ongoing UI maintenance.
  - **Acceptance Criteria:** Tests in `frontend/src/features/hr-skills/__tests__/d06_r1*.test.tsx` and `frontend/src/features/compliance-reports/__tests__/d06_r1*.test.tsx` verify role-filtered skill listing, dynamic input rendering and validation error display, structured report table rendering, and CSV download triggering without client-side formula-injection bugs.
