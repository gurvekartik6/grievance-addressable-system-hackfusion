# JanSahayak AI 🇮🇳
### An Agentic AI-Powered Grievance Intelligence, Resolution & Governance Platform

<p align="center">
  <strong>Transforming Public Grievance Redressal into an Intelligent, Transparent and Proactive Governance System.</strong>
</p>

<p align="center">
  AI-Powered · Multilingual · Agentic Workflows · Explainable Decisions · Human-in-the-Loop · Secure by Design
</p>

---

## 1. Overview

**JanSahayak AI** is an intelligent, agentic AI-powered grievance management and governance platform designed to modernize how citizens report public issues, how government departments manage complaints, and how authorities make informed decisions.

Traditional grievance redressal systems primarily function as complaint registration and tracking portals. Citizens submit complaints, departments manually review them, and officers are assigned tasks through fragmented workflows. These systems often lack intelligent prioritization, historical case understanding, proactive intervention, interdepartmental coordination and meaningful accountability.

JanSahayak AI addresses these limitations through a unified intelligent ecosystem that combines:

- Multi-agent AI orchestration.
- Multilingual conversational grievance intake.
- Retrieval-Augmented Generation (RAG).
- Historical grievance intelligence.
- Semantic duplicate detection and incident clustering.
- Predictive SLA and resolution-risk intelligence.
- Autonomous backend tool execution.
- Human-supervised decision-making.
- Geographic and administrative intelligence.
- Evidence-based resolution verification.
- Proactive governance and resource optimization.

Rather than simply recording complaints, JanSahayak AI aims to understand grievances, connect related incidents, recommend appropriate actions, coordinate departmental execution and continuously learn from historical resolution patterns.

**Core philosophy:**

> From complaint registration to intelligent grievance resolution. From reactive administration to proactive governance.

---

## 2. Problem Statement

Public grievance management faces several interconnected challenges.

### 2.1 Fragmented grievance management

Citizens frequently encounter disconnected portals, manual complaint registration, repeated information requests and limited visibility into actual resolution progress.

### 2.2 Lack of intelligent prioritization

Conventional systems often rely on manually selected categories and urgency levels. They may fail to recognize recurring public issues, geographically concentrated complaints or emerging incidents.

### 2.3 Absence of historical intelligence

Previously resolved grievances contain valuable information about departments, resolution strategies, recurring problems and administrative bottlenecks. This information is rarely utilized effectively.

### 2.4 Duplicate complaint handling

Multiple citizens may report the same underlying incident. Without intelligent grouping, departments can end up processing related complaints independently without recognizing a larger public issue.

### 2.5 Reactive administration

Authorities often become aware of developing public problems only after numerous complaints have accumulated.

### 2.6 Limited transparency and accountability

Citizens need meaningful information about complaint assignment, officer activity, progress, evidence, decisions and resolution outcomes.

### 2.7 Inefficient resource allocation

Departments require better information about workloads, staffing constraints, unresolved tasks, expected resolution times and geographic demand.

JanSahayak AI addresses these challenges through an integrated AI-driven grievance intelligence and execution architecture.

---

## 3. Project Objectives

1. Make grievance registration accessible through natural-language conversational interaction.
2. Support multilingual citizen interaction, including Marathi, Hindi and English.
3. Automate grievance understanding, classification and structured information extraction.
4. Use historical grievances as contextual evidence through RAG.
5. Detect similar complaints and identify larger public incidents.
6. Predict potential SLA violations and administrative bottlenecks.
7. Enable authorized backend actions through agent tools.
8. Preserve human authority over sensitive and consequential decisions.
9. Improve coordination between departments and field officers.
10. Provide transparent grievance tracking and explainable decisions.
11. Generate actionable intelligence for administrators.
12. Support proactive, evidence-based governance.

---

# 4. Core Agentic AI Architecture

JanSahayak AI uses a modular agentic architecture in which specialized AI capabilities collaborate through controlled workflows.

