# Agentic HRMS — Complete Architecture & Spec-Driven Agentic SDLC Blueprint

> **Purpose:** This document captures the complete architectural decisions, tech stack, security model, and Spec-Driven Agentic SDLC workflow for building an internal, self-extensible HRMS application. Place this file in your repository root and instruct your IDE coding agent (Claude Code, Cursor, Windsurf) to bootstrap the project structure, specs, skills, and enforcement gates from it.

---

## 1. Executive Summary & Core Philosophy

### 1.1 The Goal
Build an internal **Human Resource Management System (HRMS)** that manages core company operations—**Employee Directory & Org Hierarchy, Time & Attendance Logs, Versioned Policy Documents, KRAs & Performance Sheets, and Audit Logs**—while embedding a **custom multi-tenant AI Agent** that enables HR to add new compliance checks, reports, and workflows **without developer code changes**.

### 1.2 Why Custom Embedded Agent Framework > Standalone Agent Harnesses
We explicitly evaluated standalone personal/operator agent runtimes (**Hermes Agent**, **OpenClaw**) versus embedded developer frameworks (**LangGraph**, **Mastra**, **Pydantic AI**):
- **Why we rejected standalone harnesses (Hermes / OpenClaw):** They are designed as single-operator harnesses ("one gateway = one trust boundary") with shared local memory files (`memory.md`), global skill directories, and host-level shell/file tools. Scaling them across 100+ employees with distinct roles (`employee`, `manager`, `hr_admin`) risks cross-session memory leaks, prompt-injected privilege escalation, and brittle proxy hacks.
- **Why we chose an embedded framework (FastAPI + LangGraph):**
  1. **True Multi-Tenant RBAC:** Every agent request executes inside FastAPI's verified JWT authentication context (`user_id`, `role`, `department_id`) enforced down to PostgreSQL Row-Level Security (RLS).
  2. **Deterministic Human-in-the-Loop (HITL):** LangGraph's native `interrupt()` and `langgraph-checkpoint-postgres` persist state to PostgreSQL and pause execution until an HR Admin or Manager clicks "Approve" in the web UI.
  3. **Structured UI & Auditability:** Returns validated JSON schemas (for sortable compliance tables, charts, and CSV exports) alongside step-by-step execution traces.
  4. **Zero-Code Extensibility via Dynamic Skills (`hr_skills`):** Replicates the best feature of Hermes/OpenClaw—plain-English `SKILL.md` workflows—by storing HR-authored Markdown workflows in PostgreSQL and loading them dynamically at runtime via a tool.

---

## 2. Chosen Tech Stack (Option 2: Python Enterprise Stack)

| Layer | Technology | Role & Justification |
| :--- | :--- | :--- |
| **Backend API** | **FastAPI (Python 3.12+)** | High-performance async REST/SSE API with strict Pydantic v2 validation and OpenAPI generation. |
| **Agent Orchestration** | **LangGraph + `langgraph-checkpoint-postgres`** | Stateful, cyclic agent graphs with durable PostgreSQL checkpoints, retries, and human-in-the-loop `interrupt()` gates. |
| **LLM Routing** | **OpenRouter** (via OpenAI-compatible client) | Routes simple policy FAQs to fast, low-cost models and multi-table compliance audits to frontier reasoning models. |
| **Database & Vector Store** | **PostgreSQL 16+ with `pgvector`** | Single ACID database holding relational HR tables, vector embeddings for PDF policies, LangGraph checkpoints, and `hr_skills`. |
| **ORM & Migrations** | **SQLAlchemy 2.0 (async) + Alembic** | Type-safe database models and deterministic, version-controlled schema migrations. |
| **Document & Data Processing** | **PyMuPDF / Docling + Pandas** | Reliable extraction of uploaded HR policy PDFs into chunks and generation of downloadable CSV/Excel compliance reports. |
| **Frontend Portal** | **React + TypeScript + Vite + Tailwind CSS + shadcn/ui** | Clean web portal featuring role-based login, interactive chat UI, structured compliance tables, CSV downloads, and HR Skill Editor. |
| **Testing & Quality** | **Pytest + Ruff + TypeScript (`tsc`)** | Automated unit, integration, and RBAC security tests run against a dedicated Docker PostgreSQL test database. |
| **Deployment** | **Single VPS + Docker Compose** | Containerized services (`postgres`, `backend`, `frontend`, reverse proxy) with internal services bound to localhost/private network. |

---

## 3. Core HRMS Functional Architecture

