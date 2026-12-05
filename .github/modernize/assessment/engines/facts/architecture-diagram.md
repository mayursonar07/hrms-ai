# Architecture Diagram

These diagrams show the **target backend**, not a finished implementation.
The current backend is a scaffold with a health endpoint; the HR modules and
agent workflows still need to be built. The module specs are the source of truth.

## Application Architecture

<!-- mermaid-checked: no \n, no em-dash/en-dash, no {} in labels, subgraphs are id["label"], arrows are -->|"label"|, all subgraphs closed by end, ids unique -->
```mermaid
flowchart TD
    subgraph Client["Client"]
        Portal["HR portal - React"]
    end
    subgraph Backend["Backend - Python and FastAPI"]
        API["API and verified identity"]
        HR["HR modules and deterministic calculations"]
        Agent["LangGraph agent and scoped tools"]
        Approval["Authorized human approval"]
    end
    subgraph Storage["Data"]
        DB[("PostgreSQL and pgvector")]
        Source["Policy source documents"]
    end
    subgraph External["External model"]
        Model["OpenRouter"]
    end

    Portal -->|"requests"| API
    API -->|"authorized HR requests"| HR
    API -->|"verified identity and chat"| Agent
    Agent -->|"authorized reads"| HR
    Agent -->|"model requests"| Model
    Agent -->|"propose actions"| Approval
    Portal -->|"authorized decision"| Approval
    Approval -->|"approved action"| HR
    HR -->|"relational data and policy chunks"| DB
    HR -->|"policy source references"| Source
    Agent -->|"skills and checkpoints"| DB
```

Approval is required before an agent-proposed database change or external
notification. Notification delivery is not shown as a specific service
because the provider is not specified.

### Technology Stack Summary

| Layer | Technology | Version | Purpose |
|---|---|---|---|
| Client | React, TypeScript, Vite | React 18, Vite 6 | HR portal |
| API | Python, FastAPI | Python 3.12+, FastAPI 0.115 to below 1 | Validated backend requests |
| Data access | SQLAlchemy async, Alembic | SQLAlchemy 2, Alembic 1 | Data models and schema changes |
| Data | PostgreSQL, pgvector | PostgreSQL 16+ | HR data, policy chunks, skills and checkpoints |
| Agent | LangGraph, PostgreSQL checkpointer | LangGraph 0.2 to below 2 | Stateful workflows and approval pauses |
| Model | OpenRouter via an OpenAI-compatible client | Not fixed | Language model access |

### Data Storage & External Services

PostgreSQL is the planned source of truth for HR records, policy chunks,
agent checkpoints and skills. Policy documents retain a reference to their
source; the storage provider is not specified. OpenRouter is the planned
model service. Docker Compose currently defines local frontend, backend and
PostgreSQL services and enables the vector extension on database initialization.

### Key Architectural Decisions

- Identity comes from a verified JWT; roles and data scope are enforced in the
  application and tools, with database row-level security as an extra layer.
- HR totals and scores are computed by code or SQL, not by the model.
- Agent-proposed changes and notifications require authorized human approval.

## Component Relationships

<!-- mermaid-checked: no \n, no em-dash/en-dash, no {} in labels, subgraphs are id["label"], arrows are -->|"label"|, all subgraphs closed by end, ids unique -->
```mermaid
flowchart LR
    subgraph cPresentation["Presentation"]
        cAPI["FastAPI endpoints"]
    end
    subgraph cBusiness["Business logic"]
        cAuth["Identity and authorization"]
        cTime["Time logs"]
        cPolicy["Policy vault"]
        cKRA["Performance"]
        cAgent["Agent and scoped tools"]
        cApproval["Human approval"]
        cAudit["Audit trail"]
    end
    subgraph cData["Data access"]
        cSQL["Async data access"]
        cDB[("PostgreSQL and pgvector")]
    end

    cAPI -->|"verify user"| cAuth
    cAPI -->|"authorized requests"| cTime
    cAPI -->|"authorized requests"| cPolicy
    cAPI -->|"authorized requests"| cKRA
    cAPI -->|"chat and identity"| cAgent
    cAuth -.->|"checks scope"| cTime
    cAuth -.->|"checks scope"| cPolicy
    cAuth -.->|"checks scope"| cKRA
    cAuth -.->|"checks scope"| cAgent
    cAgent -->|"scoped reads"| cTime
    cAgent -->|"cited search"| cPolicy
    cAgent -->|"scoped reads"| cKRA
    cAgent -->|"proposed action"| cApproval
    cAuth -.->|"sensitive events"| cAudit
    cAgent -.->|"reports and approvals"| cAudit
    cTime --> cSQL
    cPolicy --> cSQL
    cKRA --> cSQL
    cAudit --> cSQL
    cSQL --> cDB
    cAgent -->|"skills and checkpoints"| cDB
```

The arrows describe intended relationships, not existing implementations.
Approval permits an authorized action to proceed; it does not itself grant
additional permissions.

### Component Inventory

| Component | Layer | Type | Responsibility |
|---|---|---|---|
| FastAPI endpoints | Presentation | API | Receive requests and return responses |
| Identity and authorization | Business logic | Security | Verify JWTs and limit access |
| Time logs | Business logic | HR module | Attendance, approvals and leave calculations |
| Policy vault | Business logic | HR module | Versioned documents and cited search |
| Performance | Business logic | HR module | KRAs, assessments and deterministic scores |
| Agent and scoped tools | Business logic | Workflow | Authorized reads, skills and reports |
| Human approval | Business logic | Workflow | Pause proposed actions until authorized approval |
| Audit trail | Business logic | Cross-cutting | Record sensitive activities without secrets |
| Async data access | Data access | ORM | Safely access persisted data |
| PostgreSQL and pgvector | Data | Database | Store relational and vector data |
