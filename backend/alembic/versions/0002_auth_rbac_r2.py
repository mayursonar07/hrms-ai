"""auth-rbac r2: job roles, reporting tree, permissions, audit trail, RLS."""

from alembic import op

revision: str = "0002_auth_rbac_r2"
down_revision: str | None = "0001_enable_pgvector"
branch_labels: str | None = None
depends_on: str | None = None

CEO_ID = "00000000-0000-0000-0000-00000000ce00"

# code, rank, single_holder, privileged, reports_to_role
JOB_ROLES = [
    ("ceo", 4, True, True, None),
    ("engineering_head", 3, True, True, "ceo"),
    ("hr_head", 3, True, True, "ceo"),
    ("engineering_manager", 2, False, True, "engineering_head"),
    ("hr_staff", 1, False, True, "hr_head"),
    ("software_developer", 1, False, False, "engineering_manager"),
    ("software_tester", 1, False, False, "engineering_manager"),
]
ALL_ROLES = [r[0] for r in JOB_ROLES]
AREAS = [
    "attendance",
    "leave",
    "salary",
    "performance",
    "directory",
    "policy",
    "audit",
]
ACTIONS = ["read", "write", "approve"]
MANAGER_AREAS = ["attendance", "leave", "salary", "performance"]


def _permissions() -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    for role in ALL_ROLES:
        rows += [
            (role, "attendance", "read", "self"),
            (role, "attendance", "write", "self"),
            (role, "leave", "read", "self"),
            (role, "leave", "write", "self"),
            (role, "salary", "read", "self"),
            (role, "performance", "read", "self"),
            (role, "performance", "write", "self"),
            (role, "policy", "read", "all"),
        ]
    for role, scope in (
        ("engineering_manager", "direct_reports"),
        ("engineering_head", "subtree"),
    ):
        for area in MANAGER_AREAS:
            rows.append((role, area, "read", scope))
        rows += [
            (role, "attendance", "approve", scope),
            (role, "leave", "approve", scope),
            (role, "performance", "write", scope),
        ]
    rows += [
        ("hr_staff", "attendance", "read", "all"),
        ("hr_staff", "leave", "read", "all"),
    ]
    for area in MANAGER_AREAS:
        rows += [("hr_head", area, "read", "all"), ("hr_head", area, "write", "all")]
    rows += [
        ("hr_head", "attendance", "approve", "all"),
        ("hr_head", "leave", "approve", "all"),
        ("hr_head", "directory", "read", "all"),
    ]
    for area in AREAS:
        for action in ACTIONS:
            rows.append(("ceo", area, action, "all"))
    return list(dict.fromkeys(rows))


def _values(rows: list[tuple]) -> str:
    def lit(v: object) -> str:
        if v is None:
            return "NULL"
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, int):
            return str(v)
        return "'" + str(v) + "'"

    return ", ".join("(" + ", ".join(lit(v) for v in row) + ")" for row in rows)


