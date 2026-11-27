# Milestone M03

Incremental citizen intake implementation. New draft table (42 tables total), explicit confirmation, version/expiry checks, owner-filtered reads, profile upsert, stable idempotency scope, suggested primary department, calendar-day SLA, initial status/audit/outbox transaction. Internal enrichment transition command only; later transitions require policy and human review. Citizen role must be provisioned with global `citizen:self`; internal enrichment requires `grievance:enrich`. No service accounts are accepted by current principal resolver.

Run `alembic upgrade head` before use. Existing M02 external identity configuration remains necessary. API is under `/api/v1`: GET /me, PUT /citizen/profile, POST /citizen/drafts, GET/PATCH /citizen/drafts/{draft_id}, POST /citizen/drafts/{draft_id}/confirm (Idempotency-Key required), GET /citizen/grievances and GET /citizen/grievances/{tracking_reference}.

Decisions: seven-day draft lifetime; manual category selection required before confirmation; calendar days from submission, no holiday or pause calendar; title derived from description; transcript not retained or processed; department route suggested, not assignment; no contact or evidence intake. Outbox records are persisted but no consumer exists yet. No public state-transition command, clarification/dispute endpoints, full policy engine, or applicant self-provisioning. No idempotency retention job. Full architecture audit and frontend integration pending.

Tests: 22 passed, 2 skipped (live PostgreSQL). Offline migration SQL generated successfully. Docker, asyncpg and a live identity provider unavailable; no real database or external deployment accessed. Runtime concurrency, transaction rollback and migrations not verified on PostgreSQL. Not production-ready.
