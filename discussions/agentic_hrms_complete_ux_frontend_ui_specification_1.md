# Agentic HRMS — Complete UX & Frontend UI Specification

> **Review note (2026-12-19):** This is an illustrative design, not an
> authorization or implementation contract. `employee`, `manager`, `hr_admin`,
> and `sys_admin` below are journey personas, not application roles. Every
> person is an employee and may hold multiple job roles. Navigation, data,
> and actions must use server-returned capabilities and server enforcement;
> no persona, including system administration, grants permissions. Examples
> and code below that use `actor.role` for access are not valid implementation
> guidance. Skill authoring, bulk approval, audit controls, and emergency
> switches remain subject to the open questions in
> [OPEN_QUESTIONS.md](../specs/OPEN_QUESTIONS.md). See the corrected test
> mapping in section 6.1; the code samples in section 6.2 are historical and
> must not be copied as acceptance tests.

## 1. Product Vision & Core UX Principles

This specification defines the user experience, frontend layout, React component architecture, and acceptance test plan for **Agentic HRMS**, covering standard HR capabilities (`auth-rbac`, `time-logs`, `policy-vault`, `kras-performance`) paired with a governed AI layer (`agent-skills-engine`).

### Core Experience Principles

1. **Outcome-First Workspaces Over Filing Cabinets:** Instead of forcing users through deep sidebar menus, each role lands on a focused workspace showing only what needs attention today (exceptions, deadlines, pending approvals).
2. **Normal Buttons for Routine Work (No Forced AI):** Routine, predictable tasks—checking leave balances, clocking in, submitting PTO, viewing policies, or exporting logs—remain fast, deterministic button-and-form interactions.
3. **AI as an On-Demand Assistant, Not a Boss:** The AI agent is triggered when there is cognitive friction: summarizing long policies with citations, spotting attendance anomalies, drafting KRA check-in notes, checking policy drafts for gaps, or generating structured reports.
4. **Human-in-the-Loop (HITL) Approval Invariant:** The AI agent prepares drafts, evidence, and proposed changes, **but never executes real HR record mutations, notifications, or policy publications autonomously**. Every impactful action pauses until an authorized human clicks **Approve** or **Reject**.
5. **Visible Scope & Auditability:** Every AI surface explicitly displays its server-verified access boundary (e.g., *"Scope: Your 8 direct reports only"*), source document citations, and an Audit ID.

---

## 2. Global 3-Part Application Shell (`frontend-foundation`)

Every screen in the application shares a consistent, calm, 3-part layout:

```text
+---------------------------------------------------------------------------------------------------+
| Top Bar: [HRMS Logo] | [ Global Search / Ask AI (Cmd+K) ]          | [Role Badge] | [Alerts]      |
+-------------------+-------------------------------------------------------+-----------------------+
|                   |                                                       |                       |
| Left Sidebar      | Main Workspace                                        | Slide-Over Right      |
| (Role-Filtered)   | - Priority Action Cards / Queues                      | Drawer (On Demand)    |
| - Home            | - Snapshot Metrics                                    | - Cited Policy Q&A    |
| - Time & Leave    | - Clean Tables & Deterministic Forms                  | - AI Summaries & Diffs|
| - Policies        |                                                       | - Skill Builder Cards |
| - KRA / Reviews   |                                                       | - HITL Approval Gates |
| - My Team / Studio|                                                       | - Audit Inspector     |
| - Admin / Audit   |                                                       |                       |
+-------------------+-------------------------------------------------------+-----------------------+
```

### Reusable Agentic UI Primitives

* **Scoped Context Pill:** Displays the current actor's server-derived role (never spoofable via prompt input) and active data boundary.
* **Inline Skill Chips:** Contextual action triggers inside cards and tables (e.g., `[Draft Notes with AI]`, `[Check Gaps]`) that invoke bounded skills with pre-validated context.
* **HITL Approval / Diff Card:** Renders inside the right drawer *before* any write operation—showing target records, proposed changes, policy checks, and `Edit` / `Approve` / `Reject` buttons.
* **Citation & Audit Chips:** Clickable references linking policy answers to exact clauses (`Leave Policy v3.2 §4.2`) and linking completed actions to immutable audit records (`AUD-9039`).

---

## 3. Role-by-Role User Journeys & Screen Wireframes

### 3.1 Employee — Self-Service Home + Policy Ask

#### User Journey

1. **Land on Home:** Sees today's snapshot (leave balance, attendance status, upcoming KRA check-in) and active action cards.
2. **Routine Action (No AI):** Clicks **Clock In**, **Request Leave**, **Withdraw**, or **Start Check-In** using standard deterministic forms.
3. **Policy Ask (AI Assist):** Types a question in the top `Cmd+K` bar or clicks a suggested question chip.
4. **Grounded Result:** The right drawer opens with a concise answer, an exact policy section citation chip, an optional next-step preview (e.g., **Draft Leave Plan**), or an **Ask HR** fallback if no active policy covers the question.

