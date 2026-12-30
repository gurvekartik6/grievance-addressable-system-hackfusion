# JanSahayak AI --- Testing Strategy, Quality Engineering and Reliability Plan

**Version:** 1.0 · **Status:** Proposed verification baseline

## 1. Quality objectives

Verify that JanSahayak AI preserves grievance integrity, enforces policy
and authorization, handles AI uncertainty safely, and recovers from
failures without duplicate side effects.

Testing must cover deterministic business logic separately from
probabilistic AI quality.

## 2. Test pyramid

1.  Unit tests --- domain rules, validators, state transitions, policy.
2.  Integration tests --- PostgreSQL, outbox, storage, API, workers.
3.  Contract tests --- OpenAPI, Pydantic schemas, event compatibility.
4.  Workflow tests --- LangGraph paths, checkpoints, human handoffs.
5.  E2E tests --- citizen, officer, department, district journeys.
6.  AI evaluation --- retrieval, classification, duplicates,
    multilingual extraction.
7.  Non-functional tests --- load, security, accessibility, resilience,
    restore.

## 3. Critical business invariants

-   No grievance is registered before citizen confirmation.
-   Repeated idempotent request does not create duplicate grievance.
-   AI/LLM failure does not undo committed registration.
-   Category master governs sensitivity, identity hiding, and
    auto-resolution.
-   Sensitive/identity-hiding cases are human-reviewed and never
    AI-auto-closed.
-   No automatic grievance rejection or silent merging.
-   All status transitions have history and actor.
-   Cross-department dependencies block completion until satisfied.
-   Citizen dispute preserves prior resolution.
-   Similarity alone cannot reopen a case.
-   Protected actions fail closed if policy is unavailable.
-   Stale updates cannot overwrite newer state.
-   Audit failure rolls back protected state change.
-   Uncertain external side effects are reconciled before retry.
-   PII is absent from public traces and unauthorized dashboards.

## 4. Scenario-based acceptance suite

Implement automated tests for SC-01 through SC-24 from the User Journeys
artifact. Each scenario should have: - Given/When/Then acceptance
statement. - Fixture and data provenance. - Actor and permission
scope. - Expected state transition. - Expected audit/outbox events. -
Failure/alternate path. - Privacy assertions.

## 5. Unit testing

Test: - Category mapping and policy decisions. - SLA date arithmetic and
boundary conditions. - State transition matrix. - Idempotency hash
behavior. - Duplicate pair canonicalization. - Dependency graph
acyclicity. - Assignment constraint evaluation. - Risk/anomaly
calculations. - Redaction and response serialization. - Pydantic schema
validation. - Event envelope validation.

Use deterministic clocks and seeded randomness where relevant.

## 6. Integration testing

Use disposable PostgreSQL with pgvector extension: - Migration up/down
on clean DB. - Foreign keys and unique constraints. - Transaction
rollback when audit insert fails. - Outbox commit atomicity. - Outbox
at-least-once delivery and consumer deduplication. - Concurrent
aggregate version update. - Object storage upload lifecycle and access
control. - Worker crash and restart. - Checkpoint persistence and
resume. - Notification retry isolation.

Avoid mocking the database for tests whose purpose is to verify database
constraints.

## 7. API and contract testing

-   Request/response schema tests.
-   OpenAPI snapshot/diff.
-   Authenticated/unauthenticated route tests.
-   Citizen ownership and staff scope tests.
-   Error code stability.
-   Idempotency replay and mismatch.
-   Pagination and filter allowlist.
-   Rate limiting.
-   Event schema backward compatibility.
-   No internal fields in public responses.

## 8. AI evaluation

### Classification

-   Labeled examples by language/category.
-   Macro-F1 and per-class precision/recall.
-   Confusion matrix.
-   Confidence calibration.
-   Sensitive-category false-negative analysis.

### Retrieval

-   Human-labeled relevant historical records.
-   Recall@k, precision@k, MRR/nDCG.
-   Language and category slices.
-   PII leakage and irrelevant retrieval checks.

### Duplicate candidates

-   Reviewed positive/negative pairs.
-   Precision/recall and false-positive cost.
-   Threshold calibration.
-   Locality/time signal ablation.

### Voice and extraction

-   Word error rate where transcripts can be labeled.
-   Field-level extraction accuracy.
-   Marathi/Hindi/English slices.
-   Citizen correction rate.
-   Failure/low-confidence behavior.

Do not use the synthetic 800-row dataset as evidence of real-world
predictive validity. Report sample size and limitations.

## 9. Workflow and agent testing

-   Graph branch coverage.
-   Every policy gate path.
-   Human interrupt/resume.
-   Model timeout and invalid structured output.
-   Retrieval unavailable.
-   Tool denied.
-   Checkpoint version mismatch.
-   Duplicate event delivery.
-   Worker restart.
-   Reconciliation of uncertain external result.
-   Prompt-injection test corpus.
-   No unauthorized tool execution.

## 10. Security and privacy testing

-   IDOR across citizen accounts.
-   Department/jurisdiction boundary tests.
-   Sensitive-case masking.
-   Identity unmask authorization.
-   File upload malicious/oversized/wrong MIME.
-   Prompt injection in complaint and OCR.
-   PII scan of logs/traces/events.
-   Secret scanning.
-   Dependency/container scanning.
-   Audit immutability and restricted access.
-   CSRF/CORS/session tests.

## 11. Performance and resilience

Measure: - Citizen registration p50/p95/p99. - Officer queue query
latency. - Database connection saturation. - Worker throughput and queue
age. - Outbox lag. - LLM provider latency and failure rate. - Vector
search latency and recall. - Evidence upload/processing duration.

Targets must be set after baseline measurements and demo load
expectations. Run: - Load tests with realistic role and queue
distribution. - Burst intake tests. - Provider outage test. - Database
connection saturation test. - Worker kill/restart test. - Notification
outage test. - Backup restore test.

## 12. Accessibility and UX testing

-   Keyboard-only flows.
-   Screen reader labels and announcements.
-   Contrast and text scaling.
-   Mobile responsive layouts.
-   Marathi/Hindi rendering and wrapping.
-   Form validation and error announcements.
-   Reduced-motion behavior.
-   End-to-end citizen confirmation and dispute.

## 13. Test data management

-   Synthetic fixtures only in CI and public demo.
-   Preserve source IDs and import provenance.
-   Avoid production data copies.
-   Create deterministic fixtures for sensitive and identity-hiding
    categories.
-   Include sparse, malformed, duplicate, conflicting, and missing-data
    cases.
-   Never use real citizen PII in public screenshots/traces.

## 14. Release quality gates

A release cannot proceed if: - Critical policy/security tests fail. -
Migration integrity fails. - Registration idempotency fails. - Sensitive
category can auto-close. - Public trace leaks PII. - Protected action
bypasses audit/policy. - Workflow recovery can duplicate a side
effect. - Critical user journey E2E fails.

## 15. Definition of done

-   [ ] Critical invariants have automated tests.
-   [ ] SC-01 to SC-24 covered.
-   [ ] API/event contracts tested.
-   [ ] AI evaluation baseline documented.
-   [ ] Security and privacy suite passes.
-   [ ] Load and failure-injection results recorded.
-   [ ] Accessibility checks completed.
-   [ ] Restore drill completed.
-   [ ] Release gates enforced in CI.

## 16. Next artifact

**Implementation Roadmap, Milestones and Definition of Done.**
