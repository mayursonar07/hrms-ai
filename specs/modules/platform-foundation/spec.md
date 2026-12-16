# Module: platform-foundation

- **Status:** Active
- **Depends On:** None
- **Owned Paths:** `backend/app/core/`, `backend/app/main.py`, `backend/alembic/`, `backend/alembic.ini`, `backend/docker/`, `backend/Dockerfile`, `docker-compose.yml`, `.env.example`, `backend/tests/platform_foundation/`

## Decisions & Revisions

### D-01: Configuration and Database Connection

- **r1 (2026-12-05) [Active]:** The backend reads its settings, including the
  PostgreSQL connection URL, from environment variables through one typed
  settings object. It connects to PostgreSQL with a single SQLAlchemy 2 async
  engine and provides one async session per request. Credentials are never
  committed; `.env.example` documents the required variables with
  placeholder values only.
  - **Reason:** Gives every module one consistent, secret-free way to reach
    the authoritative PostgreSQL store required by `specs/SPEC.md`.
  - **Acceptance Criteria:** Tests verify that a missing or invalid database
    URL fails at startup with a clear error that does not print the password;
    that a request-scoped session can execute a query against a real
    PostgreSQL database; and that sessions are closed after each request.

### D-02: Schema Migrations

- **r1 (2026-12-05) [Active]:** Alembic is the only mechanism that creates or
  changes database tables. It reads the same database URL as the application,
  uses the shared SQLAlchemy model metadata, and runs as an explicit step, not
  automatically when the API starts. The `pgvector` extension is enabled before
  any module migration that needs it.
  - **Reason:** Keeps every environment's schema identical, versioned, and
    reviewable.
  - **Acceptance Criteria:** Tests verify that migrations apply cleanly to an
    empty PostgreSQL database, that `pgvector` is available afterwards, and
    that applying migrations twice makes no further change.

### D-03: Liveness and Readiness Checks

- **r1 (2026-12-05) [Active]:** `GET /health/live` reports only that the API
  process is running. `GET /health/ready` reports ready only when the database
  can be reached. When it cannot, it returns HTTP 503 with a generic message
  and no connection details. Neither endpoint requires authentication or
  returns HR data. The existing `GET /health` response remains unchanged.
  - **Reason:** Distinguishes "the API is running" from "the API can use its
    database" so a broken database connection is detected.
  - **Acceptance Criteria:** Tests verify that live returns 200 without a
    database; that ready returns 200 with a reachable database and 503 with an
    unreachable one; that the 503 body contains no host, user, or password; and
    that `GET /health` still returns `{"status": "ok"}`.

### D-04: Local Environment and Test Database

- **r1 (2026-12-05) [Active]:** Docker Compose starts PostgreSQL 16 with
  `pgvector`, applies migrations in a one-time step, and starts the backend
  only after both succeed. Database-dependent tests run against a real
  PostgreSQL instance, never SQLite, and use a database separate from
  development data. The PostgreSQL image version is pinned.
  - **Reason:** Makes local setup repeatable and ensures tests exercise the
    same database features as production, including `pgvector` and later
    row-level security.
  - **Acceptance Criteria:** A fresh `docker compose up` yields a backend whose
    `/health/ready` returns 200 without manual steps; the database test
    fixtures refuse to run against a database other than the dedicated test
    database; and the documented test command passes against that database.