The system is designed to separate reasoning, evidence retrieval, policy enforcement, recommendations and authorized execution.

## 4.1 High-Level Architecture

```mermaid
flowchart TB
    A[Citizen / Officer / Department / Administrator]

    A --> B[Next.js Frontend]
    B --> C[FastAPI Backend]
    C --> D[Authentication and Authorization]

    D --> E[Agent Orchestration Layer]

    E --> F[Conversational Intake Agent]
    E --> G[Safety and Policy Agent]
    E --> H[RAG Intelligence Agent]
    E --> I[Incident Intelligence Agent]
    E --> J[Predictive Intelligence Agent]
    E --> K[Execution and Workflow Agent]

    H --> L[(PostgreSQL + pgvector)]
    I --> L
    J --> L
    K --> L

    K --> M[Department Assignment]
    M --> N[Officer Work Orders]
    N --> O[Resolution and Verification]

    K --> P[Transactional Outbox]
    P --> Q[Email / SMS / WhatsApp / Webhooks]

    E --> R[Agent Tracing and Audit]
    R --> S[Observability and Monitoring]
```

## 4.2 Agentic Architecture Principles

The platform follows these principles:

- **Specialization:** Different agents handle different responsibilities.
- **Evidence grounding:** AI recommendations should use relevant historical and policy evidence.
- **Controlled execution:** Tool execution must follow authorization and business rules.
- **Human oversight:** Consequential decisions remain subject to appropriate human approval.
- **Persistent workflows:** Important actions and execution states are stored in the database.
- **Observability:** Agent activity and execution outcomes should be traceable.
- **Fault tolerance:** Background operations should support retries, idempotency and recovery.
- **Security:** Sensitive information must remain protected throughout the workflow.

---

# 5. Six Core Agentic Capabilities

## 5.1 Conversational Grievance Intake Agent

The Conversational Intake Agent transforms unstructured citizen complaints into structured grievance records.

Instead of requiring citizens to understand complicated forms, the system allows them to describe their problems naturally.

### Capabilities

- Natural-language grievance submission.
- Conversational follow-up questions.
- Structured information extraction.
- Grievance category identification.
- Location and jurisdiction extraction.
- Urgency identification.
- Missing-information detection.
- Draft grievance generation.
- Citizen review and confirmation.
- Multilingual interaction architecture.
- Voice-assisted interaction capabilities.

### Workflow

```mermaid
flowchart TD
    A[Citizen Describes Problem]
    B[Extract Complaint Information]
    C[Identify Missing Information]
    D[Ask Follow-up Questions]
    E[Generate Structured Draft]
    F[Citizen Reviews Draft]
    G{Citizen Confirms?}
    H[Submit Grievance]
    I[Update Draft]

    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H
    G -->|No| I --> B
```

The system must not silently submit a grievance without the required citizen confirmation.

## 5.2 Safety and Policy Enforcement Agent

This capability ensures that AI-assisted grievance handling follows the configured administrative policies and safety constraints.

### Responsibilities

- Validate grievance categories against the authoritative category master.
- Identify sensitive complaints.
- Detect incomplete or ambiguous submissions.
- Apply confidence-based routing.
- Identify cases requiring human review.
- Enforce authorization boundaries.
- Prevent unauthorized grievance closure.
- Protect restricted citizen information.
- Validate proposed backend actions.

### Safety principles

- AI recommendations do not automatically establish legal liability.
- Sensitive cases must not be automatically closed.
- Human approval is required for protected decisions.
- Historical similarity does not independently authorize an action.
- AI-generated suggestions must remain distinguishable from official decisions.

## 5.3 Historical Grievance RAG Agent

The RAG Agent retrieves relevant historical grievance information to support current case handling.

It combines semantic and lexical retrieval to identify useful historical cases.

### Capabilities

- Historical grievance retrieval.
- Vector similarity search.
- Hybrid retrieval.
- Contextual evidence generation.
- Similar-case identification.
- Historical resolution reference.
- Source and evidence verification.
- Protected-record filtering.
- Multilingual semantic retrieval support.

