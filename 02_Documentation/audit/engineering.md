# Agent architecture report

1. The citizen edits a draft. Confirmation binds a version and idempotency key. Only a confirmed submission registers a grievance.
2. Intake classifies the request and checks the current category master and policy version. Sensitive, identity-hidden, incomplete, ambiguous, urgent and low-confidence cases cannot use the isolated routine tool. A legacy policy requires human review.
3. Eligible hybrid retrieval combines lexical candidates and multilingual vectors. Verification checks source hashes against the active snapshot. Evidence informs reviewers. It grants no execution authority.
4. Risk estimates account for remaining time, history, load, dependencies and recurrence. Missing observations limit the estimate. Department staff retain control of approval and review.
5. Execution handlers persist assignments, work orders and outbox events. Reviewers confirm proposed links. Each member retains its own reference. A disputed resolution reopens automatically.
6. Workflow checkpoints, stage status and AI_SYSTEM actions are stored locally. Model attribution comes from an associated run. The local score is a routing heuristic. Deterministic operations without a score leave confidence null. Trace metadata uses restricted decisions, numeric scores and synthetic references. No private reasoning or raw complaint is needed for the walkthrough.

# API report

Paths are relative to /api/v1. Existing authenticated session, role and capability checks still apply.

| Request or service | Contract and test |
|---|---|
| POST /citizen/intake-assistance, /citizen/drafts and /citizen/drafts/{id}/confirm | Local authenticated Playwright chat observed zero confirmations before review, one afterward and a tracking reference. Declining the browser consent dialog left recording off |
| Citizen lifecycle and listing | Owner-scoped public milestones, deadline state and decision dates. Batch category lookup on listing. Tested with M18 and signed multi-role lifecycle |
| Incident relationships and advisory preview | Scope before enrichment. Suppress protected membership and inappropriate notes. M18 checked wrong department, citizen denial, reviewer notes, stale decision 409 and protected context |
| GET /admin/civic-intelligence/explore | Requires intelligence:admin. Optional start, end, department, category and status. Reversed dates return 422. Filtered aggregates and browser C003 selection tested |
| GET /admin/civic-intelligence/early-warning | Same capability. Recent outcomes and matching areas only. Administrator panel and small-group tests passed |
| POST /admin/civic-intelligence/simulate | Existing base inputs plus staff_change, extra_arrivals, department_unavailable and revised_sla_days. Negative resulting staffing is invalid. No persistence of hypothetical staffing |
| Recovery and integration handlers | M38 callback and consent tests, transaction tests, workflow validation and isolated n8n SQL journal passed. No remote delivery was attempted |

# Database report

PostgreSQL 17 with pgvector ran on loopback. A fresh Alembic upgrade through 05_m43_department_dedup and verify_schema.py passed. No new migration, DDL, production update or new dependency. AIActionLog.run uses the existing agent_run_id foreign key. SLARecord.warning_at already existed. New case updates reuse history, alerts, disputes and resolution evidence. The n8n test journal ran separately and rolled back its test transaction.

The isolated acceptance run provisioned and authenticated 424 synthetic identities. The four-case run recorded 24 simulated email, 24 SMS, 24 WhatsApp and two mock webhook deliveries. A further 32 in-app records were pending at snapshot time. They are excluded from delivery totals. A subsequent fresh run also set one synthetic target two hours ahead and asserted warning_at before target, no breach, citizen warning and a persisted alert outbox event.

# Security report

- Tested signed identities and role isolation, wrong-scope denials, protected evidence withholding, stale writes, owned draft replay, callback consent, session clearing and sensitive-policy vetoes. The same browser regression distinguishes expected 401 behavior from successful registration.
- Historical groups below five are withheld where configured. Exact localities must match the catalog. Thresholding alone cannot prevent inference by comparing multiple filters. Restrict analytics to authorized staff and review repeated queries before broad distribution.
- Frontend npm audit --omit=dev returned zero known production findings. pip-audit on pinned production packages with dependency resolution disabled reported no known findings. These results exclude optional model infrastructure, host and container scanning, development tools and penetration testing.
- Do not publish account files, service keys, production traces or private attachments. A public trace project must contain reviewed synthetic data only. No real notifications, destructive tests or authenticated production changes were performed.

# Performance report

The last two local Lighthouse mobile runs on the optimized homepage measured performance 99 and 98, accessibility 100, best practices 100 and SEO 100. FCP and LCP were 0.9 s, CLS 0.05 and total blocking time 100 and 150 ms respectively. These are lab measurements. Field experience, cold hosts, load, API percentiles and regional latency remain unmeasured.

The CPU multilingual MPNet run embedded 673 eligible histories in 33.64 seconds. Four warm top-three searches took 73–88 ms. English and Marathi pipeline queries returned GRV-00554 first (0.8374 and 0.8574). Hindi and English park queries returned GRV-00680 (0.8305 and 0.7273). This small sample tests retrieval wiring and cannot establish general accuracy. Hybrid rank and cosine similarity differ.
