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
