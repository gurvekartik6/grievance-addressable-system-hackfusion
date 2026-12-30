# JanSahayak AI --- Implementation Roadmap, Milestones and Definition of Done

**Version:** 1.0 · **Status:** Proposed delivery plan

## 1. Delivery strategy

Build a reliable vertical slice first, then expand intelligence and
operational capabilities. The 22 product features remain the target
scope, but delivery should be phased so the core grievance workflow is
dependable before advanced analytics are presented.

Do not interpret phases as permission to skip security, tests, or
engineering practices.

## 2. Delivery principles

-   PostgreSQL remains source of truth.
-   Implement modular monolith before microservices.
-   Citizen registration must work without LLM availability.
-   Implement deterministic policy before agent autonomy.
-   Every protected action is audited and idempotent.
-   Use synthetic data in development/demo.
-   Introduce advanced infrastructure only when justified.
-   Each milestone ends with working software, tests, documentation, and
    demo evidence.

## 3. Workstreams

1.  Product and domain.
2.  Backend/API and persistence.
3.  Agent workflow and AI/ML.
4.  Frontend and accessibility.
5.  Security and privacy.
6.  Infrastructure and observability.
7.  Testing and demo readiness.

## 4. Phased roadmap

### Phase 0 --- Requirements and dataset validation

Deliverables: - Review all 14 design artifacts. - Inspect exact CSV
headers, identifiers, nulls, row counts, and joins. - Confirm category
hierarchy and source-to-internal ID mapping. - Confirm demo roles and
jurisdiction assumptions. - Create threat/assumption/decision registers.

Exit criteria: - No unresolved source identifier assumptions in
migration plan. - Product and scenario scope accepted. - Synthetic data
limitations visible.

### Phase 1 --- Engineering foundation

Deliverables: - Repository structure and coding standards. - FastAPI
app, Next.js app, PostgreSQL/pgvector. - Docker Compose local
environment. - Alembic migrations and CI. - OIDC/auth abstraction and
scoped authorization baseline. - Structured logging, trace/correlation
IDs.

Exit criteria: - Clean setup from README. - CI passes. -
Health/readiness works. - Secrets are not committed.

### Phase 2 --- Reference data and grievance core

Deliverables: - Category and department imports with provenance. -
User/profile and role scope. - Draft intake and citizen confirmation. -
Grievance registration, tracking reference, status history. -
Idempotency and transactional outbox. - Citizen case list/detail.

Exit criteria: - Registration works with AI disabled. - Duplicate retry
does not create duplicate case. - Status history and audit are persisted
transactionally.

### Phase 3 --- Policy and human review

Deliverables: - Versioned category policy. - Sensitive/identity-hiding
gates. - Deterministic policy evaluation. - Review queue and human
decision. - Optimistic concurrency. - Protected transaction rollback
tests.

Exit criteria: - Sensitive cases cannot auto-close. - Policy unavailable
blocks protected actions. - Unauthorized and stale decisions are
rejected.

### Phase 4 --- Agent workflow and historical RAG

Deliverables: - LangGraph supervisor and typed state. - Classification
and retrieval nodes. - Historical corpus and embeddings. - Evidence
packages and Langfuse traces. - Human interrupt/resume.

Exit criteria: - Agent workflow never writes directly to DB. - Evidence
references are reproducible. - Model failure does not affect registered
grievance. - Traces are sanitized.

### Phase 5 --- Operations and coordination

Deliverables: - Assignments and officer queues. - Work orders and
dependencies. - SLA evaluation and escalation. - Notifications with
retries. - Cross-department coordination workflow.

Exit criteria: - Mandatory dependencies block completion. - Retry and
uncertain action reconciliation tested. - Department scope enforced.

### Phase 6 --- Advanced intelligence

Deliverables: - Duplicate candidate detection. - Grievance graph. -
Root-cause evidence packages. - Anomaly alerts. - Recurrence
candidates. - What-if simulator. - Budget estimate only when approved
rates exist. - Infrastructure forecast remains disabled until adequate
data is supplied.

Exit criteria: - Each capability exposes evidence, uncertainty, and
limitations. - Human review gates exist. - AI evaluation results
recorded.

### Phase 7 --- Dispute, recovery and operational hardening

Deliverables: - Citizen dispute and authorized reopening. - Workflow
checkpoint/recovery. - Dead-letter/manual recovery console. - Security
hardening and privacy testing. - Load, accessibility, backup/restore
exercises.

Exit criteria: - SC-01 to SC-24 acceptance suite passes. - Critical
reliability/security gates pass.

### Phase 8 --- Demo and submission

Deliverables: - Synthetic dataset seeded. - Three polished demo
scenarios. - Public sanitized Langfuse trace. - README and architecture
diagrams. - 2--5 minute demo video. - Evaluation mapping and submission
checklist.

Exit criteria: - Reproducible demo from documented steps. - No real
external department contacts. - No PII in public artifacts. - All claims
match demonstrated behavior.

## 5. Priority model

**P0:** Citizen confirmation, registration, policy gates, audit, RBAC,
idempotency, core status history.

**P1:** Officer review, assignment, work orders, SLA, RAG,
observability, notification retry.

**P2:** Duplicate candidates, coordination, dispute/reopening, recovery
console.

**P3:** Graph intelligence, root-cause hypotheses, anomaly detection,
simulations, advanced forecasting (data-dependent).

All features remain in the target product scope; priority controls
sequencing, not product ambition.

## 6. Milestone management

For each milestone record: - Goal and scope. - Owner. - Dependencies. -
Acceptance criteria. - Tests and evidence. - Risks and open decisions. -
Demo state. - Git commit/tag. - Remaining work.

Use small vertical slices rather than building all backend tables, then
all APIs, then all UI.

## 7. Definition of done for every feature

A feature is done only when: - Product behavior is documented. -
API/domain contracts are typed. - Authorization and policy rules are
enforced server-side. - Failure behavior is defined. -
Unit/integration/contract tests pass. - Observability and audit are
present where required. - UI handles loading, empty, error, and
permission states. - Accessibility and localization requirements are
met. - Documentation and demo evidence are updated. - No unsupported AI
claims are made.

## 8. Risk register

  -----------------------------------------------------------------------
  Risk                    Impact                  Mitigation
  ----------------------- ----------------------- -----------------------
  Synthetic data mistaken Misleading demo/claims  Visible disclaimers and
  for real evidence                               provenance

  Over-agentization       Complexity and          Deterministic services;
                          unreliability           bounded LLM roles

  Policy encoded in       Unsafe actions          Deterministic policy
  prompts                                         service

  Scope too large for     Incomplete vertical     Phase and prioritize
  hackathon               slice                   

  Marathi quality poor    Citizen usability       Human-reviewed
                                                  evaluation set

  Provider outage         Broken workflow         Async enrichment and
                                                  fallback

  PII in traces           Privacy breach          Sanitization and
                                                  synthetic demo

  Uncertain side effect   Duplicate operations    Reconciliation and
  retried                                         idempotency

  Forecast without data   False confidence        Explicit unavailable
                                                  state
  -----------------------------------------------------------------------

## 9. Next artifact

**Hackathon Demo Plan, Evaluation Mapping and Presentation Guide.**