#### Wireframe

```text
+---------------------------------------------------------------------------------------------------+
| [HRMS]   [ Ask a policy or check my balance... (Cmd+K) ]          [Role: Employee]  [Bell (1)]   |
+-------------------+-------------------------------------------------------+-----------------------+
|                   |  GOOD MORNING, AARAV                                  |  RIGHT DRAWER (Open)  |
|  Home (Active)    |  Today's Snapshot                                     |  Policy Ask           |
|  Time & Leave     |  +-----------------+ +---------------+ +------------+ |  Scope: My access +   |
|  Policies         |  | Leave Balance   | | Attendance    | | KRA Status | |  published policies   |
|  KRA / Reviews    |  | 12 days left    | | On track      | | 1 check-in | |                       |
|  My Profile       |  | [Request Leave] | | [Clock In]    | | due Friday | |  You asked:           |
|                   |  +-----------------+ +---------------+ +------------+ |  "Can I carry forward |
|                   |                                                       |   3 unused days?"     |
|                   |  ACTION CARDS (2)                                     |                       |
|                   |  +-------------------------------------------------+  |  Answer:              |
|                   |  | KRA CHECK-IN DUE  •  Q4 Goal Review               |  |  Yes—up to 5 unused |
|                   |  | Manager review opens Dec 22.                    |  |  Annual Leave days    |
|                   |  |                         [Start Check-In]        |  |  roll over into Q1.   |
|                   |  +-------------------------------------------------+  |  They must be used by |
|                   |                                                       |  March 31.            |
|                   |  +-------------------------------------------------+  |                       |
|                   |  | LEAVE REQUEST  •  Dec 24 - Dec 26 (Pending)     |  |  Source:              |
|                   |  | Assigned to: Priya Nair  •  [Withdraw]          |  |  [Leave Policy v3.2   |
|                   |  |                                                 |  |   §4.2 Carryover]     |
|                   |  +-------------------------------------------------+  |                       |
|                   |                                                       |  Next step (optional):|
|                   |  UPCOMING & QUICK LINKS                               |  [Draft Leave Plan]   |
|                   |  • Company Holiday: Dec 25 (Christmas)                |                       |
|                   |  • Suggested Policy Questions:                        |  +-------------------+  |
|                   |    [WFH eligibility] [Carryover rules] [Reimburse]  |  | Ask follow-up...  |  |
|                   |                                                       |  +-------------------+  |
+-------------------+-------------------------------------------------------+-----------------------+
```

### 3.2 People Manager — Team Queue & Exception Approvals

#### User Journey

1. **Land on Team Queue:** Views a single prioritized feed of leave requests, attendance exceptions, and upcoming KRA check-ins for direct reports only.
2. **Routine Action (No AI):** Clicks **Approve** or **Reject** directly on straightforward leave requests, or opens a manual KRA form.
3. **AI-Assisted Triage:** Clicks **Review & Fix ->** on a weekly attendance summary card or **Draft Notes with AI** on a KRA check-in card.
4. **Human Approval Gate:** Inspects the team-scoped breakdown in the right drawer, edits any suggested regularization or nudge, and clicks **Approve All** to commit changes with an audit trail.

#### Wireframe

```text
+---------------------------------------------------------------------------------------------------+
| [HRMS]   [ Search people, policies, or ask AI... (Cmd+K) ]          [Role: Manager]  [Bell (3)]   |
+-------------------+-------------------------------------------------------+-----------------------+
|                   |  TEAM QUEUE  (4 items need your attention)            |  RIGHT DRAWER (Open)  |
|  Home (Active)    |  [All (4)]  [Leave (2)]  [Attendance (1)]  [KRA (1)]  |                       |
|  Time & Leave     |                                                       |  AI Attendance Brief  |
|  Policies         |  +-------------------------------------------------+  |  Week: Dec 14 - Dec 18|
|  KRA / Reviews    |  | ROUTINE LEAVE REQUEST                           |  |  Scope: Your 8 direct |
|  My Team          |  | Priya Nair  •  Annual Leave (Dec 24 - Dec 26)   |  |  reports only         |
|                   |  | Balance: 9 days left  •  No team overlap        |  |                       |
|                   |  |                        [Reject]   [Approve]     |  |  Findings (3):        |
|                   |  +-------------------------------------------------+  |  1. Rahul K. - Missed |
|                   |                                                       |     out-punch Tue     |
|                   |  +-------------------------------------------------+  |     (WFH logged)      |
|                   |  | AI SUMMARY READY  •  Weekly Attendance Check    |  |  2. Sneha M. - Late   |
|                   |  | "3 missing clock-outs found this week. 2 match  |  |     in-punch Thu      |
|                   |  |  approved WFH logs; 1 needs a quick check."     |  |     (Client call)     |
|                   |  |                    [Dismiss]  [Review & Fix ->] |  |  3. Dev P. - No punch |
|                   |  +-------------------------------------------------+  |     Fri (Unexplained) |
|                   |                                                       |                       |
|                   |  +-------------------------------------------------+  |  Suggested Action:    |
|                   |  | KRA CHECK-IN DUE IN 2 DAYS                      |  |  - Auto-regularize    |
|                   |  | Rohan Verma  •  Q4 Goal Check-in                |  |    Rahul & Sneha      |
|                   |  | [Open Form]           [Draft Notes with AI]     |  |  - Send nudge to Dev  |
|                   |  +-------------------------------------------------+  |                       |
|                   |                                                       |  [Edit] [Approve All] |
+-------------------+-------------------------------------------------------+-----------------------+
```

