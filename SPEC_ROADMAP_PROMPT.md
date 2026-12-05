# Reusable Spec-Driven Implementation Roadmap & Governance Prompt

> **Purpose:** Use this prompt in any spec-driven software project to set up an automated implementation roadmap, dependency graph (DAG), verification of merged-to-main tasks, and PR spec governance.

---

## 📋 The Combined Master Prompt

Copy and paste the prompt below into your AI coding assistant (Copilot, Claude Code, Cursor, etc.):

```markdown
I want to establish a holistic view and governance system for implementing our project specs with multiple team members working in parallel. 

Here are the requirements:

### 1. Spec & Task Hierarchy Visualization (Dashboard & DAG)
- Provide a single pane of glass / holistic view showing all topics/decisions to be implemented.
- Model the dependency graph (DAG) showing which tasks are strictly sequential vs. which can be picked up in parallel right now ("Ready to Start" swimlane).
- Clearly highlight blocked tasks (e.g., blocked by open questions or waiting on upstream prerequisites).
- Ensure all dashboard titles, descriptions, tooltips, and status summaries use simple, clear, and developer-friendly language.

### 2. Decoupled Template Architecture (Zero Brittle HTML Generation)
- Do NOT generate HTML layouts from scratch via Python string concatenation or ad-hoc HTML writers.
- Keep layout and styling strictly separated in a human-editable, clean HTML/CSS/JS template (e.g. in `scripts/templates/dashboard.template.html`).
- The Python generator script must only extract data, evaluate git/test state, resolve dependencies/blockers into a clean JSON structure, and inject that JSON into a single placeholder tag inside the template (`__ROADMAP_DATA_JSON__`).
- The generated output (e.g., `specs/dashboard.html`) must be 100% self-contained, working offline when double-clicked (`file:///...`) or when hosted statically (e.g., GitHub Pages). All presentation text in the template and generated dashboard must remain simple and developer friendly.

### 3. Automated Proof of "Implemented and Merged to Main"
- Do not rely on manual status updates or checkmarks that drift over time.
- Use deterministic proof of implementation (Option A):
  - A decision/task is only marked "Verified on Main" if its dedicated acceptance test files (following a predictable naming convention like `test_d<ID>_r<REV>*.py`) exist in git on `main` and pass.
  - If generated on a local branch or dirty worktree, the dashboard must clearly indicate that completion is unverified / pending mainline merge.
  - Show git metadata when verified (commit hash, author, date).

### 4. Spec Governance & PR Enforcement
- Whenever there is a spec change before or during implementation, the spec revision or update must be mandatory.
- Write all additions and revisions to `spec.md` files (contracts, reasons, and acceptance criteria) in simple, direct, and developer-friendly language.
- Allow either:
  1. A separate spec-only PR merged before code implementation, OR
  2. A spec revision made alongside code implementation in the same PR/commit.
- Provide a PR template requiring explicit declaration of the target contract (e.g. `Spec-Decision: <module>:<decision-id>`).
- Enforce via automated CI spec gate:
  - Validates that the referenced decision has an active revision and acceptance criteria.
  - Verifies that no unresolved blocking open questions affect the module or its dependencies.
  - Enforces scope bounds: only files in the module's owned paths (and approved shared paths) may be touched.
  - If implementation files changed, verifies that matching decision/revision acceptance tests are included in the PR.
- Add GitHub Actions workflows:
  - PR workflow: runs tests, lint, and spec gate validation.
  - Mainline workflow: runs tests on push to `main` and publishes/uploads the refreshed HTML dashboard.
```

---

## 🛠 What This Sets Up

When an AI agent runs this prompt in a repository, it generates:

1. **`scripts/generate_roadmap.py`**: Pure data extractor that parses specs, calculates the dependency DAG, inspects git history & tests, and outputs pure JSON.
2. **`scripts/templates/dashboard.template.html`**: The UI template with search, status filters, interactive SVG dependency graph, and parallel work list.
3. **`scripts/spec_gate.py`**: The scope and spec contract gate for CI.
4. **`.github/pull_request_template.md`**: Enforces `Spec-Decision: <module>:<D-ID>` metadata in PRs.
5. **`.github/workflows/`**:
   - `spec-governance.yml`: Validates PRs against spec contracts.
   - `spec-roadmap.yml`: Runs tests on `main` and publishes updated dashboard artifacts.
