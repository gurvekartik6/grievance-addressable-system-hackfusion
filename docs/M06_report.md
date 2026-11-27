# M06 — Governed execution (partial implementation)
Source baseline M05.2; Workflow E/F and agent architecture inspected. Added scoped assignment recommendation and guarded assignment, work-order creation/update with existing confirmed routes only, immutable dependencies on existing same-case orders, mandatory prerequisite gate, audit/outbox records, deadline alerts, local notification creation and continuous polling worker. Human approval is revalidated against current policy. No auto closure. No database writes or provider calls performed during development. Gemini default gemini-flash-latest; Langfuse US URL in example; no supplied secrets retained. Diagnostic checks database SELECT 1, synthetic Gemini classification/embedding and Langfuse auth only, not trace delivery. Tests 44 passed, 5 skipped. No live M06 transaction tests.

## Cumulative pending checklist
- Full 850-row ingestion and repeat-import verification; schema columns/types/constraints/indexes and embedding migration/metadata alignment.
- Citizen registration, governance decisions, outbox concurrency/retry/dead-letter/rollback, OIDC, continuous worker.
- Live Gemini classification and multilingual quality, citizen confirmation integration.
- Apply embedding migration on testing branch, run population and semantic retrieval; calibrate duplicate thresholds and add live case pairs/locality/time features.
- Evidence verification beyond source hash; real-world evidence, risk beyond due date.
- Run LangGraph, durable checkpoints, authorized resume, privacy/retention, trusted context revalidation and end-to-end API/graph wiring.
- Live Langfuse trace validation, authenticated API authorization/integration tests, full multi-agent tests.
- M02 dependency locking, frontend build, separate migration privileges and CI verification remain open.
- M06: provision execution permissions, test real transactions/rollback and concurrent worker operation; supporting route confirmation workflow and jurisdiction validation; department queues, officer assignment, acknowledgement, attachment evidence, dependency modification and cycle integration tests; all-work-order completion gate and resolution workflow; dependency-specific escalation and policy-defined SLA warning; audit SLA alerts; notification delivery and deduplication for external providers; handlers for earlier outbox event types, deployment and worker health checks.
- Existing policy supports assignment human approval only; explicit broader execution policy schema and independent approval for coordination plans remain needed. Do not deploy to real grievances until verified.
- Rotate exposed Gemini and Langfuse credentials locally; run live diagnostics and verify trace delivery separately.