### Retrieval architecture

```mermaid
flowchart TD
    A[Current Grievance]
    B[Query Processing]
    C[Embedding Generation]
    D[Vector Retrieval]
    E[Lexical Retrieval]
    F[Hybrid Ranking]
    G[Access and Policy Filtering]
    H[Relevant Historical Cases]
    I[Evidence-Grounded Recommendation]

    A --> B
    B --> C --> D
    B --> E
    D --> F
    E --> F
    F --> G --> H --> I
```

### Technology

- PostgreSQL.
- pgvector.
- Sentence Transformers.
- Multilingual embedding support.
- Local semantic retrieval.
- Hybrid lexical and vector search.

The RAG system is designed to provide supporting evidence rather than blindly reproduce previous decisions.

## 5.4 Duplicate Detection and Incident Intelligence Agent

This agent identifies complaints that may relate to the same underlying public incident.

### Capabilities

- Semantic complaint similarity.
- Category compatibility checks.
- Geographic proximity analysis.
- Temporal relationship analysis.
- Related grievance identification.
- Incident cluster suggestions.
- Human-confirmed incident grouping.
- Independent grievance tracking.

### Example

Suppose multiple citizens report:

- A damaged water pipeline.
- Water leakage near a residential area.
- Road flooding caused by pipeline damage.
- Continuous water supply disruption.

JanSahayak AI can identify potential relationships and suggest an incident cluster.

Each citizen's grievance remains independently identifiable and trackable.

### Important safeguards

- Similarity does not automatically mean duplicate.
- Incident grouping must respect authorization.
- Citizen grievance records must not disappear during grouping.
- Independent resolution and tracking histories must be preserved.

## 5.5 Predictive Intelligence and SLA Risk Agent

The Predictive Intelligence Agent analyzes grievance patterns and operational information to identify potential delays and emerging administrative problems.

### Capabilities

- SLA risk estimation.
- Resolution-duration analysis.
- Workload intelligence.
- Department bottleneck identification.
- Recurrence analysis.
- Geographic complaint patterns.
- Escalation recommendations.
- Proactive warning signals.
- Capacity-aware recommendations.

### Example

If a department has a growing number of unresolved complaints and limited officer availability, the system can identify a possible SLA risk and recommend administrative intervention.

Predictions are advisory and must not be represented as guaranteed outcomes.

## 5.6 Backend Execution and Tool-Calling Agent

This capability connects agent reasoning with actual application operations.

The agentic system can interact with controlled backend tools to support authorized administrative workflows.

### Supported execution areas

- Grievance assignment.
- Department routing.
- Work-order creation.
- Officer workflow management.
- Assignment acceptance.
- Resolution proposal.
- Evidence submission.
- Resolution review.
- Dispute handling.
- Reopening workflows.
- Notification dispatch.
- Administrative event logging.

### Execution principles

1. Validate the requested operation.
2. Check the authenticated actor.
3. Verify role and resource permissions.
4. Validate current grievance state.
5. Execute the authorized operation.
6. Persist the result transactionally.
7. Record the action and relevant metadata.
8. Dispatch external notifications through reliable background workflows.

The AI agent must never bypass backend authorization or directly manipulate protected database state outside approved operations.

---

# 6. Additional Innovation Features

JanSahayak AI includes an extended intelligence layer designed to go beyond traditional grievance portals.

## 6.1 Grievance Intelligence Graph

Connects related information across the grievance ecosystem.

### Graph relationships

- Grievances and incident clusters.
- Citizens and their authorized grievance records.
- Categories and recurring issues.
- Departments and jurisdictions.
- Officers and work orders.
- Geographic areas and complaint patterns.
- Resolution events and supporting evidence.

The objective is to make relationships between public problems easier to understand.

## 6.2 Root Cause Intelligence

