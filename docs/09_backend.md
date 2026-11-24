# JanSahayak AI --- Backend Architecture and Internal Module Design

**Version:** 1.0 · **Status:** Proposed implementation architecture

## 1. Goals

Define a maintainable backend that owns domain invariants, isolates AI
orchestration from business persistence, and supports reliable
asynchronous processing.

## 2. Recommended architecture

Start with a modular monolith: - FastAPI application for HTTP APIs. -
PostgreSQL as source of truth. - SQLAlchemy 2.x and Alembic. - Pydantic
v2 contracts. - LangGraph for bounded agent workflow. - Separate worker
process for outbox and long-running tasks. - Private S3-compatible
object storage. - Langfuse + OpenTelemetry. - Redis only for a measured
need.

Do not split into microservices until scale/team ownership or
operational requirements justify it.

## 3. Module boundaries

``` mermaid
flowchart TB
    API[FastAPI Routes] --> APP[Application Services]
    APP --> ID[Identity and Access]
    APP --> GR[Grievance]
    APP --> EV[Evidence]
    APP --> PO[Policy]
    APP --> RV[Review and Decision]
    APP --> OP[Assignment and Operations]
    APP --> SLA[SLA and Escalation]
    APP --> DS[Dispute and Resolution]
    APP --> CM[Communication]
    APP --> WF[Workflow Runtime]
    WF --> LG[LangGraph Orchestration]
    LG --> TOOLS[Allowlisted Domain Tools]
    TOOLS --> APP
    APP --> DB[(PostgreSQL)]
    APP --> OUT[Transactional Outbox]
    OUT --> WK[Background Workers]
    WK --> LG
    WK --> OBJ[(Private Object Storage)]
```

## 4. Suggested repository structure

``` text
jansahayak-ai/
  apps/
    api/
      main.py
      dependencies.py
      routers/
    worker/
      main.py
      consumers/
  src/
    jansahayak/
      shared/
        config.py
        errors.py
        security.py
        observability.py
      modules/
        identity/
        reference_data/
        policy/
        grievance/
        evidence/
        intelligence/
        review/
        assignment/
        work_orders/
        sla/
        disputes/
        communication/
        workflow/
        audit/
        historical_data/
      agents/
        graph.py
        state.py
        nodes/
        tools/
        prompts/
        schemas/
      infrastructure/
        database/
        storage/
        llm/
        embeddings/
        outbox/
  migrations/
  tests/
    unit/
    integration/
    contract/
    e2e/
    evaluation/
  scripts/
  docs/
  infra/
  .env.example
  pyproject.toml
  Dockerfile
  compose.yaml
  README.md
```

## 5. Layering within each module

-   **API layer:** HTTP parsing, auth dependency, response mapping.
-   **Application layer:** use cases/commands and transaction
    coordination.
-   **Domain layer:** entities, value objects, invariants, state
    transitions.
-   **Infrastructure layer:** SQLAlchemy repositories, providers, object
    storage, messaging.

Avoid business logic in route handlers and ORM model hooks. Repositories
are internal implementation details; agents call application-service
tools, not repositories.

## 6. Transaction and unit-of-work pattern

A command handler should: 1. Load aggregate and required
reference/policy snapshots. 2. Authorize actor and resource scope. 3.
Validate expected version and allowed transition. 4. Apply domain
operation. 5. Persist aggregate and append-only history/audit. 6. Write
outbox event. 7. Commit atomically. 8. Return a DTO.

Do not hold a database transaction open while calling LLMs, object
storage, or notification providers.

## 7. Domain service examples

-   `GrievanceRegistrationService.confirm_draft(...)`
-   `GrievanceLifecycleService.transition(...)`
-   `PolicyEvaluationService.evaluate(...)`
-   `EvidenceService.finalize_upload(...)`
-   `DuplicateCandidateService.create_candidate(...)`
-   `ReviewService.record_decision(...)`
-   `AssignmentService.assign_work(...)`
-   `CoordinationService.create_plan(...)`
-   `SlaService.evaluate_due_state(...)`
-   `DisputeService.create_dispute(...)`
-   `WorkflowRecoveryService.reconcile(...)`

Each method has typed input/output, authorization context, transaction
boundary, and idempotency requirements.

## 8. Persistence strategy

-   PostgreSQL is authoritative.
-   pgvector stores derived embeddings initially.
-   Separate operational and historical schemas/tables.
-   Outbox is the integration backbone.
-   Audit and status history are append-only.
-   Object storage stores binaries; DB stores metadata.
-   Use migrations for every schema change.
-   Use explicit version fields for mutable aggregates.
-   Use indexes based on measured queue and lookup patterns.

## 9. Background workers

Initial worker responsibilities: - Outbox publisher. - Event
consumers. - AI enrichment workflow. - Evidence scanning and
OCR/vision. - SLA evaluator. - Notification delivery. - Workflow
recovery/reconciliation. - Embedding generation and refresh.

Worker requirements: - Idempotent processing. - Bounded retries with
jitter. - Lease/lock expiry. - Poison-message quarantine. -
Dead-letter/manual recovery. - Correlation IDs. - Graceful shutdown. -
Backpressure and concurrency limits.

## 10. Configuration and secrets

-   Typed settings from environment/secret manager.
-   `.env.example` contains names and safe placeholders only.
-   Never commit `.env`, credentials, or provider keys.
-   Separate dev/test/staging/prod configurations.
-   Validate required configuration at startup.
-   Fail readiness when critical dependencies are unavailable; liveness
    should reflect process health.

## 11. Error handling and observability

Use typed domain errors mapped to stable API codes. Include correlation
IDs. Log structured metadata, not raw PII or complaint payloads. Trace
API → application service → outbox → worker → graph nodes. Avoid logging
private chain-of-thought.

## 12. Dependency direction

-   Domain layer depends on neither FastAPI nor SQLAlchemy.
-   Application layer depends on domain abstractions.
-   Infrastructure implements repository/provider interfaces.
-   API depends on application services.
-   Agent nodes depend on typed tools/application interfaces.
-   No circular module dependencies.
-   Shared modules remain small; do not create a giant "utils" package.

## 13. Quality gates

-   Type checking.
-   Formatting/linting.
-   Unit and integration tests.
-   Migration checks.
-   Dependency/security scans.
-   OpenAPI diff.
-   Container build.
-   Secret scan.
-   Evaluation suite for AI components.
-   Minimum coverage thresholds should be set after baseline
    measurement, with critical domain logic tested comprehensively.

## 14. Definition of done

-   [ ] Module ownership and dependency rules documented.
-   [ ] API routes thin; use cases in application layer.
-   [ ] Domain invariants tested independently.
-   [ ] No agent direct database writes.
-   [ ] Transactions do not include network calls.
-   [ ] Outbox worker is idempotent and recoverable.
-   [ ] Configuration and secrets handled safely.
-   [ ] Traces correlate synchronous and asynchronous work.

## 15. Next artifact

**Infrastructure, DevOps, Deployment and CI/CD Design.**
