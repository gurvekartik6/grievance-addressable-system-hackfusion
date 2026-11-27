# M08 — Frontend implementation baseline
Inspected M07 source and docs/08_frontend.md. Replaced placeholder with responsive Next App Router client workspace, translated core citizen labels (en/hi/mr), profile, category loading, draft save/edit, explicit confirmation with retry key, tracking, officer review/decision and intelligence, manual reference-based assignment/work orders, synthetic aggregate analytics and graph, server scenario simulation. Bearer token held in memory only; logout unmounts workspace. API server remains authorization authority. HTTPS except loopback, no caching or redirects. No Neon writes or external provider requests. Gemini and Langfuse unchanged.

49 backend tests passed, 5 skipped. Node 22 available but npm offline dependency cache missing; build, browser and full TS checking not verified. No new frontend automated tests. Not production ready.

## M08 pending
- OIDC interactive login (PKCE), session expiry and server-derived role navigation; production security review.
- Complete translation catalog incl statuses/errors, fluent review, WCAG AA, responsive/browser and Playwright tests.
- Citizen voice/transcript, attachments, clarification, dispute, timeline and notifications APIs/UI; pagination and draft recovery.
- Officer full queue/search, evidence views, policy detail and review creation; department queue, dependency visibility and completion gate UI, supporting-route approval and officer assignment.
- Admin live workload, charts, full graph interactions, policy/admin and operator consoles, audit and dead-letter UI; no fabricated data.
- Dependency installation/locking, Next production build, API contract and authorization tests, visual regression.

## Inherited checklist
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
