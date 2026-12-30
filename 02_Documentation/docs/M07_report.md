# M07 — Civic intelligence baseline
Inspected M06 and original docs 06, 12 and 14. Added synthetic-only aggregate taluka/category hotspots (minimum five), recurrence across three ISO weeks, historical unresolved department counts, aggregate graph edges with source hashes, advisory recommendations, assumption-based SLA signals and constant-rate queue simulation. Admin APIs require global intelligence:admin and local identity. No external calls, database writes, or secret usage. Gemini and Langfuse configuration unchanged. Forecast and budget unavailable without verified asset series and approved cost rates. 49 passed, 5 skipped. No live API testing. Thresholds are uncalibrated defaults; no actual prediction probability, causal inference or current workload claim.

## M07 pending
- Live scoped workload and SLA integration, validated temporal prediction and calibration.
- Graph persistence, typed node/edge registry and human confirmation, evidence references and contradictory evidence packages.
- Anomaly detection with adequate baseline, recurrence and hotspot validation, population normalization, privacy review and suppression testing.
- Simulation queue snapshot loading, constraints and individual wait estimation, sensitivity validation, approved cost rates and asset datasets.
- Admin permission provisioning, endpoint integration tests, human recommendation review workflow, evaluation and model registry.

## Inherited cumulative checklist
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
