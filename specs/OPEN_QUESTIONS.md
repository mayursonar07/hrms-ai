# Global Open Questions & Pending Decisions

Resolve a blocking question in the relevant module spec before implementing
the affected decision. Once resolved, remove it from this file and preserve
the answer and rationale in the module's revision history using simple,
clear, and developer-friendly language.

## Blocking (must be resolved before implementing affected module)

- **[OQ-06] | Modules:** `agent-skills-engine` | **Owner:** Security / Product
  - **Question:** Who can inspect sensitive audit events, approve or disable
    skills, and pause or resume agent write proposals? What scope, audit trail,
    and recovery rules apply to each control?
  - **Blocks:** The security audit console and emergency controls. A system
    administrator persona does not itself grant these permissions; do not map
    it to `ceo` or add an admin job role without an explicit decision.

- **[OQ-09] | Modules:** `agent-skills-engine` | **Owner:** HR / Product / Security
  - **Question:** How are skills drafted, tested without side effects,
    versioned, approved, published, scheduled, and disabled, and which
    capabilities authorize each step? How should multi-item proposals be
    selected, approved, rejected, and audited?
  - **Blocks:** Skill authoring and publication, scheduled execution, and
    selected-item or batch approval contracts. The existing skill runner and
    single approval UI decisions do not define these behaviors.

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

- **[OQ-08] | Modules:** `time-logs`, `agent-skills-engine` | **Owner:** HR / Product
  - **Question:** Should attendance anomaly insights use only deterministic
    rules, or may model-generated heuristics appear as advisory suggestions?
  - **Default Assumption:** Do not show model-generated anomaly claims. Any
    authoritative attendance or compliance result uses defined deterministic
    rules.

- **[OQ-10] | Modules:** `time-logs`, `policy-vault` | **Owner:** HR / Product
  - **Question:** How should HR configure, approve, and activate future
    hybrid-compliance rule changes? Define the rule representation, access,
    effective dates, and whether or how historical results are recalculated.
  - **Default Assumption:** The approved half-day office-day rule in
    `policy-vault:D-01@r2` applies until a later governed decision changes it.
    Do not claim that runtime configuration or historical recalculation is
    available before its contract is defined and implemented.
