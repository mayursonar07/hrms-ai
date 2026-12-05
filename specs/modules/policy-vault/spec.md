# Module: policy-vault

- **Status:** Active
- **Depends On:** `auth-rbac` (D-02)
- **Owned Paths:** `backend/app/modules/policy_vault/`, `backend/tests/policy_vault/`, `frontend/src/features/policy-vault/`

## Decisions & Revisions

### D-01: Versioned Policy Documents

- **r1 (2026-12-04) [Active]:** Policy documents are stored with a title,
  version, effective date, status (`active` or `archived`), and a reference to
  the stored source object. Only active, effective versions are eligible for
  policy answers by default.
  - **Acceptance Criteria:** Tests verify document metadata validation and
    that archived or not-yet-effective versions are excluded from default
    policy search.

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
