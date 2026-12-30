# JanSahayak AI --- Master Architecture and Project README

**Project:** HackFusion 4.0\
**Product:** JanSahayak AI\
**Document version:** 1.0\
**Status:** Consolidated design baseline

## 1. Product overview

JanSahayak AI is an agentic public-service operations platform designed
to help citizens submit grievances in Marathi, Hindi, and English, and
help authorized teams understand, investigate, coordinate, and track
public-service issues.

It extends beyond complaint registration through evidence retrieval,
related-issue discovery, risk and SLA intelligence, human review,
cross-department work coordination, dispute handling, and accountable
workflow execution.

**Positioning:** From grievance management to intelligent public-service
operations.

This repository's design documents describe a target architecture. They
do not imply that all capabilities have been implemented or validated.

## 2. Non-negotiable principles

1.  Citizen confirms the draft before registration.
2.  Confirmed grievance registration does not depend on LLM
    availability.
3.  Category master and deterministic policy override model output.
4.  Sensitive and identity-hiding cases require human review and cannot
    be AI-auto-closed.
5.  Similar grievances are never silently merged or automatically
    rejected.
6.  Evidence and recommendations carry provenance and uncertainty.
7.  Protected actions are authorized, idempotent, transactional, and
    audited.
8.  Cross-department dependencies block completion until satisfied.
9.  Uncertain side effects are reconciled before retry.
10. Synthetic data is never presented as verified real-world evidence.
11. Public traces and dashboards contain no PII or precise citizen
    location.
12. No private chain-of-thought is exposed.

## 3. Target architecture

``` mermaid
flowchart TB
    CIT[Citizen Portal] --> API[FastAPI Application]
    OFF[Officer/Admin Workspace] --> API
    API --> AUTH[Identity and Authorization]
    API --> DOM[Domain Modules]
    DOM --> PG[(PostgreSQL + pgvector)]
    DOM --> OUT[Transactional Outbox]
    DOM --> OBJ[(Private Object Storage)]
    OUT --> WORKER[Background Workers]
    WORKER --> LG[LangGraph Supervisor]
    LG --> AG[Bounded Agent Nodes]
    AG --> TOOLS[Allowlisted Domain Tools]
    TOOLS --> DOM
    WORKER --> EXT[Approved AI/Voice Providers]
    API --> OBS[OpenTelemetry + Langfuse]
    WORKER --> OBS
```

## 4. Technology baseline

  -----------------------------------------------------------------------
  Layer                               Proposed technology
  ----------------------------------- -----------------------------------
  Frontend                            Next.js, React, TypeScript,
                                      Tailwind CSS

  Backend                             Python, FastAPI, Pydantic,
                                      SQLAlchemy, Alembic

  Agent orchestration                 LangGraph, LangChain where useful

  LLM                                 Gemini/OpenAI provider behind an
                                      abstraction; validate selection

  Voice                               Sarvam STT/TTS candidate; validate
                                      language quality, terms, and
                                      latency

  Embeddings                          BGE-M3 candidate; validate
                                      Marathi/Hindi/English retrieval

  Database                            PostgreSQL + pgvector

  Object storage                      S3-compatible storage / MinIO
                                      locally

  Workflow                            PostgreSQL outbox + workers
                                      initially; Temporal if justified

  Cache                               Redis only when needed

  Observability                       Langfuse, OpenTelemetry,
                                      Prometheus/Grafana as needed

  Security                            OIDC/OAuth2, RBAC/ABAC, encryption,
                                      allowlisted tools

  DevOps                              Docker, GitHub Actions; Kubernetes
                                      only when justified

  Testing                             Pytest, HTTPX, Playwright, Locust
  -----------------------------------------------------------------------

These are proposed choices, not proof of vendor compatibility, pricing,
or production suitability. Validate provider capabilities and
data-processing terms before integration.

## 5. Agent roles

1.  Conversation.
2.  Classification.
3.  Retrieval.
4.  Duplicate detection.
5.  Risk intelligence.
6.  Verification.
7.  Policy.
8.  Decision.
9.  Human review.
10. Assignment.
11. Execution.
12. Follow-up.
13. Deterministic LangGraph supervisor.

Not every role is an LLM agent. Policy, SLA arithmetic, authorization,
state transitions, dependency checks, and execution permissions are
deterministic services.

## 6. Product capability scope

The target scope includes 22 features across: - Citizen/service
intelligence. - Grievance intelligence. - Root-cause and predictive
intelligence. - Decision/resource intelligence. - Autonomous
operations. - Resolution intelligence. - Evidence/accountability. -
Platform reliability.

See `01_Product_Feature_Specification.md` for detailed requirements and
acceptance criteria.

## 7. Data and synthetic-data disclaimer

The current synthetic source dataset includes: - 30 category/subcategory
master records. - 800 historical grievance records. - 20 department
directory records.

Join relationships: - Historical grievance `category_id` → category
master `category_id`. - Historical grievance `department_id` →
department directory `department_id`. - Category master
`responsible_department_id` → department directory `department_id`.

Verify exact source column types and identifiers before migration.
Preserve source IDs and import each CSV separately.

These records are synthetic and must not be described as official
government data, verified incidents, real contacts, official SLA
commitments, actual budgets, or validated infrastructure history.
Placeholder contact details are non-operational and must never be
contacted.

## 8. Repository structure proposal

