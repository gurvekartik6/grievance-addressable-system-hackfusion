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

## Release validation on 21 December 2026

Python 3.12 with development lock, PostgreSQL 17.12 and pgvector 0.8.0 in disposable local databases.

| Suite | Result |
|---|---|
| Offline pytest | 387 passed, 19 database-dependent skips |
| PostgreSQL integration | 405 passed, one isolated database skip |
| Fresh isolated acceptance | 2 passed including synthetic account provisioning |
| n8n | 3 workflow checks, 2 outbox tests and isolated SQL journal passed |
| Frontend | Production build, type check and 19 Node tests passed |
| Translation audit | 740 static keys, zero missing after adding Previous. Dynamic text still requires review. |
| Chromium | Offline navigation, public cache, language, low-data, role isolation and session checks passed with synthetic identity and API fixtures |

The suites overlap. Their counts should not be summed. Local Node used version 24. Browser scripts ran with an explicit Chromium executable and synthetic CI settings. No real citizen submission, staff provisioning or live provider dispatch occurred. These runs cannot attest to live Auth0 sessions or a current public judge trace. Verify the deployed revision and CI results separately.

## Case information history release gate — 30 December 2026

The role-aware case history endpoint and shared timeline are now part of the release candidate. The timeline includes case submission, status transitions, department routes, assignments, review decisions, jurisdiction transfer events, support requests, work orders, evidence metadata, resolution and citizen communication delivery state. Helpdesk activity is separately permission-gated and excludes field-only accounts.

Regression coverage was added for anonymous case-history access and anonymous or field-only helpdesk access. Run the full backend foundation and disposable-PostgreSQL workflows before sign-off. This section records the required verification, not a claim that those checks have passed. Production data was not used for tests.

## Known release-gate exceptions — 30 December 2026

- The strict static translation audit currently reports 626 legacy missing locale entries across the four regional catalogs. The report remains visible in CI but is non-blocking for this case-history release; the new case-history catalog keys are included and the frontend locale regression suite remains blocking. This is a tracked translation debt, not a claim of complete site-wide translation coverage.
- pip-audit currently reports CVE-2026-137940 against Pillow 13.0.0. The upstream GitHub advisory lists no patched PyPI version. The repository does not call Pillow ImageMath; CI records a narrowly scoped ignore for this advisory only. Revisit when upstream publishes a fix.
- A missing pytest import in the existing assistance tests was corrected so the backend suite can be collected and executed.
- Workflow YAML was corrected after the first dispatch; rerun the foundation workflow against the corrected workflow definition before release sign-off.

- The coordination contract tests now assert request-then-accept semantics and verify both requesting and supporting department attribution. The public-photo consent schema now enforces that photo consent cannot exist without explicit public-summary consent.
- Private telephone speech remains on local synthesis; only fixed public prompts use Sarvam Bulbul v3, with local prompt fallback if the provider is unavailable. The Sarvam STT fixture now includes the detected language required by the current response contract.
- The PostgreSQL schema verifier now separately checks the migration-managed public search projection instead of incorrectly classifying it as an unmodeled ORM table.
- Legacy call-dialog and intake-trace expectations were aligned with the current safe no-active-code prompt and actual recorded intake action set. Re-run all suites against this revision; do not treat these edits as passing evidence until the workflow completes.
- The current Sarvam call contract is Sarvam Bulbul v3 for both dynamic and fixed telephone speech; missing configuration/provider failure remains explicit rather than silently switching to local synthesis. Older conflicting tests were updated to this contract. Provider callback tests now assert both audit and durable delivery-status outbox records.
- The scoped support-request inbox now admits field-only execution accounts but retains the assigned-case filter and department scope in its query. Community database acceptance tests now explicitly close read transactions before starting subsequent service transactions.
- Release acceptance showed that scoped grants are represented with a department UUID, so the support inbox gate now checks for the presence of an execution grant while the SQL query itself enforces department scope and field-officer assignment restrictions. The final integration run must verify this access path.
- Case history displays the submitter's name only for an ordinary case or when the actor has sensitive-case permission; otherwise it uses a protected-citizen label.
- The disposable PostgreSQL release acceptance test now exercises the case-history endpoint as citizen owner, department reviewer, assigned field officer, administrator and unrelated outsider. It checks submitter/origin details and verifies that unassigned field officers and unrelated users cannot access the case timeline.
- The case-history integration test exposed that the workspace context supplies a department ID, not a Department object; current department display names are now resolved through the database. Assisted-helpdesk history now derives draft category, destination department, current draft status and whether the citizen completed submission, without returning grievance text or citizen identity.
- Browser smoke navigation now targets the visible top navigation rather than the hidden desktop sidebar navigation, which was causing false viewport failures.
- A focused helpdesk-history regression test now verifies operator, category, destination department, citizen-reviewed/submitted state and the no-store header while asserting that grievance description and draft payload are never returned.

## Backend and PostgreSQL acceptance rerun — 30 December 2026

The backend foundation release workflow is being rerun against the current main revision. Its PostgreSQL job provisions a disposable pgvector/PostgreSQL service, applies the current Alembic migrations, runs the schema verifier, and executes the complete pytest suite with RUN_DB_INTEGRATION=1. The isolated-acceptance job separately provisions synthetic-only data. No production database is used by these jobs. Record the run's actual job conclusions before sign-off.