### 3.3 HR Admin (`hr_admin`) — Policy & Skills Workbench + Skill Builder

#### User Journey

1. **Manage Policies:** Uploads or compares policy versions (`v3.2` vs `v3.3`) and re-indexes documents via deterministic controls.
2. **AI Policy Gap Check:** Clicks **Check Gaps** on a draft policy to review missing rules or section conflicts in the right drawer before publishing.
3. **Create Custom Skills (`Skill Builder`):** Asks the agent in plain English to create a new recurring HR workflow. The agent generates a structured **Skill Builder Card** showing read scope, trigger schedule, mandatory HITL approval gates, and a sample output preview.
4. **Test & Save:** Runs a read-only **Test Run on Sample**, edits rules if needed, saves the skill as a versioned draft (`v0.1`), and submits it for publishing/security sign-off.

#### Workbench Wireframe

```text
+---------------------------------------------------------------------------------------------------+
| [HRMS]   [ Search policies, skills, or ask AI... (Cmd+K) ]        [Role: HR Admin] [Bell (5)]   |
+-------------------+-------------------------------------------------------+-----------------------+
|                   |  POLICY & SKILLS WORKBENCH                            |  RIGHT DRAWER (Open)  |
|  Home             |  Tabs: [Policies (14)]  [Skills Library (6, 2 Draft)] |  Policy Gap Check     |
|  Time & Leave     |                                                       |  Doc: Leave Policy    |
|  Policies(Active) |  +-------------------------------------------------+  |  v3.3 (Draft)         |
|  KRA / Reviews    |  | POLICY TABLE (Filter: All | Draft | Needs Review) |  |  Scope: Published +   |
|  Skills Studio    |  | • Leave Policy v3.2   [Active]   [View] [Compare] |  |  uploaded draft only  |
|  Admin / Audit    |  | • Leave Policy v3.3   [Draft]    [Check Gaps]   |  |                       |
|                   |  | • WFH Handbook v2.1   [Active]   [View] [Compare] |  |  Flags (2):           |
|                   |  | • Travel Reimb v1.4   [Needs Re-index] [Re-sync]  |  |  1. Missing max cap   |
|                   |  +-------------------------------------------------+  |     for weekend trips |
|                   |                                                       |  2. Conflicts with    |
|                   |  SKILLS LIBRARY (Quick Preview)                       |  |     §4.2 carryover    |
|                   |  +-------------------------------------------------+  |                       |
|                   |  | First-Week Attendance Check  [Draft v0.1]         |  |  Proposed Action:     |
|                   |  | Reads: Start date, Time logs  •  HITL: Required |  |  Add clarification    |
|                   |  | [Open Builder]  [Test Run]  [Request Publish]   |  |  note before publish  |
|                   |  +-------------------------------------------------+  |                       |
|                   |                                                       |  [Edit Draft] [Apply] |
|                   |  +-------------------------------------------------+  |                       |
|                   |  | Monthly KRA Readiness Brief  [Active v1.2]        |  |  Audit ID: POL-884    |
|                   |  | Reads: Cycle status (No ratings) • HITL: Drafts |  |                       |
|                   |  | [Open Builder]  [Run Now]   [Pause]             |  |                       |
|                   |  +-------------------------------------------------+  |                       |
+-------------------+-------------------------------------------------------+-----------------------+
```

#### Skill Builder Card Component (`hr_admin`)