### 3.1 The 5 Core Deterministic Modules
Keep HR data strictly deterministic and relational; never let the LLM invent schema or bypass validation:
1. **`auth-rbac` (Employee Directory & Org Hierarchy):** Users, credentials/JWT auth, roles (`employee`, `manager`, `hr_admin`), departments, reporting manager IDs, and employment status.
2. **`time-logs` (Time & Attendance Tracking):** Daily check-in/check-out timestamps, work mode (`office`, `remote`, `field`), shift schedules, leave balances, and manager approval states.
3. **`policy-vault` (Versioned Policy & Document Vault):** Uploaded HR policy documents (PDF/Markdown) with effective dates, version status (`active`, `archived`), object storage paths, and `pgvector` chunk embeddings for semantic + citation search.
4. **`kras-performance` (KRAs & Performance Sheets):** Structured quarterly/annual Key Result Areas, KPIs, target metrics, self-assessments, and manager ratings linked per employee.
5. **`audit-logs` (Immutable Audit & Action Trail):** Records every sensitive read, report generation, approval click, and data mutation performed by humans or the LangGraph agent.

### 3.2 The Agentic Layer (`agent-skills-engine`)
Instead of writing custom Python endpoints every time HR wants a new report or policy check:
1. **General-Purpose, Role-Scoped Tools:**
   - `query_hr_records`: Executes safe, parameterized, read-only queries against Employees, Time Logs, and KRAs scoped to `current_user`.
   - `search_policy_docs`: Performs hybrid/vector search on active documents in `policy-vault` and returns exact policy titles, versions, and clause excerpts.
   - `load_hr_skill`: Fetches plain-English workflow instructions from the `hr_skills` database table.
   - `generate_report_artifact`: Formats output into structured JSON tables and downloadable CSV/PDF files.
   - `propose_hr_action`: Drafts emails, Slack/Teams alerts, or record updates, **always triggering a LangGraph `interrupt()`** requiring human approval before execution.
2. **Dynamic HR Skills (`hr_skills` Table):**
   - HR Admins create/edit plain-English Markdown playbooks through a simple UI form (no code deployment).
   - *Example (`Hybrid Policy Compliance Check`):*
     > "1. Load the active 2026 Hybrid Work Policy via `search_policy_docs`. 2. Query `time-logs` for the past 30 days across active employees. 3. Flag employees with fewer than 3 `office` days per week who lack an approved leave/exception. 4. Group non-compliant employees by department and output a structured table + downloadable CSV."

### 3.3 Non-Negotiable Security Guardrails
1. **Zero Prompt-Based Trust:** Never pass `user_id` or `role` via prompt text. Inject verified JWT identity via FastAPI dependency injection into LangGraph's `config["configurable"]["current_user"]`.
2. **PostgreSQL Row-Level Security (RLS) + Tool Scoping:** Enforce `WHERE employee_id = current_user.id` (for `employee`), `WHERE manager_id = current_user.id` (for `manager`), and full read access (only for `hr_admin`) at the database/tool layer so prompt injection cannot leak data.
3. **Human-in-the-Loop (HITL) Write Gates:** Read queries and report generation run autonomously; any external notification or database mutation pauses at a LangGraph checkpoint until approved by an authorized user in the UI.
4. **Deterministic Math:** All attendance counts, leave balances, and KRA scores are computed via SQL aggregations or verified Python functions—never LLM mental math.

---

## 4. Spec-Driven Agentic SDLC Architecture

To ensure **coding agents stay on track**, **new developers onboard in minutes without hunting through scattered docs**, and **your manual review effort stays minimal**, specs act as executable contracts enforced by IDE rules and Git/CI gates.

### 4.1 Repository Structure

