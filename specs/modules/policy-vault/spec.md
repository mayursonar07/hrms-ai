# Module: policy-vault

- **Status:** Active
- **Depends On:** `auth-rbac` (D-02)
- **Owned Paths:** `backend/app/modules/policy_vault/`, `backend/tests/policy_vault/`, `frontend/src/features/policy-vault/`

## Decisions & Revisions

### D-01: Versioned Policy Documents

- **r1 (2026-12-04) [Superseded]:** Policy documents are stored with a title,
  version, effective date, status (`active` or `archived`), and a reference to
  the stored source object. Only active, effective versions are eligible for
  policy answers by default.
  - **Acceptance Criteria:** Tests verify document metadata validation and
    that archived or not-yet-effective versions are excluded from default
    policy search.

- **r2 (2026-12-19) [Active]:** Keep the r1 document metadata and active,
  effective version rules. The current HR policy decision is that an approved
  half-day of leave counts as an office day for hybrid compliance. HR may
  change this rule through a future policy decision. Policy documents must
  support versioning and effective dates so future rules can be traced to
  their source; the runtime configuration and change workflow are not yet
  defined (OQ-10).
  - **Reason:** Resolves [OQ-01] and keeps policy changes traceable without
    assuming an existing HR configuration interface.
  - **Acceptance Criteria:** Tests retain r1 metadata and eligibility checks;
    a policy source containing the rule is traceable to its version,
    effective date, and source clause; future-dated versions do not replace
    the current version before their effective date.

### D-02: Search and Citations

- **r1 (2026-12-04) [Active]:** Policy search may combine semantic/vector and
  text retrieval, but every returned excerpt includes its policy title,
  version, effective date, and source clause or page reference.
  - **Acceptance Criteria:** Search results are linked to a persisted source
    chunk and include sufficient metadata to locate the quoted policy text.

### D-03: Ingestion Integrity

- **r1 (2026-12-04) [Active]:** Uploaded PDF and Markdown documents are
  extracted into traceable chunks; the source document remains authoritative.
  - **Acceptance Criteria:** Tests verify chunk-to-source traceability and
    that failed extraction is reported rather than silently treated as a
    successful ingestion.

### D-04: Policy Browser, Upload, and Cited Search UI

- **r1 (2026-12-18) [Superseded]:** Inside `frontend/src/features/policy-vault/`, provide a searchable policy vault that defaults to `active`, effective policy versions, displays each excerpt alongside its document title, version, effective date, and source clause or page citation, and lets authorized users upload PDF or Markdown policies with visible ingestion and extraction status (reporting failures clearly rather than showing success).
  - **Upstream:** `policy-vault:D-01@r1`, `policy-vault:D-02@r1`, `policy-vault:D-03@r1`, `frontend-foundation:D-01@r1`, `frontend-foundation:D-02@r1`, `frontend-foundation:D-03@r1`
  - **Reason:** Ensures every user sees trustworthy, cited HR policies and prevents unverified or failed document uploads from looking active.
  - **Acceptance Criteria:** Tests in `frontend/src/features/policy-vault/__tests__/d04_r1*.test.tsx` verify active-only default filtering, citation metadata rendering on search results, capability-gated upload controls, and explicit error display when ingestion extraction fails.

- **r2 (2026-12-19) [Active]:** Keep the r1 policy browser, citations,
  authorized upload, and ingestion status behavior. Show a clear no-match
  state when a successful search returns no results, distinct from a search
  failure; do not generate an answer or source when none was returned. The
  assistant and HR escalation actions require their own contracts.
  - **Upstream:** `policy-vault:D-01@r2`, `policy-vault:D-02@r1`, `policy-vault:D-03@r1`, `frontend-foundation:D-01@r2`, `frontend-foundation:D-02@r2`, `frontend-foundation:D-03@r1`
  - **Reason:** Makes empty results clear and aligns the UI with current
    policy and shared frontend decisions.
  - **Acceptance Criteria:** Tests in `frontend/src/features/policy-vault/__tests__/d04_r2*.test.tsx` retain r1 checks and distinguish no matches from errors without displaying a fabricated citation.
