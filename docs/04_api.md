# JanSahayak AI --- API Contracts and Event Schema Design

**Version:** 1.0 · **Status:** Proposed contract baseline · **Project:**
HackFusion 4.0

## 1. Purpose and contract principles

This document defines the initial HTTP API surface and asynchronous
event contracts derived from the product specification, user journeys,
and domain model. It is a design contract, not an implemented OpenAPI
file.

Principles: - APIs expose domain operations, not database CRUD. -
Pydantic models validate every request and response. - Authentication
and authorization are enforced server-side. - Citizen registration
requires explicit confirmation and an idempotency key. - Protected state
transitions use command endpoints. - AI outputs are assessments; policy
enforcement remains deterministic. - Events contain minimal identifiers
and metadata, never raw complaint text or unnecessary PII. - API and
event versions evolve independently and compatibly.

## 2. API conventions

**Base path:** `/api/v1`

**Media type:** `application/json; charset=utf-8`

**Identifiers:** UUIDs for internal resources; opaque tracking reference
for citizen-facing lookup.

**Time:** ISO-8601 timestamps with timezone; server stores UTC.

**Pagination:** cursor-based for large or changing queues:

``` json
{
  "items": [],
  "next_cursor": "opaque-cursor-or-null",
  "has_more": false
}
```

**Filtering:** explicit query parameters; allowlisted sort fields only.
Never accept arbitrary SQL expressions or client-supplied ORM filters.

**Idempotency:** `Idempotency-Key` header required for grievance
registration and externally visible action commands. Scope key by
authenticated actor + operation. Same key and same request hash returns
the original result; same key with a different hash returns
`409 IDEMPOTENCY_KEY_REUSED`.

**Concurrency:** mutation requests for versioned aggregates include
`expected_version`; stale versions return `409 VERSION_CONFLICT`.

## 3. Authentication and authorization

Use OIDC/OAuth2 Authorization Code with PKCE for browser clients. API
validates issuer, audience, signature, expiry, nonce/session context,
and required scopes. Do not trust role names supplied by the browser.

Authorization combines: - Role/capability: citizen, assigned officer,
reviewer, department administrator, district administrator, policy
administrator, operator. - Attributes: jurisdiction, department, case
assignment, sensitivity classification, identity-hiding flag, and
relationship to the grievance. - Resource policy: action allowed for
this actor on this resource in its current state.

Service-to-service calls use workload identity or short-lived service
credentials. Never use citizen tokens for background workers.

## 4. Error response contract

``` json
{
  "error": {
    "code": "VERSION_CONFLICT",
    "message": "This record changed. Refresh and try again.",
    "correlation_id": "uuid-or-opaque-id",
    "field_errors": [],
    "retryable": false
  }
}
```

Stable error codes: - `VALIDATION_ERROR` --- request shape or field
validation failed. - `AUTHENTICATION_REQUIRED` --- missing/invalid
identity. - `FORBIDDEN` --- actor lacks permission or scope. -
`NOT_FOUND` --- resource absent or intentionally concealed. - `CONFLICT`
--- invalid current state. - `VERSION_CONFLICT` --- optimistic
concurrency failure. - `POLICY_BLOCKED` --- deterministic policy
disallows action. - `HUMAN_REVIEW_REQUIRED` --- action requires human
approval. - `IDEMPOTENCY_KEY_REUSED` --- same key with different
payload. - `RATE_LIMITED` --- retry according to `Retry-After`. -
`DEPENDENCY_UNAVAILABLE` --- dependency unavailable; action not
completed. - `INTERNAL_ERROR` --- generic safe message with correlation
ID.

Do not return stack traces, SQL, provider secrets, prompts, internal
chain-of-thought, or sensitive resource existence details.