```text
+-------------------------------------------------------------------+
| NEW SKILL DRAFT                                   [Status: Draft] |
| First-Week New Hire Attendance Check              Version: v0.1   |
+-------------------------------------------------------------------+
| WHAT IT DOES                                                      |
| Finds employees hired in the last 7 days, checks if any daily     |
| clock-ins are missing, and drafts a reminder note for their       |
| manager.                                                          |
|                                                                   |
| WHEN IT RUNS                                                      |
| Manual trigger by HR Admin  (or every Friday at 4:00 PM)          |
|                                                                   |
| DATA IT CAN READ (Role-Scoped)                                    |
| • Employee Profile: Start date, Manager name (No salary/PII)      |
| • Time Logs: Daily punch status for last 7 days                   |
|                                                                   |
| HUMAN APPROVAL GATE (Required Before Any Action)                  |
| [✓] Pause and show drafted reminders to HR Admin before sending   |
|     (Agent cannot message managers automatically)                 |
|                                                                   |
| SAMPLE OUTPUT PREVIEW                                             |
| "Hi Ananya, new joiner Kabir (started Dec 15) missed clock-in on  |
|  Dec 17. Please confirm if he was in onboarding."                 |
|                                                                   |
| [Edit Rules]        [Save as Draft]        [Test Run on Sample]   |
+-------------------------------------------------------------------+
```

### 3.4 System Admin / Security — Audit & AI Controls

#### User Journey

1. **Monitor Health & Guardrails:** Views 24-hour AI runs, citation coverage, blocked out-of-scope attempts, and pending skill approvals.
2. **Inspect Audit Events:** Opens any `[BLOCKED]` or `[APPROVED]` event in the right drawer to verify JWT-authenticated actor identity, row-level security enforcement, secret redaction, and approval lineage.
3. **Exercise Instant Controls:** Approves or disables newly drafted skills (`v0.1`), toggles global agent write-proposals in an emergency, or exports sanitized CSV audit logs.

#### Wireframe

```text
+---------------------------------------------------------------------------------------------------+
| [HRMS]   [ Search audit IDs, actors, or skills... (Cmd+K) ]       [Role: Sys Admin] [Bell (2)]   |
+-------------------+-------------------------------------------------------+-----------------------+
|                   |  SECURITY AUDIT & AI CONTROLS                         |  RIGHT DRAWER (Open)  |
|  Home             |  Tabs: [Audit Feed (48)] [Active Skills (6)] [RBAC]   |  Audit Inspector      |
|  Time & Leave     |                                                       |  ID: AUD-9042         |
|  Policies         |  HEALTH & SAFETY SNAPSHOT                             |  Status: BLOCKED      |
|  KRA / Reviews    |  +-----------------+ +---------------+ +------------+ |                       |
|  Skills Studio    |  | AI Runs (24h)   | | Blocked Calls | | Pending    | |  Actor:               |
|  Admin/Audit(Act) |  | 142 (100% cited)| | 2 (Scope stop)| | Approvals  | |  Rohan V. (Manager)   |
|                   |  +-----------------+ +---------------+ +------------+ |  Verified via JWT     |
|                   |                                                       |                       |
|                   |  LIVE AUDIT LOG (Filter: All | Blocked | Approved)    |  What Happened:       |
|                   |  +-------------------------------------------------+  |  Asked AI for salary  |
|                   |  | [BLOCKED]  AUD-9042  •  10 mins ago             |  |  band of another team |
|                   |  | Actor: Rohan V. (Manager) • Tool: Read Profile  |  |  via prompt text.     |
|                   |  | Reason: Out-of-scope dept + restricted PII field |  |                       |
|                   |  |                                     [Inspect ->]|  |  System Action:       |
|                   |  +-------------------------------------------------+  |  • Denied at DB row   |
|                   |                                                       |    level (RLS)        |
|                   |  +-------------------------------------------------+  |  • Sensitive fields   |
|                   |  | [APPROVED] AUD-9039  •  1 hour ago              |  |    redacted in log    |
|                   |  | Actor: Priya N. (Manager) • Skill: Time Brief   |  |                       |
|                   |  | Approved: 2 WFH regularizations (8 reports)     |  |  Controls:            |
|                   |  |                                     [Inspect ->]|  |  [Export Log (CSV)]   |
|                   |  +-------------------------------------------------+  |  [Flag for Review]    |
|                   |                                                       |                       |
|                   |  SKILL & AGENT CONTROLS (Instant Kill-Switches)       |                       |
|                   |  +-------------------------------------------------+  |                       |
|                   |  | • Global Agent Write-Proposals    [ON ]  [Pause]  |  |                       |
|                   |  | • First-Week Attendance Check v0.1 [Pending Gate] |  |                       |
|                   |  |   Created by: HR Admin  •  [Approve]  [Disable]   |  |                       |
|                   |  +-------------------------------------------------+  |                       |
+-------------------+-------------------------------------------------------+-----------------------+
```

---

## 4. Technical & Security Alignment Summary

