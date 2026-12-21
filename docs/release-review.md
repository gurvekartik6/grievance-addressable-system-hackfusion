# JanSahayak release review · 21 December 2026

Base revision c20cae24f303a2beea6cec34c2e4e01bbcf0747f. Local changes only. No database migration, credentials, permission expansion or event replay.

## Database review
The 19 flagged files include 11 runtime modules, five scripts and three tests. All paths below are relative to backend/app unless marked otherwise.

| File | Decision and remaining checks |
|---|---|
| agents/local_vector_index.py | Replace one write per vector with a single JSON recordset insert for up to 32 rows. Retain hash, provenance, category checks and conflict policy. Neon EXPLAIN accepted the statement. Verify inserted counts, repeats and changed hashes with an isolated dataset. |
| api/v1/endpoints/enrollment.py | Insert required permissions together and fetch IDs once. Preserve the final exact grant comparison. Verify concurrent enrollments and disabled roles. |
| api/v1/endpoints/lifecycle.py | Keep per-order completion and version validation. Test rollback when the second order lacks evidence. |
| services/citizen_receipt.py | Leave unchanged per scope. |
| services/civic_access.py | Combine assignment, order and review blockers into one EXISTS query. Retain workflow, relation and lock checks. |
| services/community_incidents.py | Count distinct eligible citizens in SQL. Batch subscriptions for the requesting user. Recheck groups with two and three distinct users, duplicate grants and withdrawn membership. Per-incident policy checks still run. |
| services/demo_agents.py | Filter candidate root and locality together, saving one read per qualifying candidate. Keep isolated-case filters. |
| services/external_intake.py | Keep channel-specific draft and consent checks separate. |
| services/incident_coordination.py | Insert eligible in-app progress notices in one statement with deterministic IDs. Verify duplicate event suppression. |
| services/n8n_completion.py | Filter out simulated rows before the recovery limit and handle a missing notification. Test simultaneous callback and recovery with locks. |
| services/provider_cooldown.py | Upsert sorted provider names together and preserve the later expiry. |
| scripts/ingest.py | Already batches imports. Keep table checks before ingest. |
| scripts/populate_embeddings.py | Retain per-record external provider handling. Benchmark separately from local vectors. |
| scripts/reset_demo_staff_passwords.py | Retain per-user fixture updates. No resets run. |
| scripts/seed_isolated_demo.py | Keep isolated fixture setup separate from live enrollment. |
| scripts/verify_import.py | Existing batches of 250. |
| tests/test_m044_live.py | Retain feature-specific database checks. |
| tests/test_m18_release.py | Retain isolated case lifecycle assertions. |
| tests/test_staff_enrollment.py | Retain individual role verification. |

Measure p50 and p95 on the same routes and dataset before and after deployment. Separate worker statements from interactive requests. Render Singapore and Neon US East remain geographically separated. No latency gain has been measured.

## Release evidence
- Run the repository foundation workflow on this change. Check a second department cannot access another team's cases and that deactivation revokes access.
- In the administrator recovery panel, exercise 0, 50, 51 and 101 records. Confirm an unavailable action stays disabled and stale retries return a conflict. No records were replayed.
- Test 320 px width, large text, keyboard focus and offline reconnect in the planner. Check native digit wards and explicit correction in all five languages. Confirm a mismatched trace is never reported as linked.
- Follow [judge scenarios](../audit/JUDGE_DEMO.md) and the [requirement matrix](../audit/traceability.md). Collect new evidence for routine assignment, mandatory human review and duplicate or SLA risk. Verify a sanitized public trace, tool results and a 2–5 minute demo before sign-off. The older snapshot is historical evidence only.

## Local results
Python compilation, 19 frontend Node tests, two n8n fixtures, six new unittest cases, 23 intake scenarios via a standalone runner, five isolated worker cases and four planner cases passed. The three CSVs validated with 20 departments, 30 categories and 800 histories. Browser script syntax passed. Node 24 was used locally, while the project specifies 22. Offline dependency installation lacked undici-types and Python test dependencies. The full Next build, PostgreSQL integration tests, authenticated browser workflows, live Langfuse visibility and deployment are outstanding.
