# UX spec revisions pending decisions

This is a review draft, not an active spec. The approved design was reviewed
against the current module decisions. The revisions below must not be used as
implementation contracts until their blockers and missing dependencies are
resolved and they are added to the owning specs through the revision workflow.

## Applied now

- `frontend-foundation:D-01@r2`: shared shell, top bar, capability-filtered
  sidebar, workspace, and on-demand drawer.
- `frontend-foundation:D-02@r2`: server-derived scope and capabilities;
  personas do not grant permissions.
- `frontend-foundation:D-05@r1`: shared scope, citation, review, and assistance
  presentation without feature authorization or mutation logic.
- `time-logs:D-03@r2` and `policy-vault:D-01@r2`: approved half-day leave
  counts as an office day; future runtime policy configuration is OQ-10.
- `time-logs:D-04@r2`, `policy-vault:D-04@r2`, and
  `kras-performance:D-04@r2`: scoped work queue, policy no-match state, and
  authorized review cards, respectively. Their AI-dependent features remain
  pending.
- `auth-rbac:D-04@r2`: directory UI aligned with the revised shell and
  capability rules without adding new permissions.

## Pending module revisions

### `agent-skills-engine:D-05` — assistant and approval UI

Proposed next revision: retain the existing chat and approval rules; display
the server-supplied scope, cited sources, proposed target and changes, and
available provenance. Keep approval and rejection unavailable to the requester
and users without the matching capability. No proposed write or notification
occurs before authorized approval. A selected-item or batch action is not
defined until OQ-09 is resolved.

Acceptance coverage: accurate supplied context and citations, no invented
provenance, no side effects on rendering or before approval, and requester and
out-of-scope approval denial. Test selected-item semantics only after they are
defined and supported by the backend.

Blocked by the module's unresolved OQ-06 and OQ-09. The existing
`D-05@r1` remains the active UI contract.

### `agent-skills-engine:D-06` — skill runner and reports

Proposed next revision: retain the permitted catalog, schema-driven runner,
validated inputs, structured reports, and safe CSV export; show the
server-provided invocation context and errors. The model or client must not
widen a skill's read scope. This is a runner and report contract, not a skill
builder, publishing, or scheduling contract.

Acceptance coverage: authorized catalog filtering, valid and invalid input,
server-provided scope, safe report rendering and export, and rejection of
scope escalation. Blocked by OQ-06 and OQ-09.

### Skill authoring and security controls — decisions not yet assigned

The requested skill builder, sample-only test run, versioned draft,
publication, audit inspector, and emergency pause are not covered by the
current runner decision. OQ-06 and OQ-09 must settle ownership, authorization,
state transitions, audit, safety, and recovery before assigning decision IDs
or active contracts. An audit event existing in `auth-rbac:D-03@r2` does not
establish an audit console or a kill switch.

### `time-logs:D-04` — attendance workspace

The scoped queue is now part of `D-04@r2`. Read-only anomaly assistance needs
defined data and rules before it can become an acceptance criterion. OQ-08
documents the default for anomaly insights. Leave request and withdrawal
flows need separate domain contracts.

Acceptance coverage after resolution: scoped queue items match server data,
unauthorized actions remain unavailable, and authoritative totals are shown
without model calculations.

### `policy-vault:D-04` — cited policy experience

The no-match state is now part of `D-04@r2`. Assistant Q&A and an HR
escalation action need explicit service and action contracts; do not imply that
either exists.

Acceptance coverage after resolution: source metadata is shown accurately,
no-match is distinguishable from service failure, and no fabricated policy
answer or citation appears.

### `kras-performance:D-04` — review workspace

The scoped workspace cards are now part of `D-04@r2`. An AI draft-feedback
trigger requires a defined assistant invocation contract,
data scope, review path, and authorization before adding a dependency or
acceptance criterion. It must not create ratings or calculate scores.

Acceptance coverage after the dependency is defined: scoped card data and
actions follow server capabilities, self-rating stays blocked, and generated
drafts do not submit ratings or change scores.

## Revision impact and next steps

The active `frontend-foundation:D-01` and `D-02` revisions changed from r1 to
r2. The unblocked auth, attendance, policy, and performance UI revisions now
pin r2; the blocked `agent-skills-engine` UI decisions still pin r1. Review
their pins with `./scripts/dev.sh impact` when the blockers are resolved.
Do not silently repin an unreviewed contract or mark a new revision verified
from old test evidence.

Current tooling caveat: `scripts/spec_intel.py` reads the first Upstream line
in the whole decision, including superseded revisions. It can therefore report
old pins as stale even when the active revision pins the current contracts.
Inspect the active revision directly until that parser is corrected.

Resolve the questions in [OPEN_QUESTIONS.md](../specs/OPEN_QUESTIONS.md), then run the
repository preflight, apply the remaining revisions, regenerate the index and
roadmap, and run the relevant gates. The dashboard was regenerated, but its
mainline tests could not reach the test database; Docker was not running.
Keep the source design in `discussions/` until its approved ingestion is
complete.