Analyzes recurring complaints and historical patterns to generate possible underlying cause hypotheses.

### Capabilities

- Repeated issue detection.
- Category-level recurrence analysis.
- Geographic recurrence patterns.
- Historical resolution comparison.
- Supporting evidence identification.
- Investigation recommendations.

AI-generated root cause hypotheses are advisory and require appropriate investigation.

## 6.3 What-if Policy and Resource Simulator

Helps administrators evaluate potential administrative interventions.

### Example scenarios

- Increasing the number of available officers.
- Reallocating staff between departments.
- Handling a sudden increase in grievances.
- Temporary department capacity reductions.
- Evaluating different resource allocation strategies.

The simulator compares potential workload and operational outcomes.

Simulated results are scenarios, not guaranteed future outcomes.

## 6.4 Proactive Early-Warning System

Identifies patterns that may indicate emerging public problems.

### Signals

- Increasing grievance frequency.
- Unusual category-level complaint spikes.
- Growing unresolved workloads.
- Approaching SLA deadlines.
- Repeated complaints in the same area.
- Potential departmental bottlenecks.

The goal is to help authorities intervene before problems become larger.

## 6.5 Resolution Quality and Recurrence Intelligence

Measures more than whether a grievance has been marked resolved.

### Evaluation dimensions

- Resolution duration.
- Citizen feedback.
- Reopening frequency.
- Repeated complaint patterns.
- Supporting evidence.
- Department performance.
- Resolution history.

## 6.6 Geographic Hotspot Intelligence

Analyzes the geographic distribution of complaints.

### Capabilities

- Area-wise grievance distribution.
- Category-wise hotspot analysis.
- Department-wise geographic patterns.
- Status-based geographic filtering.
- Historical recurrence visualization.

Geographic outputs should be interpreted according to the accuracy of available location data and administrative boundaries.

## 6.7 Cross-Department Coordination

Supports coordinated handling when an issue involves multiple departments.

### Example

A damaged drainage system may require coordination between sanitation, public works and local administration.

The platform supports related-case context, departmental workflows and coordinated action while preserving each department's authorization boundaries.

## 6.8 Evidence-Based Decision Intelligence

Provides supporting information for administrative decisions.

### Evidence sources

- Historical grievances.
- Current grievance details.
- Policy information.
- Incident relationships.
- Work-order history.
- Officer updates.
- Resolution evidence.
- Citizen feedback.

## 6.9 Before-and-After Resolution Evidence

Supports evidence-based review of completed field work.

Officers can submit supporting images and resolution information.

Reviewers can compare submitted evidence and determine whether the reported work meets the relevant requirements.

Image comparison is supporting evidence, not automatic proof of successful resolution.

## 6.10 Transparency and Accountability Intelligence

Provides visibility into the grievance lifecycle.

Citizens and authorized administrators can access appropriate information about:

- Submission.
- Department assignment.
- Officer acceptance.
- Work-order progress.
- Resolution proposal.
- Review decisions.
- Disputes.
- Reopening.
- Final status.

---

# 7. End-to-End Grievance Lifecycle

The platform supports a structured grievance lifecycle.

```mermaid
flowchart TD
    A[Citizen Registration]
    B[Conversational Grievance Intake]
    C[Structured Grievance Draft]
    D[Citizen Confirmation]
    E[Policy and Safety Validation]
    F[Historical RAG Retrieval]
    G[Duplicate and Incident Analysis]
    H[Department Identification]
    I[Authorized Assignment]
    J[Officer Work Order]
    K[Field Execution]
    L[Evidence Submission]
    M[Resolution Proposal]
    N[Human Verification]
    O{Resolution Accepted?}
    P[Grievance Resolved]
    Q[Dispute and Reopening]
    R[Feedback and Quality Intelligence]

    A --> B --> C --> D --> E
    E --> F --> G --> H --> I --> J
    J --> K --> L --> M --> N --> O
    O -->|Yes| P --> R
    O -->|No| Q --> J
```

