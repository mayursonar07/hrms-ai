---
name: resolve-open-question
description: Formalize an architectural or business decision for an open question in OPEN_QUESTIONS.md and update affected module specs.
---

# Workflow: Resolving Open Questions

Use this workflow to transition unresolved questions from `specs/OPEN_QUESTIONS.md` into concrete module decisions, unblocking implementation.

## 1. Identify the Question

1. Open `specs/OPEN_QUESTIONS.md`.
2. Locate the question identifier (e.g., `[OQ-01]`), which can be:
   - **Blocking:** Must be resolved before the affected module or its dependents can be implemented.
   - **Non-Blocking:** Has a documented default assumption.
3. Note all affected modules listed under `**Modules:**`.

## 2. Obtain or Confirm Resolution

1. Clarify the architectural decision, business rule, or policy interpretation with the user or product owner.
2. Confirm:
   - What is the exact agreed behavior?
   - Does this create an exception, rule constraint, or new workflow?
   - Does it affect API contracts, database schemas, or calculation formulas?

## 3. Update Affected Module Specs

For each affected module:
1. Open `specs/modules/<module-slug>/spec.md`. Always write decisions, rationales, and acceptance criteria in simple, clear, and developer-friendly language.
2. Determine if the resolution:
   - Requires a new decision (`D-XX: r1`).
   - Requires revising an existing decision (`D-XX: rN [Superseded]` -> `r<N+1> [Active]`).
3. Under the decision's `Reason`, explicitly cite the resolved question:
   ```markdown
   - **Reason:** Resolves [OQ-01]. <Specific rationale in simple, developer-friendly language>.
   ```
4. Define concrete `Acceptance Criteria` that can be proven via tests in `backend/tests/<module>/test_dXX_rY*.py`, expressed in simple, developer-friendly terms.

## 4. Update OPEN_QUESTIONS.md

1. If the question was under `## Blocking`:
   - Remove the question from `## Blocking`.
   - Optionally document the resolution under a `## Resolved Questions` section or archive it in the module spec revision history (keeping explanations simple and developer friendly).
2. If non-blocking default was overridden, update the module decision accordingly.

## 5. Verify Unblocking

1. Run the scope gate on the affected module(s):
   ```sh
   python scripts/spec_gate.py --module <module-slug> --decision <D-ID>
   ```
2. Verify that `Blocking open questions affect: ...` error is gone.
3. Refresh the roadmap DAG:
   ```sh
   python scripts/generate_roadmap.py
   ```
4. Confirm in `specs/dashboard.html` that the affected decisions have moved from "Blocked" to "Ready to Start" or "Waiting on Prerequisites" with clear, developer-friendly status labels.