## 5. API resource map

  ----------------------------------------------------------------------------------------------------------
  Area                    Endpoint                                                  Purpose
  ----------------------- --------------------------------------------------------- ------------------------
  Session/profile         `GET /me`                                                 Current principal and
                                                                                    permitted profile fields

  Drafts                  `POST /citizen/drafts`                                    Create intake draft

  Drafts                  `PATCH /citizen/drafts/{draft_id}`                        Update own draft

  Drafts                  `POST /citizen/drafts/{draft_id}/confirm`                 Confirm and register

  Grievances              `GET /citizen/grievances`                                 Citizen's own cases

  Grievances              `GET /citizen/grievances/{tracking_reference}`            Own case status

  Grievances              `POST /citizen/grievances/{id}/clarifications`            Respond to clarification

  Disputes                `POST /citizen/grievances/{id}/disputes`                  Dispute a resolution

  Evidence                `POST /grievances/{id}/evidence/upload-intents`           Request authorized
                                                                                    upload

  Evidence                `POST /grievances/{id}/evidence/{evidence_id}/complete`   Finalize upload metadata

  Officer queue           `GET /officer/review-tasks`                               Authorized review queue

  Review                  `GET /review-tasks/{id}`                                  Review package

  Review                  `POST /review-tasks/{id}/decisions`                       Submit human decision

  Operations              `GET /department/work-orders`                             Department work queue

  Operations              `POST /work-orders/{id}/assignments`                      Assign/reassign within
                                                                                    scope

  Operations              `POST /work-orders/{id}/events`                           Record work progress

  Coordination            `POST /grievances/{id}/coordination-plans`                Propose/authorize
                                                                                    coordination

  Admin                   `GET /admin/analytics/overview`                           Aggregated operational
                                                                                    metrics

  Admin                   `POST /admin/simulations`                                 Run isolated what-if
                                                                                    scenario

  Admin                   `GET /admin/alerts`                                       Anomaly/SLA/bottleneck
                                                                                    alerts

  Policy                  `GET /admin/policies/{id}`                                Read policy version

  Health                  `GET /health/live`                                        Process liveness

  Health                  `GET /health/ready`                                       Dependency readiness
  ----------------------------------------------------------------------------------------------------------

## 6. Representative request/response schemas

### 6.1 Create draft

Request:

``` json
{
  "language": "mr",
  "input_mode": "voice",
  "transcript": "रस्त्यावर मोठा खड्डा आहे",
  "draft_fields": {
    "description": "रस्त्यावर मोठा खड्डा आहे",
    "locality_reference": null,
    "category_candidate": null
  }
}
```

Response:

``` json
{
  "draft_id": "uuid",
  "status": "needs_clarification",
  "missing_fields": ["locality_reference"],
  "questions": [{"field": "locality_reference", "prompt": "कृपया परिसराचे नाव सांगा."}]
}
```

### 6.2 Confirm draft

Request:

``` json
{
  "expected_draft_version": 3,
  "citizen_confirmed": true,
  "confirmed_fields": {
    "description": "रस्त्यावर मोठा खड्डा आहे",
    "locality_reference": "Citizen-confirmed locality"
  }
}
```

Headers: `Idempotency-Key: <random-client-generated-key>`

Response:

``` json
{
  "grievance_id": "uuid",
  "tracking_reference": "opaque-reference",
  "status": "submitted",
  "submitted_at": "2026-11-24T12:00:00Z",
  "enrichment_status": "pending"
}
```

The example values are illustrative, not real records.

### 6.3 Human decision

Request:

``` json
{
  "expected_grievance_version": 7,
  "decision": "approve_for_assignment",
  "reason_code": "EVIDENCE_SUFFICIENT",
  "reason_summary": "Required details and evidence reviewed."
}
```

Response contains decision ID, resulting status, new version, and audit
correlation ID. It must not expose other cases or hidden reviewer
information.

### 6.4 Work-order event

Request:

``` json
{
  "expected_work_order_version": 2,
  "event_type": "completion_submitted",
  "summary": "Work completed; evidence attached.",
  "evidence_ids": ["uuid"]
}
```

The service validates required dependencies and evidence before
accepting the event.

## 7. Pydantic contract guidance

-   Use strict models (`extra="forbid"` for public requests).
-   Use enums or literal unions for action/status values.
-   Use field validators for language tags, IDs, lengths, and numeric
    ranges.
-   Separate internal persistence models from public API schemas.
-   Version schemas explicitly when stored in checkpoints or agent
    outputs.
-   Do not expose ORM entities directly.
-   Redact sensitive fields in response serializers based on
    authorization context.

## 8. Event envelope