### Workflow guarantees

- Grievance submission requires appropriate confirmation.
- Assignment is permission-controlled.
- Work orders are tracked independently.
- Resolution proposals are subject to review.
- Reopening and dispute workflows preserve case history.
- External notifications are separated from core transaction execution.

---

# 8. User Roles and Application Modules

JanSahayak AI provides role-oriented application experiences.

## 8.1 Citizen Portal

Citizens can:

- Register and authenticate.
- Submit grievances.
- Use conversational assistance.
- Review grievance drafts.
- Confirm submissions.
- Track complaint progress.
- View relevant updates.
- Submit supporting evidence where authorized.
- Provide feedback.
- Raise disputes or request reopening where supported.

## 8.2 Department Dashboard

Department personnel can:

- Review assigned grievances.
- Access relevant historical context.
- Manage department workloads.
- Assign and coordinate work.
- Monitor pending cases.
- Review SLA risks.
- Coordinate with other departments.
- Access operational intelligence.

## 8.3 Field Officer Portal

Officers can:

- View assigned work orders.
- Accept authorized assignments.
- Update execution progress.
- Submit field evidence.
- Propose resolution.
- Access relevant grievance information.

## 8.4 Administrator Dashboard

Administrators can:

- Monitor grievance statistics.
- Manage administrative configurations.
- Review departmental performance.
- Analyze geographic patterns.
- Access predictive intelligence.
- Review operational bottlenecks.
- Evaluate resource scenarios.
- Monitor system activity.
- Manage authorized governance workflows.

---

# 9. Technology Stack

## Frontend

| Technology | Purpose |
|---|---|
| Next.js | React application framework |
| React | Component-based interface |
| TypeScript | Type safety |
| Tailwind CSS | Styling and responsive layouts |

## Backend

| Technology | Purpose |
|---|---|
| Python | Core backend language |
| FastAPI | REST API framework |
| SQLAlchemy | Database ORM |
| Alembic | Database migrations |
| Pydantic | Data validation |
| LangGraph | Agent orchestration |

## AI and Machine Learning

| Technology | Purpose |
|---|---|
| Gemini | Optional generative AI provider |
| Sentence Transformers | Text embeddings |
| Multilingual embeddings | Cross-language semantic retrieval |
| pgvector | Vector storage and similarity search |
| RAG | Historical evidence retrieval |
| Agent tool calling | Controlled backend execution |

## Database and Infrastructure

| Technology | Purpose |
|---|---|
| PostgreSQL | Primary relational database |
| Neon PostgreSQL | Managed database hosting |
| pgvector | Vector similarity operations |
| Docker | Containerization |
| Redis / background infrastructure | Optional supporting infrastructure where configured |

## Integrations and Observability

| Technology | Purpose |
|---|---|
| Auth0 | Authentication and identity integration |
| Resend | Email delivery |
| Twilio | Communication integrations |
| n8n | External workflow automation |
| Langfuse | Agent tracing and observability |
| OpenTelemetry | Telemetry instrumentation |
| Prometheus | Metrics collection |
| Grafana | Monitoring dashboards |
| GitHub Actions | CI/CD and automated checks |

---

# 10. System Architecture and Project Structure

The project follows a modular frontend/backend architecture.

```text
grievance-addressable-system-hackfusion/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       └── endpoints/
│   │   │
│   │   ├── agents/
│   │   │   ├── adaptive_intake.py
│   │   │   ├── durable_intake.py
│   │   │   ├── assistance.py
│   │   │   ├── hybrid_retrieval.py
│   │   │   ├── local_vector_index.py
│   │   │   ├── vector_search.py
│   │   │   ├── predictive_risk.py
│   │   │   └── district_insights.py
│   │   │
│   │   ├── services/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── infrastructure/
│   │   └── main.py
│   │
│   ├── alembic/
│   └── tests/
│
├── frontend/
│   ├── app/
│   ├── components/
│   ├── hooks/
│   ├── lib/
│   ├── public/
│   └── tests/
│
├── integrations/
│   └── n8n/
│
├── docs/
│
├── .github/
│   └── workflows/
│
├── docker-compose.yml
├── pyproject.toml
├── README.md
└── .gitignore
```

