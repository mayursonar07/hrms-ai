"""auth-rbac D-05 r1: login accounts and server-side sessions.

Neither table is granted to the low-privilege app role, so row-level
security paths can never read password hashes or refresh-token hashes.
"""

from alembic import op

revision: str = "0003_auth_login_d05"
down_revision: str | None = "0002_auth_rbac_r2"
branch_labels: str | None = None
depends_on: str | None = None

STATEMENTS = [
    """CREATE TABLE employee_credentials (
        employee_id uuid PRIMARY KEY REFERENCES employees (id) ON DELETE CASCADE,
        username text NOT NULL UNIQUE
            CHECK (username = lower(username) AND length(username) BETWEEN 3 AND 64),
        password_hash text NOT NULL,
        must_change_password boolean NOT NULL DEFAULT false,
        failed_attempts integer NOT NULL DEFAULT 0,
        locked_until timestamptz,
        updated_at timestamptz NOT NULL DEFAULT now()
    )""",
    """CREATE TABLE auth_sessions (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        employee_id uuid NOT NULL REFERENCES employees (id) ON DELETE CASCADE,
        refresh_hash text NOT NULL UNIQUE,
        previous_refresh_hash text,
        created_at timestamptz NOT NULL DEFAULT now(),
        expires_at timestamptz NOT NULL,
        revoked_at timestamptz
    )""",
    "CREATE INDEX ix_auth_sessions_employee ON auth_sessions (employee_id)",
    "CREATE INDEX ix_auth_sessions_previous ON auth_sessions (previous_refresh_hash)",
]


def upgrade() -> None:
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS auth_sessions")
    op.execute("DROP TABLE IF EXISTS employee_credentials")