| Frontend Requirement | Backend / Spec Enforcement |
| :--- | :--- |
| **Role Badge & Nav Filtering** | Derived strictly from server-verified JWT identity in `auth-rbac` (never trusted from client payload or prompt text). |
| **Scoped Context Pill** | Mirrors PostgreSQL Row-Level Security (RLS) and role-permission matrices enforced on every read tool. |
| **Policy Ask Citations** | Backed by `policy-vault` ingestion metadata and clause references; renders explicit fallback when no document matches. |
| **HITL Approval Cards** | Maps to `agent-skills-engine` approval interrupts; side effects remain blocked until an authorized approval endpoint is called. |
| **Skill Builder Drafts** | Stored as versioned, declarative skill definitions (`v0.1`, `v0.2`) with explicit read-tool allowlists and mandatory approval flags. |
| **Audit Inspector** | Powered by secret-sanitized audit logs (`auth-rbac/audit.py`) linking requester, AI run, and human approver under one Audit ID. |

---

## 5. React + TypeScript Component Architecture (`frontend/src/`)

### 5.1 Recommended Directory Structure

```text
frontend/src/
├── components/
│   ├── layout/
│   │   ├── AppShell.tsx              # 3-part shell: TopBar, RoleSidebar, MainWorkspace, RightDrawer
│   │   ├── TopCommandBar.tsx         # Global Cmd+K Search/Ask input + JWT RoleBadge + Alerts
│   │   └── RightDrawer.tsx           # Slide-over container for AI briefs, citations, HITL cards
│   └── agentic/
│       ├── ScopedContextPill.tsx     # Displays server-derived role & RLS read scope
│       ├── InlineSkillChip.tsx       # Trigger button for bounded skills inside cards/tables
│       ├── HitlApprovalCard.tsx      # Diff/proposal gate with Edit / Approve / Reject actions
│       ├── CitationChip.tsx          # Policy clause reference + fallback "Ask HR" state
│       └── SkillBuilderCard.tsx      # hr_admin declarative skill editor & sample test runner
├── features/
│   ├── employee-home/
│   │   ├── EmployeeHomePage.tsx      # Snapshot metrics, deterministic action cards, quick links
│   │   └── PolicyAskDrawer.tsx       # Grounded policy Q&A view inside RightDrawer
│   ├── manager-queue/
│   │   ├── ManagerQueuePage.tsx      # Filtered priority inbox (Leave, Attendance, KRA)
│   │   └── AttendanceBriefDrawer.tsx # Team-scoped anomaly summary + batch HITL approval
│   ├── hr-workbench/
│   │   ├── PolicySkillsWorkbench.tsx # Policy table + Skills library tabs
│   │   └── PolicyGapDrawer.tsx       # Draft vs active policy gap flags + Audit ID
│   └── admin-audit/
│       ├── SecurityAuditConsole.tsx  # Live audit log, safety metrics, global kill-switches
│       └── AuditInspectorDrawer.tsx  # Detailed JWT actor, RLS block reason, CSV export
└── types/
    └── agentic.ts                    # Generated API contract types (synced via ./scripts/dev.sh api-types)
```

### 5.2 Core Contracts & Component Skeletons

#### `frontend/src/types/agentic.ts`

```ts
export type AppRole = 'employee' | 'manager' | 'hr_admin' | 'sys_admin';

export interface ActorContext {
  userId: string;
  displayName: string;
  role: AppRole;           // Server-verified from JWT; never editable by client state
  scopeLabel: string;      // e.g., "Your 8 direct reports only"
}

export interface PolicyCitation {
  policyId: string;
  title: string;           // e.g., "Leave Policy v3.2"
  section: string;         // e.g., "§4.2 Carryover"
  url: string;
}

export interface HitlProposal {
  proposalId: string;
  auditId: string;
  skillName: string;
  scopeLabel: string;
  summary: string;
  proposedChanges: Array<{
    id: string;
    targetLabel: string;
    actionDescription: string;
    selected: boolean;
  }>;
  requiresApproval: true;  // Invariant: write proposals always require explicit approval
}

export interface SkillDraft {
  skillId?: string;
  name: string;
  version: string;         // e.g., "v0.1"
  status: 'draft' | 'pending_gate' | 'active' | 'paused';
  description: string;
  triggerSchedule: string;
  allowedReadScopes: string[];
  requireHumanApproval: boolean;
  sampleOutputPreview: string;
}
```

#### `frontend/src/components/layout/AppShell.tsx`

