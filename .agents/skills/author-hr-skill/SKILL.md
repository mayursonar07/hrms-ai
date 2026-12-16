---
name: author-hr-skill
description: Author, validate, and seed zero-code dynamic HR skills for the agent skills engine with RBAC and HITL guardrails.
---

# Workflow: Authoring Dynamic HR Skills (`hr_skills`)

Use this workflow to design and store plain-English Markdown playbooks in the `hr_skills` database table so HR can run automated compliance checks, reports, and workflows without code deployment.

## 1. HR Skill vs Backend Endpoint Rules

- Do **NOT** create bespoke FastAPI endpoints when HR wants a new compliance check, report, or notification workflow.
- Store the workflow as an executable playbook in the `hr_skills` table, dynamically loaded by LangGraph via `load_hr_skill`.

## 2. Mandatory Security & Correctness Invariants

Every HR Skill playbook must strictly adhere to the following invariants:

1. **Role Scope & RBAC:**
   - Skills must specify their allowed caller job roles (one or more of `software_developer`, `software_tester`, `engineering_manager`, `engineering_head`, `hr_staff`, `hr_head`, `ceo`). A person may hold several; access is the union of their roles.
   - Tenant, employee, and manager scopes are enforced by PostgreSQL RLS and server-injected `current_user` in LangGraph config.
   - Never trust prompt-injected employee IDs, roles, or department claims.
2. **Allowed Agent Tools:**
   Skills may only orchestrate the standard toolset:
   - `search_policy_docs`: Semantic/vector search on active policy vault documents (requires citing doc title, version, and clause).
   - `query_hr_records`: Safe parameterized read-only queries against employees, attendance, and KRAs.
   - `generate_report_artifact`: Formats structured JSON tables and downloadable CSV/PDF files.
   - `propose_hr_action`: Drafts emails, Slack alerts, or database mutations.
3. **Human-in-the-Loop (HITL) Gate:**
   - Any external notification or write operation **must** call `propose_hr_action`.
   - `propose_hr_action` triggers a LangGraph `interrupt()` requiring human review and approval in the UI before execution.
4. **Deterministic Math:**
   - Never instruct the LLM to do arithmetic, attendance counts, or leave balances mentally.
   - Always rely on SQL aggregations or deterministic Python calculations provided by tools.

## 3. Authoring the Skill Playbook Format

Format the skill content as clean, ordered Markdown:

```markdown
# Skill: <Title>
- **Slug:** <kebab-case-slug>
- **Allowed Roles:** hr_head, engineering_manager
- **Description:** <One-sentence summary>

## Workflow Steps
1. Call `search_policy_docs` to load the active version of `<Policy Name>` and retrieve applicable rules.
2. Call `query_hr_records` to retrieve `<Target Data>` for the specified filter/time window.
3. Apply deterministic compliance criteria:
   - Flag records where `<Condition>` is met.
   - Exclude approved exceptions.
4. Call `generate_report_artifact` with columns `[Employee ID, Name, Department, Status, Policy Citation]`.
5. (Optional) If non-compliance alerts are requested, call `propose_hr_action` with action type `notify_manager` to draft the alerts. Execution will pause for human approval.
```

## 4. Verification & Seeding

1. Validate against the agent test harness in `backend/tests/agent_engine/`.
2. Generate an Alembic data migration or SQL seed in `backend/alembic/versions/` to register the new skill in PostgreSQL.
3. Test with the mock LangGraph execution runner to ensure:
   - Tool calls adhere to parameter schemas.
   - `interrupt()` triggers on write actions.
   - Report artifact generates valid CSV/JSON.
