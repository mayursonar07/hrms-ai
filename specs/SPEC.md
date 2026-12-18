# Agentic HRMS — Global System Spec

## Purpose

Build an internal HRMS for employee and organization data, attendance,
versioned policy documents, performance, and auditable HR operations. An
embedded agent may help authorized users search and report on HR data and run
HR-authored workflows, without becoming an authority for data access or
business calculations.

## Architecture

- FastAPI provides the authenticated API and server-side agent entry points.
- PostgreSQL 16+ with `pgvector` is the authoritative store for relational HR
  data, policy chunks, agent checkpoints, and dynamic HR skills.
- SQLAlchemy 2 async models and Alembic migrations manage relational schema.
- LangGraph owns stateful agent orchestration and PostgreSQL checkpoints.
- React and TypeScript provide the role-aware HR portal.
- Docker Compose is the local multi-service development environment.

## Global security and correctness invariants

1. Authentication is verified server-side. Never accept `user_id`, role, or
   department identity from user prompts or untrusted request fields.
2. Enforce role and tenant/employee scope at the database and tool layers;
   PostgreSQL RLS supplements, but does not replace, application checks.
3. Employees access their own permitted records; managers access only
   authorized direct-report records; HR administrators receive only the
   explicitly authorized HR scope.
4. Agent reads use validated, parameterized, read-only operations. The model
   cannot construct arbitrary SQL or bypass domain authorization.
5. Any mutation or external notification proposed by an agent pauses for
   human approval by an authorized user before execution.
6. Attendance totals, leave balances, and performance scores are computed
   deterministically in application code or SQL.
7. Sensitive reads, generated reports, approvals, and mutations are auditable.
8. Policy search cites the active document title, version, and source clause.

## Modules and dependencies

| Module | Responsibility | Depends on |
|---|---|---|
| `platform-foundation` | Shared configuration, database connection, migrations, health checks, and local/test database environment | — |
| `frontend-foundation` | Shared React portal shell, routing, capability-driven auth context, typed API client, and frontend test conventions | — |
| `auth-rbac` | Identity, job roles (a person can hold several), permissions, departments, employee directory, reporting lines, audit trail | `platform-foundation` |
| `time-logs` | Attendance entries, work mode, approval and leave state | `auth-rbac`, `policy-vault` |
| `policy-vault` | Versioned policy documents and semantic/citation search | `auth-rbac` |
| `kras-performance` | KRA cycles, KPIs, self-assessments, and manager ratings | `auth-rbac` |
| `agent-skills-engine` | Scoped tools, dynamic HR skills, reports, and approval workflows | `auth-rbac`, `time-logs`, `policy-vault`, `kras-performance` |
| `spec-roadmap` | Spec implementation dependency view, evidence tracking, and scope gates | — |

Detailed behavior and acceptance criteria are owned by each module's
`spec.md`. Always keep all language written into `spec.md` files (contracts,
reasons, and acceptance criteria) and rendered in the `dashboard.html` roadmap
simple and developer friendly. Do not infer missing product behavior from the
architecture alone; record ambiguity in `specs/OPEN_QUESTIONS.md`.