STATEMENTS = [
    """CREATE TABLE job_roles (
        code text PRIMARY KEY,
        rank integer NOT NULL,
        single_holder boolean NOT NULL DEFAULT false,
        privileged boolean NOT NULL DEFAULT false,
        reports_to_role text REFERENCES job_roles (code),
        UNIQUE (code, single_holder)
    )""",
    """CREATE TABLE employees (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        name text NOT NULL,
        department_id uuid,
        manager_id uuid REFERENCES employees (id),
        employment_status text NOT NULL DEFAULT 'active'
            CHECK (employment_status IN ('active', 'on_leave', 'terminated')),
        CHECK (manager_id IS NULL OR manager_id <> id)
    )""",
    """CREATE TABLE employee_job_roles (
        employee_id uuid NOT NULL REFERENCES employees (id) ON DELETE CASCADE,
        job_role text NOT NULL,
        single_holder boolean NOT NULL DEFAULT false,
        -- false once the employee is terminated; the row stays as history
        active boolean NOT NULL DEFAULT true,
        PRIMARY KEY (employee_id, job_role),
        FOREIGN KEY (job_role, single_holder)
            REFERENCES job_roles (code, single_holder)
    )""",
    "CREATE UNIQUE INDEX uq_single_holder_role "
    "ON employee_job_roles (job_role) WHERE single_holder AND active",
    """CREATE TABLE role_permissions (
        job_role text NOT NULL REFERENCES job_roles (code),
        area text NOT NULL CHECK (area IN (
            'attendance', 'leave', 'salary', 'performance',
            'directory', 'policy', 'audit')),
        action text NOT NULL CHECK (action IN ('read', 'write', 'approve')),
        scope text NOT NULL CHECK (scope IN (
            'self', 'direct_reports', 'subtree', 'all')),
        PRIMARY KEY (job_role, area, action, scope)
    )""",
    """CREATE TABLE audit_events (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        actor_id uuid NOT NULL,
        actor_job_roles text[] NOT NULL,
        action text NOT NULL,
        area text NOT NULL,
        target_employee_id uuid,
        outcome text NOT NULL CHECK (outcome IN ('allowed', 'denied')),
        detail jsonb NOT NULL DEFAULT '{}'::jsonb,
        created_at timestamptz NOT NULL DEFAULT now()
    )""",
    # Fill single_holder from the lookup so callers cannot get it wrong.
    """CREATE FUNCTION set_single_holder() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        NEW.single_holder := coalesce(
            (SELECT single_holder FROM job_roles WHERE code = NEW.job_role),
            false);
        NEW.active := coalesce(
            (SELECT employment_status <> 'terminated'
             FROM employees WHERE id = NEW.employee_id),
            true);
        RETURN NEW;
    END $$""",
    "CREATE TRIGGER employee_job_roles_single_holder "
    "BEFORE INSERT ON employee_job_roles "
    "FOR EACH ROW EXECUTE FUNCTION set_single_holder()",
    # The ceo is seeded and cannot be changed through the app (OQ-05).
    """CREATE FUNCTION protect_ceo_role() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF OLD.job_role = 'ceo' THEN
            RAISE EXCEPTION 'the ceo role cannot be changed or removed'
                USING ERRCODE = 'check_violation';
        END IF;
        IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
        RETURN NEW;
    END $$""",
    "CREATE TRIGGER employee_job_roles_protect_ceo "
    "BEFORE DELETE OR UPDATE ON employee_job_roles "
    "FOR EACH ROW EXECUTE FUNCTION protect_ceo_role()",
    # Terminating an employee deactivates their roles (kept as history), so a
    # terminated holder no longer blocks a single-holder role.
    """CREATE FUNCTION sync_role_active() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        UPDATE employee_job_roles
        SET active = (NEW.employment_status <> 'terminated')
        WHERE employee_id = NEW.id;
        RETURN NEW;
    END $$""",
    "CREATE TRIGGER employees_sync_role_active "
    "AFTER UPDATE OF employment_status ON employees "
    "FOR EACH ROW WHEN ((OLD.employment_status = 'terminated') "
    "IS DISTINCT FROM (NEW.employment_status = 'terminated')) "
    "EXECUTE FUNCTION sync_role_active()",
    f"INSERT INTO job_roles (code, rank, single_holder, privileged) "
    f"SELECT code, rank, single_holder, privileged FROM (VALUES "
    f"{_values([r[:4] for r in JOB_ROLES])}) "
    f"AS v (code, rank, single_holder, privileged)",
    *[
        f"UPDATE job_roles SET reports_to_role = '{r[4]}' WHERE code = '{r[0]}'"
        for r in JOB_ROLES
        if r[4]
    ],
    f"INSERT INTO role_permissions (job_role, area, action, scope) VALUES "
    f"{_values(_permissions())}",
    f"INSERT INTO employees (id, name) VALUES ('{CEO_ID}', 'CEO')",
    f"INSERT INTO employee_job_roles (employee_id, job_role) "
    f"VALUES ('{CEO_ID}', 'ceo')",
    # ---- Row-level security helpers. They run as the table owner so the
    # policies can read the tables they protect without recursing.
    """CREATE FUNCTION app_actor() RETURNS uuid LANGUAGE sql STABLE AS $$
        SELECT nullif(current_setting('app.user_id', true), '')::uuid $$""",
    """CREATE FUNCTION app_scope_rank(p_area text, p_action text)
    RETURNS integer LANGUAGE sql STABLE SECURITY DEFINER AS $$
        SELECT coalesce(max(CASE p.scope
            WHEN 'self' THEN 1 WHEN 'direct_reports' THEN 2
            WHEN 'subtree' THEN 3 WHEN 'all' THEN 4 END), 0)
        FROM employee_job_roles r
        JOIN role_permissions p ON p.job_role = r.job_role
        WHERE r.employee_id = app_actor() AND r.active
          AND p.area = p_area AND p.action = p_action $$""",
    """CREATE FUNCTION app_scope_allows(p_area text, p_action text, p_target uuid)
    RETURNS boolean LANGUAGE plpgsql STABLE SECURITY DEFINER AS $$
    DECLARE
        v_actor uuid := app_actor();
        v_rank integer;
    BEGIN
        IF v_actor IS NULL THEN RETURN false; END IF;
        IF p_action = 'approve' AND p_target = v_actor THEN RETURN false; END IF;
        v_rank := app_scope_rank(p_area, p_action);
        IF v_rank = 0 THEN RETURN false; END IF;
        IF v_rank = 4 THEN RETURN true; END IF;
        IF p_target IS NULL THEN RETURN false; END IF;
        IF p_target = v_actor THEN RETURN true; END IF;
        IF v_rank = 2 THEN
            RETURN EXISTS (SELECT 1 FROM employees
                           WHERE id = p_target AND manager_id = v_actor);
        END IF;
        IF v_rank = 3 THEN
            RETURN EXISTS (
                WITH RECURSIVE sub AS (
                    SELECT id FROM employees WHERE manager_id = v_actor
                    UNION
                    SELECT e.id FROM employees e JOIN sub s ON e.manager_id = s.id
                )
                SELECT 1 FROM sub WHERE id = p_target);
        END IF;
        RETURN false;
    END $$""",
    """CREATE FUNCTION app_can_see_employee(p_target uuid)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER AS $$
        SELECT p_target = app_actor()
            OR app_scope_allows('directory', 'read', p_target)
            OR app_scope_allows('attendance', 'read', p_target)
            OR app_scope_allows('leave', 'read', p_target)
            OR app_scope_allows('salary', 'read', p_target)
            OR app_scope_allows('performance', 'read', p_target) $$""",
    """DO $$ BEGIN
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'hrms_app') THEN
            CREATE ROLE hrms_app NOLOGIN;
        END IF;
    END $$""",
    "GRANT hrms_app TO CURRENT_USER",
    """DO $$ BEGIN
        EXECUTE format('GRANT USAGE ON SCHEMA %I TO hrms_app', current_schema());
    END $$""",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON employees, employee_job_roles TO hrms_app",
    "GRANT SELECT ON job_roles, role_permissions TO hrms_app",
    "GRANT SELECT, INSERT ON audit_events TO hrms_app",
    "ALTER TABLE employees ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE employee_job_roles ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY employees_read ON employees FOR SELECT TO hrms_app "
    "USING (app_can_see_employee(id))",
    "CREATE POLICY employees_write ON employees FOR ALL TO hrms_app "
    "USING (app_scope_allows('directory', 'write', NULL)) "
    "WITH CHECK (app_scope_allows('directory', 'write', NULL))",
    "CREATE POLICY job_roles_read ON employee_job_roles FOR SELECT TO hrms_app "
    "USING (app_can_see_employee(employee_id))",
    "CREATE POLICY job_roles_write ON employee_job_roles FOR ALL TO hrms_app "
    "USING (app_scope_allows('directory', 'write', NULL)) "
    "WITH CHECK (app_scope_allows('directory', 'write', NULL))",
    "CREATE POLICY audit_read ON audit_events FOR SELECT TO hrms_app "
    "USING (app_scope_allows('audit', 'read', NULL))",
    "CREATE POLICY audit_insert ON audit_events FOR INSERT TO hrms_app "
    "WITH CHECK (actor_id = app_actor())",
]


def upgrade() -> None:
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for name in (
        "audit_events",
        "role_permissions",
        "employee_job_roles",
        "employees",
        "job_roles",
    ):
        op.execute(f"DROP TABLE IF EXISTS {name} CASCADE")
    for fn in (
        "app_can_see_employee(uuid)",
        "app_scope_allows(text, text, uuid)",
        "app_scope_rank(text, text)",
        "app_actor()",
        "protect_ceo_role()",
        "set_single_holder()",
        "sync_role_active()",
    ):
        op.execute(f"DROP FUNCTION IF EXISTS {fn}")