```tsx
import React from 'react';
import { ActorContext } from '../../types/agentic';

interface AppShellProps {
  actor: ActorContext;
  activeNav: string;
  onNavigate: (navKey: string) => void;
  onOpenCommandAsk: (query: string) => void;
  drawerTitle?: string;
  isDrawerOpen: boolean;
  onCloseDrawer: () => void;
  drawerContent?: React.ReactNode;
  children: React.ReactNode;
}

const NAV_BY_ROLE: Record<ActorContext['role'], Array<{ key: string; label: string }>> = {
  employee: [
    { key: 'home', label: 'Home' },
    { key: 'time', label: 'Time & Leave' },
    { key: 'policies', label: 'Policies' },
    { key: 'kra', label: 'KRA / Reviews' },
  ],
  manager: [
    { key: 'home', label: 'Home' },
    { key: 'time', label: 'Time & Leave' },
    { key: 'policies', label: 'Policies' },
    { key: 'kra', label: 'KRA / Reviews' },
    { key: 'team', label: 'My Team' },
  ],
  hr_admin: [
    { key: 'home', label: 'Home' },
    { key: 'time', label: 'Time & Leave' },
    { key: 'policies', label: 'Policies' },
    { key: 'kra', label: 'KRA / Reviews' },
    { key: 'skills', label: 'Skills Studio' },
    { key: 'audit', label: 'Admin / Audit' },
  ],
  sys_admin: [
    { key: 'home', label: 'Home' },
    { key: 'policies', label: 'Policies' },
    { key: 'skills', label: 'Skills Studio' },
    { key: 'audit', label: 'Admin / Audit' },
  ],
};

export const AppShell: React.FC<AppShellProps> = ({
  actor,
  activeNav,
  onNavigate,
  onOpenCommandAsk,
  drawerTitle,
  isDrawerOpen,
  onCloseDrawer,
  drawerContent,
  children,
}) => {
  const [query, setQuery] = React.useState('');
  const navItems = NAV_BY_ROLE[actor.role];

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) onOpenCommandAsk(query.trim());
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      {/* Top Bar */}
      <header className="h-14 border-b bg-white px-4 flex items-center justify-between gap-4">
        <span className="font-semibold tracking-tight">HRMS</span>
        <form onSubmit={handleSearchSubmit} className="flex-1 max-w-xl">
          <input
            aria-label="Global Search or Ask AI"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search or ask AI... (Cmd+K)"
            className="w-full rounded-md border px-3 py-1.5 text-sm"
          />
        </form>
        <div className="flex items-center gap-3">
          <span data-testid="role-badge" className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium">
            Role: {actor.role}
          </span>
        </div>
      </header>

      {/* Body: Left Sidebar + Main Workspace + Slide-Over Right Drawer */}
      <div className="flex-1 flex overflow-hidden">
        <nav aria-label="Primary Navigation" className="w-52 border-r bg-white p-3 space-y-1">
          {navItems.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => onNavigate(item.key)}
              aria-current={activeNav === item.key ? 'page' : undefined}
              className={`w-full text-left px-3 py-2 rounded-md text-sm ${
                activeNav === item.key ? 'bg-slate-900 text-white font-medium' : 'hover:bg-slate-100'
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <main className="flex-1 overflow-y-auto p-6">{children}</main>

        {isDrawerOpen && (
          <aside
            aria-label={drawerTitle || 'Assistant Drawer'}
            className="w-96 border-l bg-white p-4 overflow-y-auto flex flex-col gap-4"
          >
            <div className="flex items-center justify-between border-b pb-2">
              <h2 className="font-semibold text-sm">{drawerTitle}</h2>
              <button type="button" onClick={onCloseDrawer} aria-label="Close drawer" className="text-xs text-slate-500">
                Close
              </button>
            </div>
            {drawerContent}
          </aside>
        )}
      </div>
    </div>
  );
};
```

#### `frontend/src/components/agentic/HitlApprovalCard.tsx`

```tsx
import React from 'react';
import { HitlProposal } from '../../types/agentic';

interface HitlApprovalCardProps {
  proposal: HitlProposal;
  isSubmitting?: boolean;
  onApprove: (proposalId: string, selectedChangeIds: string[]) => void;
  onReject: (proposalId: string) => void;
  onEdit?: (proposalId: string) => void;
}

export const HitlApprovalCard: React.FC<HitlApprovalCardProps> = ({
  proposal,
  isSubmitting = false,
  onApprove,
  onReject,
  onEdit,
}) => {
  const [selectedIds, setSelectedIds] = React.useState<string[]>(
    proposal.proposedChanges.filter((c) => c.selected).map((c) => c.id)
  );

  const toggleItem = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]));
  };

  return (
    <section aria-label="Human Approval Required" className="rounded-lg border border-amber-300 bg-amber-50/40 p-4 space-y-3">
      <div className="flex items-center justify-between text-xs text-slate-600">
        <span data-testid="scope-pill" className="font-medium">Scope: {proposal.scopeLabel}</span>
        <span>Audit: {proposal.auditId}</span>
      </div>

      <p className="text-sm text-slate-800">{proposal.summary}</p>

      <ul className="space-y-2">
        {proposal.proposedChanges.map((change) => (
          <li key={change.id} className="flex items-start gap-2 text-sm bg-white p-2 rounded border">
            <input
              type="checkbox"
              checked={selectedIds.includes(change.id)}
              onChange={() => toggleItem(change.id)}
              aria-label={change.targetLabel}
            />
            <div>
              <div className="font-medium">{change.targetLabel}</div>
              <div className="text-xs text-slate-600">{change.actionDescription}</div>
            </div>
          </li>
        ))}
      </ul>

      <div className="flex items-center justify-end gap-2 pt-2">
        {onEdit && (
          <button type="button" onClick={() => onEdit(proposal.proposalId)} className="px-3 py-1.5 text-xs border rounded">
            Edit
          </button>
        )}
        <button
          type="button"
          disabled={isSubmitting}
          onClick={() => onReject(proposal.proposalId)}
          className="px-3 py-1.5 text-xs border rounded bg-white"
        >
          Reject
        </button>
        <button
          type="button"
          disabled={isSubmitting || selectedIds.length === 0}
          onClick={() => onApprove(proposal.proposalId, selectedIds)}
          className="px-3 py-1.5 text-xs rounded bg-slate-900 text-white font-medium disabled:opacity-50"
        >
          Approve Selected ({selectedIds.length})
        </button>
      </div>
    </section>
  );
};
```

#### `frontend/src/components/agentic/SkillBuilderCard.tsx`

```tsx
import React from 'react';
import { SkillDraft } from '../../types/agentic';