```text
hrms-agentic/
├── AGENTS.md                        # Root instructions & hard pre-flight gates for all IDE agents
├── CLAUDE.md -> AGENTS.md           # Symlink so Claude Code & other tools share one rulebook
├── docker-compose.yml               # PostgreSQL (pgvector), FastAPI backend, React frontend
├── .agents/
│   └── skills/
│       ├── ingest-notes/
│       │   └── SKILL.md             # Parses Teams transcripts/notes -> specs & OPEN_QUESTIONS.md
│       └── implement-spec/
│           └── SKILL.md             # Enforces pre-flight checks, dependency mapping & test gates
├── scripts/
│   └── spec_gate.py                 # Automated CI / pre-commit guard blocking out-of-spec changes
├── discussions/                     # Raw Teams meeting transcripts, HR notes, brain-dumps
│   └── processed/                   # Archived transcripts after extraction & user approval
├── specs/
│   ├── SPEC.md                      # Global system architecture, invariants, roles & module map
│   ├── OPEN_QUESTIONS.md            # Global unresolved decisions (hard blocker before coding)
│   └── modules/
│       ├── auth-rbac/
│       │   └── spec.md              # Single module spec with decision-level r1, r2 history
│       ├── time-logs/
│       │   └── spec.md
│       ├── policy-vault/
│       │   └── spec.md
│       ├── kras-performance/
│       │   └── spec.md
│       └── agent-skills-engine/
│           └── spec.md
├── backend/
│   ├── app/
│   │   ├── core/                    # Config, DB session, JWT security, RLS helpers
│   │   ├── modules/                 # auth_rbac, time_logs, policy_vault, kras, agent_engine
│   │   └── main.py
│   ├── alembic/
│   └── tests/                       # Pytest unit, integration, and RBAC security tests
└── frontend/
    └── src/
        └── features/                # auth, chat, compliance-reports, hr-skills, time-logs, kras
```

### 4.2 Single Module `spec.md` with Decision-Level Revisions (`r1`, `r2`, ...)
Instead of creating separate `v001.md` / `v002.md` files that clutter the repo, each module maintains **one `spec.md`**. Every business or technical rule gets a Decision ID (`D-01`, `D-02`, ...), and changes append a new revision (`r1` → `r2`) under that decision while preserving superseded revisions for full auditability. Always keep all language written into `spec.md` files (contracts, reasons, and acceptance criteria) simple, clear, and developer friendly:

```markdown
# Module: time-logs
- **Status:** Active
- **Depends On:** `auth-rbac` (D-01, D-02), `policy-vault` (D-01)
- **Owned Paths:** `backend/app/modules/time_logs/`, `backend/tests/time_logs/`, `frontend/src/features/time-logs/`

## Decisions & Revisions

### D-01: Daily Time Logging Granularity
- **r1 (2026-12-04) [Superseded]:** Employees log total hours per day as a single decimal entry.
- **r2 (2026-12-10) [Active]:** Employees log check-in/check-out timestamps plus `work_mode` (`office`, `remote`, `field`) so hybrid-work compliance policies can audit office days.
  - *Reason:* Required by HR 2026 Hybrid Policy audit workflow.
  - *Acceptance Criteria:* `POST /api/time-logs` rejects payloads missing `work_mode`; `pytest backend/tests/time_logs/test_d01_r2.py` passes.

### D-02: Manager Approval & Edit Window
- **r1 (2026-12-04) [Active]:** Managers approve/reject logs for direct reports only; employees cannot edit logs older than 7 days without `hr_admin` override.
  - *Acceptance Criteria:* `pytest backend/tests/time_logs/test_d02_r1.py` passes.
```

### 4.3 Global `specs/OPEN_QUESTIONS.md` (Pre-Implementation Blocker)
Any unresolved product/architectural ambiguity—whether captured during a Teams meeting or discovered while mapping dependencies against `main`—is logged in `specs/OPEN_QUESTIONS.md`:

```markdown
# Global Open Questions & Pending Decisions

## Blocking (Must be resolved before implementing affected module)
- **[OQ-01] | Modules:** `time-logs`, `policy-vault` | **Owner:** HR / Product
  - **Question:** For hybrid compliance, does an approved half-day leave count as an office day or get excluded from the weekly denominator?
  - **Blocks:** `time-logs` (D-01), `agent-skills-engine` (hybrid compliance skill)

## Non-Blocking (Safe to proceed with documented default)
- **[OQ-02] | Modules:** `kras-performance` | **Owner:** HR
  - **Question:** Should KRA cycles support custom quarterly dates per department or strictly calendar quarters?
  - **Default Assumption:** Calendar quarters (Q1–Q4); revisable in `r2`.
```