*The tree above is a representative architectural overview; individual folders and modules may evolve as the application develops.*

---

# 11. Database Architecture

PostgreSQL is the primary persistence layer.

The database supports:

- Citizen accounts and identity references.
- Grievance records.
- Department and jurisdiction information.
- Officer assignments.
- Work orders.
- Incident relationships.
- Historical grievance information.
- Evidence metadata.
- Resolution history.
- Notifications.
- Audit events.
- Agent execution metadata.
- Background event processing.

### Vector storage

pgvector supports semantic retrieval of historical grievance information.

### Transactional consistency

Important business operations are designed around database transactions.

Examples include:

- Grievance creation.
- Assignment and work-order creation.
- Resolution proposals.
- Dispute and reopening operations.
- Event creation for asynchronous notification processing.

### Background event processing

The transactional outbox pattern helps separate database state changes from external communication delivery.

This reduces the risk of losing important events when an external provider is temporarily unavailable.

---

# 12. Security, Privacy and Governance

Security is fundamental to a public grievance platform.

## Authentication

- Authenticated citizen and administrative access.
- Identity-provider integration.
- Role-based application access.

## Authorization

- Role-scoped operations.
- Department-level permissions.
- Resource-level authorization.
- Protected administrative workflows.

## Data protection

- Protected citizen information.
- Restricted grievance visibility.
- Controlled evidence access.
- Secret and credential management through environment configuration.

## AI safety

- Human review for sensitive decisions.
- Policy-controlled execution.
- Evidence-grounded recommendations.
- No unrestricted agent access to administrative operations.
- Auditable execution metadata.

## Operational security

- Request validation.
- Controlled webhook callbacks.
- Idempotent event processing.
- Retry and recovery mechanisms.
- Security and dependency scanning.

JanSahayak AI is designed to support responsible AI-assisted governance rather than unrestricted autonomous decision-making.

---

# 13. Notifications and External Workflow Integrations

The platform separates core grievance operations from external notification delivery.

## Email

Resend integration supports transactional communication such as grievance submission receipts and relevant updates.

## SMS and WhatsApp

Twilio integration adapters support communication workflows, subject to provider configuration, permissions and delivery verification.

## n8n automation

n8n supports external workflow automation through controlled events and callbacks.

### Example integration flow

```mermaid
flowchart TD
    A[Authorized Backend Operation]
    B[Database Transaction]
    C[Outbox Event]
    D[Background Worker]
    E[Integration Adapter]
    F[External Provider]
    G[Delivery Result]
    H[Event Status Update]

    A --> B --> C --> D --> E --> F
    F --> G --> H
```

### Reliability mechanisms

- Event persistence.
- Idempotency.
- Bounded retries.
- Failure tracking.
- Callback validation.
- Recovery of eligible events.
- Separation of provider acceptance and actual delivery status.

External integrations must be configured and tested before their live delivery capabilities are considered production-verified.

---

# 14. Installation and Local Development

## Prerequisites

Install the following:

- Python 3.11 or compatible supported version.
- Node.js and npm.
- PostgreSQL or a compatible Neon database.
- Git.
- Docker (recommended for supporting infrastructure).

## Step 1: Clone the repository

```bash
git clone https://github.com/gurvekartik6/grievance-addressable-system-hackfusion.git

cd grievance-addressable-system-hackfusion
```

## Step 2: Backend setup

Create a virtual environment:

```bash
python -m venv .venv
```

Activate on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Activate on Linux/macOS:

```bash
source .venv/bin/activate
```

Install backend dependencies using the repository's configured dependency manager and lockfile.

For a pip-compatible requirements file:

```bash
pip install -r requirements.txt
```