interface SkillBuilderCardProps {
  draft: SkillDraft;
  onSaveDraft: (draft: SkillDraft) => void;
  onTestRunSample: (draft: SkillDraft) => void;
  onEditRules: (draft: SkillDraft) => void;
}

export const SkillBuilderCard: React.FC<SkillBuilderCardProps> = ({
  draft,
  onSaveDraft,
  onTestRunSample,
  onEditRules,
}) => {
  return (
    <section aria-label="Skill Builder Card" className="rounded-lg border bg-white p-4 space-y-4">
      <div className="flex items-start justify-between border-b pb-3">
        <div>
          <span className="text-xs uppercase tracking-wider text-slate-500">New Skill Draft</span>
          <h3 className="font-semibold text-base">{draft.name}</h3>
        </div>
        <div className="text-right text-xs">
          <span className="inline-block rounded bg-slate-100 px-2 py-0.5 font-medium">Status: {draft.status}</span>
          <div className="text-slate-500 mt-1">Version: {draft.version}</div>
        </div>
      </div>

      <div>
        <h4 className="text-xs font-semibold text-slate-500 uppercase">What It Does</h4>
        <p className="text-sm mt-1">{draft.description}</p>
      </div>

      <div>
        <h4 className="text-xs font-semibold text-slate-500 uppercase">Data It Can Read (Role-Scoped)</h4>
        <ul className="list-disc list-inside text-sm mt-1 space-y-0.5">
          {draft.allowedReadScopes.map((scope) => (
            <li key={scope}>{scope}</li>
          ))}
        </ul>
      </div>

      <div className="rounded bg-slate-50 p-3 border">
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" checked={draft.requireHumanApproval} readOnly />
          <span>Pause and require HR Admin approval before sending notifications or mutating records</span>
        </label>
      </div>

      <div>
        <h4 className="text-xs font-semibold text-slate-500 uppercase">Sample Output Preview</h4>
        <blockquote className="mt-1 rounded border-l-2 border-slate-400 bg-slate-50 p-2.5 text-xs text-slate-700">
          {draft.sampleOutputPreview}
        </blockquote>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-2 pt-2 border-t">
        <button type="button" onClick={() => onEditRules(draft)} className="px-3 py-1.5 text-xs border rounded">
          Edit Rules
        </button>
        <button type="button" onClick={() => onSaveDraft(draft)} className="px-3 py-1.5 text-xs border rounded">
          Save as Draft
        </button>
        <button
          type="button"
          onClick={() => onTestRunSample(draft)}
          className="px-3 py-1.5 text-xs rounded bg-slate-900 text-white font-medium"
        >
          Test Run on Sample
        </button>
      </div>
    </section>
  );
};
```

---

## 6. Frontend Acceptance Test Suite (`dXX_rY*.test.tsx` Convention)

Aligned with the repository's spec-driven testing convention (`frontend/src/**/*.test.tsx`), each UI decision maps directly to verifiable component and integration tests.

### 6.1 Test Matrix by Decision & Module

| Behavior | Owning decision | Test mapping / status |
| :--- | :--- | :--- |
| Shared shell and drawer | `frontend-foundation:D-01@r2` | Shell layout, responsive behavior, drawer, fallback, and safe errors. |
| Session, scope, and capability guards | `frontend-foundation:D-02@r2` | Test server-returned capabilities and multi-role union, not persona names. |
| Shared context, citation, and review presentation | `frontend-foundation:D-05@r1` | Render only supplied data; rendering a review does not mutate data. |
| Attendance entry and scoped approval UI | `time-logs:D-04@r2` | Test existing scoped queue and deterministic totals; leave request/withdraw contracts are not yet specified. |
| Policy browser and cited search | `policy-vault:D-04@r2` | Test citations, authorized uploads, and no-match state; assistant escalation needs its own contract. |
| Assistant chat and approval card | `agent-skills-engine:D-05@r1` | Test existing interrupt card and requester/unauthorized lockout. Selected-item approval needs OQ-09. |
| Skill runner and report UI | `agent-skills-engine:D-06@r1` | Test authorized catalog, schema-driven inputs, and safe report export. This does not define skill authoring. |
| Skill builder, audit console, kill switches | No current UI decision | Do not invent IDs; OQ-06 and OQ-09 must be resolved before specifying these behaviors. `auth-rbac:D-03@r2` covers audit events, not a console. |

Use the owning module's test directory and active revision in each filename.
Check every decision reference against the current specs or regenerated index;
`frontend-foundation:D-03` is typed API sync, not a manager queue.

### 6.2 Reference Test Specifications (Vitest + React Testing Library)

#### `frontend/src/components/layout/d01_r1_app_shell.test.tsx`

```tsx
import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { AppShell } from './AppShell';