### 4.4 Runtime Dependency Mapping & Out-of-Spec Blocking Rules
1. **Pre-Flight Open-Question Gate:** Before implementing any module, the agent scans `specs/OPEN_QUESTIONS.md` for `Blocking` items affecting the target module or its `Depends On` modules. If found, the agent **halts**, asks the user to resolve the question, promotes the answer into the module's `spec.md` (`D-XX / r1`), and only then begins coding.
2. **Branch vs. `main` Dependency Check:** During implementation on a feature branch, the agent inspects diffs against `main` (imports, SQLAlchemy models, Alembic migrations, shared auth/RLS helpers, LangGraph state/tools). If a feature requires an un-specced change or missing contract in another module on `main`, the agent **halts implementation**, surfaces a **Dependency Spec Packet** (exact dependency on `main`, why it is required, and a proposed `D-XX / r1` or `r2` revision), and waits for user approval.
3. **Out-of-Spec Scope Guard (`scripts/spec_gate.py`):** Every branch/PR references a target module and Decision ID (`D-XX rY`). `spec_gate.py` verifies that modified files stay within the module's `Owned Paths` (plus approved dependencies) and blocks un-specced endpoints, tables, or forced features until the spec revision is updated first.
4. **Bug & Feature Lifecycle:**
   - **New Feature:** Draft `D-XX (r1)` or `r2` in `specs/modules/<module>/spec.md` using simple and developer-friendly language → approve → write tests + code → pass `pytest` + `spec_gate.py`.
   - **Bug Fix:** Write a failing regression test first → add/clarify edge case as `r2` in `spec.md` in simple and developer-friendly language if behavior was ambiguous → fix code until regression + full test suite pass.

---

## 5. Ready-to-Use IDE Bootstrap Files

Instruct your IDE agent to create the following core governance files first.

### 5.1 Root `AGENTS.md`

```markdown
# Project: Agentic HRMS — Engineering & Spec Governance

## 1. Tech Stack & Invariants
- **Backend:** FastAPI (Python 3.12+), SQLAlchemy 2.0 (async), Alembic, Pytest, Ruff.
- **Agent Engine:** LangGraph + `langgraph-checkpoint-postgres` + OpenRouter.
- **Database:** PostgreSQL 16+ with `pgvector` extension and Row-Level Security (RLS).
- **Frontend:** React + TypeScript + Vite + Tailwind CSS + shadcn/ui.
- **Security Invariant:** User identity (`user_id`, `role`, `department_id`) comes ONLY from verified JWT tokens injected into LangGraph `config["configurable"]["current_user"]`. Never trust roles stated in prompts.
- **Dynamic Extensibility:** HR business rules/compliance checks live as Markdown in the `hr_skills` table—never hardcoded as custom Python routes.
- **Language Invariant:** Keep all language written into `spec.md` files (contracts, reasons, acceptance criteria) and the `dashboard.html` roadmap simple and developer friendly.

## 2. Mandatory Pre-Flight Gates (Before Writing Code)
1. **Read Active Contracts:** Always read `specs/SPEC.md`, `specs/OPEN_QUESTIONS.md`, and `specs/modules/<target-module>/spec.md` (plus any modules in `Depends On`). Implement ONLY `[Active]` (`r1`/`r2`) revisions; never implement `[Superseded]` revisions.
2. **Open Questions Gate:** If `specs/OPEN_QUESTIONS.md` contains ANY `Blocking` question tagged with the target module or its dependencies, **STOP IMMEDIATELY**. List the blocking `OQ-ID`s for the user, resolve them into `spec.md`, and remove them from `OPEN_QUESTIONS.md` before coding.
3. **Dependency & `main` Diff Gate:** Compare working changes against `main`. If implementing the feature requires modifying or relying on un-specced behavior in another module on `main`, **STOP**, present a Dependency Spec Proposal (`D-XX r1/r2`) for that dependency, and wait for user approval.
4. **Out-of-Spec Guard:** Do not modify files outside the target module's `Owned Paths` or add unrequested features. If scope must change, propose a spec revision (`r2`) first.

## 3. Definition of Done
A task is complete ONLY when:
1. Active spec acceptance criteria have matching unit/integration/RBAC tests.
2. `pytest` and `ruff check .` pass in `backend/`.
3. `npm run build` / `tsc --noEmit` passes in `frontend/`.
4. `python scripts/spec_gate.py` passes with zero scope or open-question violations.
```

### 5.2 Transcript Ingestion Skill (`.agents/skills/ingest-notes/SKILL.md`)