## Acceptance rerun follow-up — 30 December 2026

The first full foundation run provisioned PostgreSQL 16 with pgvector, applied Alembic successfully, passed the schema verifier and n8n SQL journal, and executed 529 passing tests in the PostgreSQL suite before exposing two test failures. The non-PostgreSQL verify suite had 510 passing tests and one failure. The isolated account/lifecycle suite had one passing and one failing test. The frontend unit tests, type check, translation report and production build passed; the browser suite then exposed a missing stable test selector on the citizen tracking-reference input.

Corrections committed on main: the helpdesk direct-call test now supplies explicit pagination values; the citizen registration integration test creates its required active category policy when absent; the isolated SLA test resets its warning timestamp when moving the synthetic deadline; and the citizen tracking-reference input has the stable test selector used by the browser acceptance test. Rerun the foundation workflow and record its actual results before proceeding to live end-to-end acceptance.

## Browser acceptance follow-up — 30 December 2026

The backend and PostgreSQL jobs now pass. Browser acceptance next exposed that the citizen tracking-reference field updated only its exact-lookup state, while the visible case list used the workspace search state; additionally, the list search included descriptions and statuses despite the field being labeled as a tracking-reference search. The field now updates the shared search state and filters only tracking references. Rerun the complete foundation workflow against this revision.

## Tracking-search browser fixture correction — 30 December 2026

The browser acceptance fixture used OTHER-2 as the non-matching reference, but that reference itself contains the letter T. The one-character T search therefore correctly matched both references. The fixture now uses CASE-2 so the one-character search assertion tests a genuinely non-matching reference. No production tracking behavior was changed for this fixture correction. Rerun the full foundation workflow.

## Case-detail browser acceptance correction — 30 December 2026

The tracking-reference filter now passes its one-character and two-character visibility assertions. The next browser step was still attempting to select a role=option element from an older UI implementation; the current citizen tracking screen opens a case through its visible “Open grievance details” button. The browser test now uses that real user action. Rerun the complete foundation workflow.

## Case-detail reference assertion update — 30 December 2026

The current case-details panel presents the tracking reference as a labeled status line rather than a standalone exact-text node. The browser assertion now waits for that visible labeled reference after opening the case, then verifies the case-history heading. This aligns the assertion with the current accessible UI. Rerun the full foundation workflow.

## Staff workspace browser assertion correction — 30 December 2026

Staff role identity is rendered in the workspace sidebar as a strong label, while the page heading is the active task (for example, “My work” or “Department inbox”). The browser test now checks the visible sidebar role identity and uses the current role names “Officer workspace”, “Department workspace” and “District workspace”.

The staff role check now passes. The browser assertion was waiting on a locator matching every navigation button, which Playwright correctly rejected in strict mode. It now waits for the first visible navigation item.

## Staff case-detail diagnostics — 30 December 2026

The staff portal enrollment and workspace navigation now pass. The remaining browser timeout occurs after opening a staff case; the acceptance script now records the rendered page text if the case detail does not appear, so the next run can distinguish a failed detail request from a rendering or assertion mismatch.

The staff detail failure was traced to the synthetic API fixture: the current staff case reader also loads the /history endpoint and expects an object containing total and events, but the catch-all test route returned an empty array. The fixture now returns an empty history object with the correct response shape.

The staff case reader now has border-box sizing and explicit wrapping at its responsive root. The 320px acceptance check identified its content width plus padding/border as the remaining overflow source (342px document width). This CSS correction keeps the full reader within its parent viewport.

The first box-sizing correction did not remove the 320px overflow. The responsive browser test now logs the rightmost overflowing DOM elements on failure so the next run can target the exact component rather than applying broad CSS guesses.

## 320px overflow root-cause diagnostics — 30 December 2026

The previous responsive diagnostic showed no visible element extending past the viewport, despite a document scroll width of 342px. The test now records document client width, body scroll width, horizontal scroll offset, workspace root geometry, and oversized scroll containers to distinguish an actual layout overflow from a horizontal scroll-position artifact before applying the final CSS correction.

The browser test now resets any retained horizontal scroll offset before evaluating responsive geometry and reports document-coordinate right edges plus body computed width/overflow. This will expose the true overflow source rather than hiding it behind the current viewport scroll position.

## 320px responsive layout fix — 30 December 2026

The diagnostic identified the overflow source: the legacy mobile flex override left the full-width workspace content after the desktop 22px gap, positioning it at document x=22 with a 320px width (342px total). The responsive shell now remains a single-column CSS grid at tablet/mobile widths, with the main workspace explicitly in column 1 and bounded to the available width. This removes the phantom desktop gap while preserving the off-canvas mobile sidebar.

The first grid correction did not yet clear the 320px check. The next browser run records computed display, grid placement, width and margins for the workspace layout, main panel and heading to verify which later CSS rule is winning in the production stylesheet order before applying another targeted adjustment.

The detailed metrics narrowed the remaining overflow to the task heading: its intrinsic width was 320px inside a 276px mobile workspace panel. The heading and its inner content now explicitly use a shrinkable 100%-width box with `min-width: 0` and wrapping at narrow viewports.
