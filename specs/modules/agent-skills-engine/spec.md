# Module: agent-skills-engine

- **Status:** Active
- **Depends On:** `auth-rbac` (D-02), `time-logs` (D-01), `policy-vault` (D-01, D-02), `kras-performance` (D-01, D-02)
- **Owned Paths:** `backend/app/modules/agent_engine/`, `backend/tests/agent_engine/`, `frontend/src/features/chat/`, `frontend/src/features/compliance-reports/`, `frontend/src/features/hr-skills/`

## Decisions & Revisions

### D-01: Role-Scoped Read Tools

- **r1 (2026-12-04) [Active]:** The agent uses named, validated tools for
  scoped HR-record queries, policy search, loading approved HR skills, and
  report generation. Data access is authorized using server-verified identity
  and tool-layer checks; the model cannot issue arbitrary SQL.
  - **Acceptance Criteria:** Tests prove tool input validation and employee,
    manager, and HR-admin data scopes; tests reject prompt-supplied identity
    overrides.

### D-02: Human Approval for Actions

- **r1 (2026-12-04) [Active]:** Any proposed database mutation or external
  notification pauses in a durable human-in-the-loop approval state. Only an
  authorized approver can resume execution.
  - **Acceptance Criteria:** Tests verify a proposed action has no side effect
    before approval and that unauthorized users cannot approve or resume it.

### D-03: Dynamic HR Skills

- **r1 (2026-12-04) [Active]:** HR-authored workflow instructions are stored
  as Markdown records and loaded at runtime. Skills do not grant permissions;
  tool authorization remains independent of skill text.
  - **Acceptance Criteria:** Tests verify skill access is role-authorized and
    untrusted skill instructions cannot widen tool access.

### D-04: Structured Reports and Audit

- **r1 (2026-12-04) [Active]:** Report results use validated structured data
  and may be exported as downloadable artifacts. Sensitive report generation
  and action approvals are auditable.
  - **Acceptance Criteria:** Tests validate report output schemas, CSV escaping,
    and actor attribution in the audit trail.