Create the backend environment configuration:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Update the environment variables using your actual credentials.

Start the backend:

```bash
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend:

```text
http://127.0.0.1:8000
```

API documentation, if enabled:

```text
http://127.0.0.1:8000/docs
```

## Step 3: Frontend setup

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create the frontend environment file:

```bash
cp .env.example .env.local
```

Start the development server:

```bash
npm run dev
```

Frontend:

```text
http://localhost:3000
```

## Step 4: Database setup

Configure the PostgreSQL connection string in the backend environment.

Example format:

```env
DATABASE_URL=postgresql+psycopg://USERNAME:PASSWORD@HOST:5432/DATABASE
```

Use the database migration commands supported by the current repository configuration to initialize or upgrade the schema.

Do not run production migrations without reviewing the migration plan and taking an appropriate backup.

---

# 15. Environment Configuration

Environment variable names must match the application's actual settings definitions.

A representative configuration includes:

```env
# Application
APP_NAME=JanSahayak AI
ENVIRONMENT=development
DEBUG=false

# Database
DATABASE_URL=

# AI
GEMINI_API_KEY=

# Authentication
AUTH0_DOMAIN=
AUTH0_CLIENT_ID=
AUTH0_CLIENT_SECRET=
AUTH0_AUDIENCE=

# Email
RESEND_API_KEY=
RESEND_FROM_EMAIL=
RESEND_WEBHOOK_SECRET=

# Communication
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=

# Agent Observability
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=

# Frontend
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

**Security requirements:**

- Never commit `.env` or `.env.local`.
- Never expose private API keys through frontend variables.
- Use separate credentials for development and production.
- Configure webhook secrets independently.
- Rotate credentials if accidentally exposed.
- Do not place real citizen information in public demonstrations.

Not every listed integration is required to start the core application.

---

# 16. Deployment Architecture

The intended deployment architecture separates frontend hosting, backend execution and database infrastructure.

| Component | Deployment |
|---|---|
| Frontend | Vercel |
| Backend API | Render |
| Database | Neon PostgreSQL |
| Background workers | Dedicated backend worker service |
| Workflow automation | Configured n8n instance |
| AI observability | Configured Langfuse instance |

### Deployment responsibilities

**Vercel**
- Frontend hosting.
- Build and deployment.
- Environment configuration.
- HTTPS.

**Render**
- FastAPI backend.
- Background worker processes.
- Runtime environment variables.
- Health checks.

**Neon**
- Managed PostgreSQL.
- Persistent application data.
- Vector database capabilities.

### Production deployment checklist

- Configure production environment variables.
- Verify database connectivity.
- Apply reviewed database migrations.
- Configure CORS and trusted origins.
- Verify authentication callbacks.
- Configure background workers.
- Configure provider credentials.
- Verify webhook signatures.
- Verify notification delivery.
- Check application logs.
- Verify frontend/backend revision compatibility.
- Run production smoke tests.

---

# 17. Testing and Quality Assurance

Testing covers backend operations, database behavior, agent workflows, frontend functionality and integration boundaries.

### Backend testing

```bash
pytest
```

### Static analysis

```bash
ruff check backend/app/
```

### Frontend testing

```bash
cd frontend
npm test
```

### Frontend type checking

```bash
npx tsc --noEmit
```

### Production build

```bash
npm run build
```

Use the actual test scripts and configuration present in the repository.

### Important testing scenarios

1. Citizen registration.
2. Grievance draft generation.
3. Citizen confirmation.
4. Grievance persistence.
5. Category and policy validation.
6. Sensitive-case handling.
7. Historical grievance retrieval.
8. Duplicate and incident detection.
9. Department assignment.
10. Officer work-order lifecycle.
11. Resolution verification.
12. Dispute and reopening.
13. Notification processing.
14. External provider failures.
15. Webhook signature validation.
16. Worker recovery.
17. Role and resource authorization.
18. Geographic intelligence.
19. Agent trace persistence.
20. Frontend/backend integration.