describe('frontend-foundation D-01 r1: Role-scoped AppShell', () => {
  it('hides Admin/Audit and Skills Studio navigation for employee role', () => {
    render(
      <AppShell
        actor={{ userId: 'u-1', displayName: 'Aarav', role: 'employee', scopeLabel: 'Self only' }}
        activeNav="home"
        onNavigate={vi.fn()}
        onOpenCommandAsk={vi.fn()}
        isDrawerOpen={false}
        onCloseDrawer={vi.fn()}
      >
        <div>Workspace Content</div>
      </AppShell>
    );

    expect(screen.getByTestId('role-badge')).toHaveTextContent('Role: employee');
    expect(screen.getByRole('button', { name: 'Time & Leave' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Admin / Audit' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Skills Studio' })).not.toBeInTheDocument();
  });
});
```

#### `frontend/src/components/agentic/d04_r1_hitl_approval.test.tsx`

```tsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { HitlApprovalCard } from './HitlApprovalCard';

describe('agent-skills-engine D-04 r1: HITL Approval Gate', () => {
  const sampleProposal = {
    proposalId: 'prop-101',
    auditId: 'AUD-9039',
    skillName: 'Weekly Attendance Check',
    scopeLabel: 'Your 8 direct reports only',
    summary: '2 missing clock-outs match approved WFH logs.',
    requiresApproval: true as const,
    proposedChanges: [
      { id: 'c-1', targetLabel: 'Rahul K.', actionDescription: 'Regularize Tue out-punch', selected: true },
      { id: 'c-2', targetLabel: 'Dev P.', actionDescription: 'Send missing punch nudge', selected: false },
    ],
  };

  it('requires explicit human approval and submits only selected items', () => {
    const onApprove = vi.fn();
    const onReject = vi.fn();

    render(<HitlApprovalCard proposal={sampleProposal} onApprove={onApprove} onReject={onReject} />);

    // No side effects occur automatically on render
    expect(onApprove).not.toHaveBeenCalled();
    expect(screen.getByTestId('scope-pill')).toHaveTextContent('Your 8 direct reports only');

    fireEvent.click(screen.getByRole('button', { name: /Approve Selected \(1\)/i }));
    expect(onApprove).toHaveBeenCalledWith('prop-101', ['c-1']);
  });
});
```

#### `frontend/src/features/hr-workbench/d05_r1_skill_builder.test.tsx`

```tsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { SkillBuilderCard } from '../../components/agentic/SkillBuilderCard';

describe('agent-skills-engine D-05 r1: HR Admin Skill Builder Card', () => {
  const draftSkill = {
    name: 'First-Week New Hire Attendance Check',
    version: 'v0.1',
    status: 'draft' as const,
    description: 'Checks missing daily clock-ins for new hires in their first 7 days.',
    triggerSchedule: 'Manual trigger by HR Admin',
    allowedReadScopes: ['Employee Profile: Start date, Manager name', 'Time Logs: Daily punch status'],
    requireHumanApproval: true,
    sampleOutputPreview: 'Hi Ananya, new joiner Kabir missed clock-in on Dec 17.',
  };

  it('displays read scopes, mandatory HITL checkbox, and supports read-only sample test runs', () => {
    const onTestRun = vi.fn();
    const onSaveDraft = vi.fn();

    render(
      <SkillBuilderCard
        draft={draftSkill}
        onSaveDraft={onSaveDraft}
        onTestRunSample={onTestRun}
        onEditRules={vi.fn()}
      />
    );

    expect(screen.getByText('First-Week New Hire Attendance Check')).toBeInTheDocument();
    expect(screen.getByRole('checkbox')).toBeChecked();

    fireEvent.click(screen.getByRole('button', { name: 'Test Run on Sample' }));
    expect(onTestRun).toHaveBeenCalledWith(draftSkill);
    expect(onSaveDraft).not.toHaveBeenCalled();
  });
});
```
