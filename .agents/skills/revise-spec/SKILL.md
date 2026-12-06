---
name: revise-spec
description: Propose or apply a formal revision (r1, r2, ...) or new decision to a module spec without breaking spec governance.
---

# Workflow: Spec Revision & Decision Authoring

Use this workflow whenever a change alters product behavior, modifies module boundaries, adds a new architectural decision, or refactors an existing decision.

**Language Standard:** All content written into `spec.md` files—including decision titles, contract descriptions, reasons, and acceptance criteria—must be kept simple, concise, and developer friendly. Avoid convoluted jargon; prioritize clarity and ease of implementation.

## 1. Pre-Flight Verification

1. Run `./scripts/dev.sh context <module-slug> <D-ID>` for the decision, owned paths, dependencies and applicable open questions. Open the full `spec.md` only when adding a new decision or reviewing the whole module.
2. Check the output for blocking open questions affecting this module or its dependencies.
   - If a blocking question exists in `specs/OPEN_QUESTIONS.md`, stop and resolve it first using the `resolve-open-question` workflow.
3. Determine whether this is a **new decision** or a **revision to an existing decision**.

## 2. Decision Revision Rules (`r1` -> `r2`, `r3`...)

When modifying an existing decision (`D-XX`):
1. **Never delete or overwrite historical revisions.** Preserving history is mandatory for auditability.
2. Locate the current active revision:
   ```markdown
   - **rN (YYYY-MM-DD) [Active]:** <Contract description>
   ```
3. Change its status marker to `[Superseded]`:
   ```markdown
   - **rN (YYYY-MM-DD) [Superseded]:** <Contract description>
   ```
4. Append the new revision directly below it (in simple, developer-friendly language):
   ```markdown
   - **r<N+1> (YYYY-MM-DD) [Active]:** <Updated contract description in simple, developer-friendly language>
     - **Reason:** <Clear rationale explaining why the behavior or contract changed>
     - **Acceptance Criteria:** <Specific, testable criteria required for verification>
   ```
5. If the revision introduces new dependencies or prerequisites, update the `Depends On` header or prerequisite references.

## 3. New Decision Authoring Rules (`D-XX`)

When creating a new decision:
1. Identify the highest existing decision number in the module and increment by 1 (e.g., `D-03` -> `D-04`).
2. Format the new decision block, keeping all text simple and developer friendly:
   ```markdown
   ### D-XX: <Decision Title>

   - **r1 (YYYY-MM-DD) [Active]:** <Initial contract description in simple, developer-friendly language>
     - **Reason:** <Problem statement and architectural justification in simple language>
     - **Acceptance Criteria:** <Deterministic criteria with verifiable outcomes>
   ```

## 4. Owned Paths Check

1. Inspect the `- **Owned Paths:**` header at the top of the module's `spec.md`.
2. If the decision requires creating or modifying files in paths not currently covered by `Owned Paths`, update the header with explicit, trailing-slash directory paths or specific file paths.
3. Never use wildcard globs that could leak into another module's domain.

## 5. Scope Gate Verification

Run the scope gate locally from repository root to confirm the spec parses correctly and remains compliant:

```sh
python scripts/spec_gate.py --module <module-slug> --decision D-XX
```

Ensure the gate confirms:
- Module spec exists and is parsed.
- The target decision has an `[Active]` revision.
- Acceptance criteria are present.
- No unresolved blocking open questions exist for the module.