``` text
jansahayak-ai/
  frontend/
  backend/
    apps/
      api/
      worker/
    src/jansahayak/
      modules/
      agents/
      infrastructure/
    migrations/
    tests/
  data/
    source/             # synthetic source files; never production PII
    processed/
  docs/
    01_Product_Feature_Specification.md
    02_User_Journeys_and_Real_World_Scenario_Design.md
    03_Domain_Model_ERD_and_Database_Design.md
    04_API_Contracts_and_Event_Schema_Design.md
    05_Agent_Architecture_and_LangGraph_Workflow_Design.md
    06_AI_ML_RAG_Knowledge_Graph_and_Predictive_Intelligence.md
    07_Security_Privacy_Access_Control_and_Threat_Model.md
    08_Frontend_UX_UI_Architecture_and_Design_System.md
    09_Backend_Architecture_and_Internal_Module_Design.md
    10_Infrastructure_DevOps_Deployment_and_CICD.md
    11_Testing_Strategy_Quality_Engineering_and_Reliability.md
    12_Implementation_Roadmap_Milestones_and_DOD.md
    13_Hackathon_Demo_Plan_Evaluation_and_Presentation_Guide.md
    14_Master_Architecture_and_Project_README.md
  infra/
  scripts/
  .env.example
  README.md
```

## 9. Documentation index

  -----------------------------------------------------------------------
  \#                      File                    Purpose
  ----------------------- ----------------------- -----------------------
  01                      Product Feature         22 capabilities,
                          Specification           requirements,
                                                  acceptance criteria

  02                      User Journeys and       Roles, flows, 24
                          Real-World Scenario     scenarios, state models
                          Design                  

  03                      Domain Model, ERD and   Bounded contexts,
                          Database Design         entities, PostgreSQL
                                                  design

  04                      API Contracts and Event REST endpoints, errors,
                          Schema Design           events, idempotency

  05                      Agent Architecture and  Agent roles, graph
                          LangGraph Workflow      state, routing, human
                          Design                  review

  06                      AI/ML, RAG, Knowledge   Retrieval, graph,
                          Graph and Predictive    anomaly, root-cause,
                          Intelligence            forecast

  07                      Security, Privacy,      RBAC/ABAC, privacy,
                          Access Control and      threat mitigations
                          Threat Model            

  08                      Frontend UX/UI          Screens, navigation,
                          Architecture and Design accessibility, frontend
                          System                  structure

  09                      Backend Architecture    Modular monolith,
                          and Internal Module     layering, workers,
                          Design                  transactions

  10                      Infrastructure, DevOps, Environments,
                          Deployment and CI/CD    containers, pipelines,
                                                  backup

  11                      Testing Strategy,       Test pyramid, AI
                          Quality Engineering and evaluation, reliability
                          Reliability             gates

  12                      Implementation Roadmap, Phased delivery and
                          Milestones and DoD      exit criteria

  13                      Hackathon Demo Plan and Demo scenarios, scoring
                          Evaluation Guide        alignment, submission

  14                      Master Architecture and Consolidated entry
                          Project README          point and project
                                                  conventions
  -----------------------------------------------------------------------

## 10. Recommended implementation order

1.  Validate dataset source contracts and project assumptions.
2.  Create repository and reproducible local environment.
3.  Implement identity, reference data, and deterministic policy.
4.  Implement citizen draft confirmation and grievance registration.
5.  Add status history, audit, idempotency, and outbox.
6.  Add officer review and assignments.
7.  Add LangGraph enrichment and historical RAG asynchronously.
8.  Add work orders, dependencies, SLA, and notifications.
9.  Add duplicate candidates, graph, root-cause evidence, and analytics.
10. Add disputes, workflow recovery, and operator controls.
11. Complete security, accessibility, performance, and recovery tests.
12. Prepare synthetic-data demo and sanitized observability trace.

## 11. Local development quick start (target)

Exact commands depend on the final repository and package manager. The
intended developer flow is:

1.  Install supported Python and Node.js versions.
2.  Copy `.env.example` to a local ignored `.env`.
3.  Start PostgreSQL with pgvector and MinIO using Docker Compose.
4.  Install backend dependencies.
5.  Run Alembic migrations.
6.  Import and validate synthetic reference/history CSVs.
7.  Start FastAPI and worker processes.
8.  Install frontend dependencies and start Next.js.
9.  Run unit, integration, contract, and E2E tests.

Do not place real provider keys or production credentials in the
repository.

## 12. Definition of project readiness

A hackathon-ready build must demonstrate: - Citizen-confirmed
registration. - Deterministic sensitive-category policy gate. - Human
review. - Evidence-backed retrieval with source IDs. - Non-destructive
duplicate candidate handling. - At least one cross-department work-order
dependency. - Audit and sanitized observability trace. - LLM outage
fallback that preserves registration. - Synthetic data disclaimer and
reproducible setup.

Production readiness additionally requires legal/privacy review, real
identity and jurisdiction model, operational integrations approved by
relevant authorities, threat assessment, retention policy, disaster
recovery, load testing, and formal acceptance.

## 13. Known open decisions

-   Exact CSV schema and source identifier types.
-   Category/subcategory hierarchy and mandatory fields.
-   Jurisdiction model.
-   Citizen authentication method.
-   Identity-hiding visibility rules.
-   SLA start/pause/stop rules.
-   Evidence retention and deletion.
-   Provider selection and data-processing terms.
-   Model evaluation thresholds.
-   Public trace publication process.
-   Deployment region and recovery objectives.

## 14. Final engineering rule

Build a trustworthy operational workflow first. Add agentic intelligence
only where it improves a defined decision, and keep every recommendation
subordinate to evidence, deterministic policy, human authority, and
auditable execution.
