# Global Open Questions & Pending Decisions

Resolve a blocking question in the relevant module spec before implementing
the affected decision. Once resolved, remove it from this file and preserve
the answer and rationale in the module's revision history using simple,
clear, and developer-friendly language.

## Blocking (must be resolved before implementing affected module)

- **[OQ-01] | Modules:** `time-logs`, `policy-vault` | **Owner:** HR / Product
  - **Question:** For hybrid compliance, does approved half-day leave count as
    an office day, or is it excluded from the weekly denominator?
  - **Blocks:** `time-logs` (hybrid-compliance attendance rules),
    `policy-vault` (policy interpretation), and dependent
    `agent-skills-engine` compliance workflows.

## Non-Blocking (safe to proceed with documented default)

- **[OQ-02] | Modules:** `kras-performance` | **Owner:** HR
  - **Question:** Should KRA cycles support custom quarterly dates per
    department or strictly calendar quarters?
  - **Default Assumption:** Use calendar quarters (Q1–Q4); revisit through a
    new active spec revision if HR requires custom dates.

- **[OQ-03] | Modules:** `auth-rbac`, `time-logs` | **Owner:** HR
  - **Question:** Who approves the CEO's own leave and attendance?
  - **Default Assumption:** It is auto-approved and always audited, since
    nobody can approve their own entry and no one ranks above the CEO.

- **[OQ-04] | Modules:** `auth-rbac` | **Owner:** HR / Product
  - **Question:** Will other departments (finance, sales) get their own
    manager and head roles later?
  - **Default Assumption:** Yes. Add rows to the job-role lookup and a new
    revision for their reporting lines and permissions.

- **[OQ-05] | Modules:** `auth-rbac` | **Owner:** HR / Product
  - **Question:** How is the `ceo` role handed over to a new person?
  - **Default Assumption:** The `ceo` is seeded and cannot be changed through
    the app. Other single-holder roles are transferred by the `ceo`.

- **[OQ-07] | Modules:** `frontend-foundation` | **Owner:** Product
  - **Question:** Should the keyboard assistance entry point also provide
    global navigation commands?
  - **Default Assumption:** Open supported assistance only; do not add global
    navigation commands until a later decision defines them.