### Testing philosophy

A passing unit test does not establish complete production integration.

Provider acceptance, browser-based workflows, deployment configuration and end-to-end business operations must be independently verified.

---

# 18. Responsible AI and Human-in-the-Loop Design

JanSahayak AI uses AI to assist public administration, not replace institutional accountability.

The system distinguishes:

- AI-generated recommendations.
- Retrieved historical evidence.
- Policy validation results.
- Authorized backend actions.
- Human approval.
- Official resolution decisions.

This distinction is essential in public-sector applications.

AI must not independently make legally consequential determinations, bypass administrative authorization or silently close protected grievances.

The platform aims to make administrative decisions more informed, explainable and accountable.

---

# 19. Expected Impact

## For citizens

- Easier grievance registration.
- Conversational access.
- Improved transparency.
- Better tracking.
- Reduced information repetition.
- More meaningful progress updates.

## For government departments

- Better complaint categorization.
- Reduced manual information processing.
- Historical case intelligence.
- Improved workload visibility.
- Better incident grouping.
- More informed resource allocation.

## For field officers

- Structured work orders.
- Better assignment visibility.
- Relevant historical context.
- Evidence-based resolution workflows.

## For administrators

- Predictive operational intelligence.
- Geographic grievance patterns.
- Department bottleneck identification.
- Root cause hypotheses.
- Resource simulation.
- Proactive intervention opportunities.

## For governance

- Improved accountability.
- More structured public feedback.
- Better operational transparency.
- Evidence-supported administrative decisions.

---

# 20. Future Roadmap

Potential future improvements include:

- More robust multilingual voice interaction and speech evaluation.
- Expanded GIS and jurisdiction intelligence.
- Improved predictive model calibration.
- Advanced cross-department dependency management.
- Enhanced citizen accessibility.
- Larger-scale historical retrieval evaluation.
- Richer public observability dashboards.
- Advanced resolution evidence analysis.
- Expanded administrative analytics.
- Secure integration with additional government service systems.
- Large-scale performance and resilience testing.

---

# 21. Project Status

JanSahayak AI has a substantial implementation covering its core agentic architecture, grievance workflows, historical retrieval, incident intelligence, predictive analysis, backend execution and administrative capabilities.

The project also includes automated tests, deployment configuration and integration infrastructure.

Some external provider integrations and public acceptance requirements require independent live verification before they can be claimed as fully operational.

The project should therefore be evaluated through both implementation evidence and end-to-end execution evidence.

---

# 22. Why JanSahayak AI?

Traditional grievance portals primarily answer:

**"Where is my complaint?"**

JanSahayak AI aims to answer much more:

- What exactly is the citizen reporting?
- Has this problem happened before?
- Are other citizens reporting the same incident?
- Which department should handle it?
- Is the department likely to miss its SLA?
- Are there recurring problems in this area?
- What resources could improve resolution?
- Has the reported work actually been completed?
- What evidence supports the administrative decision?
- What can authorities do before the problem becomes worse?

This is the transition from a conventional complaint portal to an intelligent grievance intelligence and governance platform.

---

# 23. Repository and Resources

**GitHub Repository**

https://github.com/gurvekartik6/grievance-addressable-system-hackfusion

**Live Application**

https://grievance-addressable-system-hackfu.vercel.app/

**Hackfusion Problem Statement**

https://hackfusion.in/problem-statement

---

# 24. Conclusion

JanSahayak AI represents an attempt to bring together agentic AI, historical intelligence, predictive analytics, workflow automation and responsible governance into a single public grievance ecosystem.

By connecting citizens, departments, field officers and administrators through an intelligent workflow architecture, the platform aims to move grievance management beyond complaint registration and towards proactive, evidence-based resolution.

**JanSahayak AI — Making Governance More Intelligent, Accessible, Transparent and Accountable.**

<p align="center">
  <strong>Built with the vision of empowering citizens through intelligent public service delivery.</strong>
</p>