All domain events use a common envelope:

``` json
{
  "event_id": "uuid",
  "event_type": "grievance.submitted",
  "event_version": 1,
  "occurred_at": "2026-11-24T12:00:00Z",
  "producer": "grievance-service",
  "aggregate_type": "grievance",
  "aggregate_id": "uuid",
  "correlation_id": "opaque-id",
  "trace_id": "trace-id",
  "data": {
    "grievance_id": "uuid"
  }
}
```

Payloads carry identifiers and minimum necessary facts. Consumers reload
authorized/current state before acting.

## 9. Initial event catalogue

  -------------------------------------------------------------------------------------
  Event                                 Producer                Consumers
  ------------------------------------- ----------------------- -----------------------
  `grievance.submitted`                 Grievance               Workflow runtime,
                                                                notification

  `grievance.status_changed`            Grievance               Citizen notification,
                                                                analytics

  `evidence.uploaded`                   Evidence                Malware scan,
                                                                OCR/vision worker

  `evidence.processing_completed`       Evidence                Intelligence workflow

  `intelligence.assessment_completed`   Intelligence            Review/decision
                                                                workflow

  `review.decision_recorded`            Review                  Grievance, assignment,
                                                                audit

  `assignment.created`                  Assignment              Notification, workflow

  `work_order.created`                  Operations              Department queue,
                                                                notification

  `work_order.completed`                Operations              Dependency evaluator

  `sla.threshold_crossed`               SLA                     Escalation,
                                                                notification

  `dispute.created`                     Dispute                 Review workflow

  `workflow.recovery_required`          Workflow                Operator queue

  `notification.delivery_failed`        Communication           Retry scheduler,
                                                                operations alert
  -------------------------------------------------------------------------------------

## 10. Delivery and consumer rules

-   Transactional outbox: write event in same transaction as business
    change.
-   At-least-once delivery: consumers must be idempotent.
-   Consumer inbox/deduplication: record processed `event_id`.
-   Ordering: use aggregate version/sequence where order matters; do not
    assume global ordering.
-   Retry: bounded exponential backoff with jitter for transient errors.
-   Dead letter: preserve event, error code, attempt history, and
    operator workflow.
-   Poison messages: quarantine and alert; do not retry forever.
-   Schema compatibility: additive optional fields are preferred;
    breaking changes require new event version and coordinated
    consumers.
-   Privacy: event payloads never carry raw audio, evidence files, exact
    addresses, or full complaint descriptions.

## 11. API security and abuse controls

-   Rate limit intake, login-related endpoints, evidence uploads, and
    search.
-   Enforce upload size/type limits and malware scanning.
-   Validate ownership and jurisdiction for every resource ID.
-   Avoid insecure direct object references by resolving resource
    authorization on every request.
-   Use CSRF protection where cookie-based sessions are used.
-   Configure CORS with explicit origins.
-   Add request IDs and correlation IDs.
-   Keep public tracking lookup responses minimal and resistant to
    enumeration.
-   Apply audit logging to sensitive reads and all protected writes.

## 12. Contract testing and OpenAPI

-   Generate OpenAPI from FastAPI route schemas.
-   Snapshot or diff OpenAPI in CI.
-   Validate examples against Pydantic models.
-   Consumer-driven tests for event consumers.
-   Test all authorization outcomes, including denied scope.
-   Test idempotency replay and payload mismatch.
-   Test stale version conflicts.
-   Test error response stability.
-   Ensure no internal-only fields appear in public schemas.

## 13. Definition of done

-   [ ] Endpoint inventory mapped to domain services.
-   [ ] Request/response models specified for all implemented endpoints.
-   [ ] AuthN/AuthZ scope defined per route.
-   [ ] Idempotency and optimistic concurrency documented.
-   [ ] Error contract standardized.
-   [ ] Event envelope and event catalogue reviewed.
-   [ ] Outbox, inbox, retry, and dead-letter semantics specified.
-   [ ] OpenAPI and contract tests included in CI.

## 14. Next artifact

**Agent Architecture and LangGraph Workflow Design** --- define graph
state, nodes, routing, tool contracts, policy gates, checkpointing,
human handoffs, and bounded agent responsibilities.