```markdown
---
name: ingest-notes
description: Extract architectural decisions, module spec revisions (r1/r2), and open questions from raw Teams meeting transcripts or discussion notes in discussions/.
---

# Workflow: Transcript & Notes Ingestion

When invoked on a file in `discussions/`:
1. Read `specs/SPEC.md`, `specs/OPEN_QUESTIONS.md`, and all `specs/modules/*/spec.md` files so you do not duplicate or contradict existing rules.
2. Parse the transcript/notes and classify extracted points into:
   - **Global Invariants** (`specs/SPEC.md`)
   - **Module Decisions** (`specs/modules/<module>/spec.md`):
     - If new, assign the next `D-XX` ID at `r1` marked `[Active]`, using simple and developer-friendly language.
     - If modifying an existing decision, keep prior revision marked `[Superseded]` and append `r2` marked `[Active]` with `Reason:` and `Acceptance Criteria:`, written in simple, developer-friendly language.
   - **Open Questions** (`specs/OPEN_QUESTIONS.md`): Any unresolved edge case, conflicting requirement, or missing policy rule. Mark `Blocking` if coding cannot safely proceed without an answer; otherwise `Non-Blocking` with a clear `Default Assumption`.
   - **Resolved Open Questions**: Any existing `OQ-XX` answered in the notes (promote to the target module `spec.md` and remove from `OPEN_QUESTIONS.md`).
3. **STOP and present a concise summary table** of all proposed additions/revisions grouped by target file. Do NOT modify `specs/` until the user explicitly approves or edits the proposals.
4. Upon approval, write the updates to `specs/` (ensuring all language in `spec.md` is simple and developer friendly) and move the processed transcript to `discussions/processed/`.
```

### 5.3 Spec-Driven Implementation Skill (`.agents/skills/implement-spec/SKILL.md`)

```markdown
---
name: implement-spec
description: Implement a module decision (D-XX) from specs/modules/<module>/spec.md with pre-flight open-question checks, main-branch dependency mapping, and automated test verification.
---

# Workflow: Spec-Driven Module Implementation

When asked to implement a module or decision (`D-XX`):
1. **Load Specs:** Read `specs/SPEC.md`, `specs/OPEN_QUESTIONS.md`, and `specs/modules/<module>/spec.md`.
2. **Verify Zero Blockers:** Check `specs/OPEN_QUESTIONS.md` for `Blocking` entries referencing `<module>` or any module in its `Depends On` header. If any exist, HALT and ask the user to resolve them first.
3. **Map Dependencies Against `main`:** Inspect `main` for interfaces, DB tables, and auth helpers listed in `Depends On`. If a required contract is missing or outdated on `main`, HALT and output a Dependency Spec Proposal for user approval.
4. **Plan & Test First:** Output a concise implementation plan mapping `[Active]` decision revisions (`r1`/`r2`) to database migrations, FastAPI routes, LangGraph tools/nodes, frontend components, and Pytest RBAC/acceptance tests. If appending or revising contracts in `spec.md`, keep all language simple and developer friendly.
5. **Build & Verify:** Implement strictly within `Owned Paths`. Run `pytest`, `ruff check .`, frontend typecheck, and `python scripts/spec_gate.py`. Fix all errors before reporting completion.
```

---

## 6. Phased Execution Roadmap (Step-by-Step in Your IDE)

1. **Step 1 — Initialize Governance & Scaffolding:**
   - Open your IDE in an empty `hrms-agentic/` folder.
   - Save this file as `AGENTIC_HRMS_BLUEPRINT.md` and prompt your agent:
     > *"Read `AGENTIC_HRMS_BLUEPRINT.md`. Create the full directory structure, `AGENTS.md`, `CLAUDE.md` symlink, `.agents/skills/ingest-notes/SKILL.md`, `.agents/skills/implement-spec/SKILL.md`, initial `specs/SPEC.md`, `specs/OPEN_QUESTIONS.md`, the 5 initial module `spec.md` files, `scripts/spec_gate.py`, and `docker-compose.yml`."*
2. **Step 2 — Ingest Your First HR Meeting / Notes:**
   - Drop your HR kickoff notes or Teams transcript into `discussions/hr-kickoff.txt`.
   - Run `/ingest-notes discussions/hr-kickoff.txt`, review the proposed `D-XX` decisions and `OQ-XX` blockers, and approve.
3. **Step 3 — Build Vertical Slice 1 (`auth-rbac`):**
   - Resolve any blocking `OQ-XX` items for `auth-rbac`.
   - Run `/implement-spec auth-rbac` to build PostgreSQL + `pgvector`, user/role tables, RLS policies, JWT auth, and Pytest RBAC isolation tests.
4. **Step 4 — Build Vertical Slices 2 & 3 (`policy-vault`, `time-logs`, `kras-performance`):**
   - Implement each module using `/implement-spec`, letting the dependency gate catch any cross-module contracts automatically.
5. **Step 5 — Build Vertical Slice 4 (`agent-skills-engine` + Chat & Skill UI):**
   - Implement the LangGraph agent (`query_hr_records`, `search_policy_docs`, `load_hr_skill`, `generate_report_artifact`, `propose_hr_action` with `interrupt()`), the `hr_skills` table + Admin Skill Editor UI, and the role-scoped chat portal.