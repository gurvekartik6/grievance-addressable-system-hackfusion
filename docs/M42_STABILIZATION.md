# M42 — Code-level stabilization

## Scope
Targeted inspection of the current repository, focusing on newly added external intake, provider callbacks, workflow dispatch, common API/session handling and the six CSS layers. This is not a complete line-by-line audit or a certification of deployed behavior.

## Corrections
- Align delivery-worker receipt/notification lock ordering; explicitly flush callback observations with autoflush disabled; record terminal provider audit evidence.
- Invalidate external capabilities on consent withdrawal and re-verification; bind queued replies to the originating session hash; reject expired/rotated sessions.
- Preserve notifications when optional assignment/inspection automation is blocked by a changed approval or permission; recheck retry version and active assigned officer grants.
- Persist sanitized dispatch claim, block, rate-limit and acknowledgement evidence; add tool confidence and external turn duration/outcome.
- Cap mutating HTTP bodies, keep stricter evidence/webhook limits, redact extra-field keys from validation errors and avoid Render raw access-log query exposure.
- Bound frontend session write body, safely retry reads (not mutations) after token renewal, clear stale external intake state and expire visible challenge/session text, handle voice cleanup and localized narrow layouts.
- Align frontend audience example and update release/integration documentation. Preserve existing database schema and all six CI jobs.

## Dependencies
The existing manifests contain bounded backend package ranges and a frontend override. No committed npm lockfile existed at review time. CI now uses npm ci when a committed lockfile is present and retains the resolved lockfile as an artifact. Generate/review and commit a genuine registry-resolved package-lock.json before release, and execute npm audit and pip-audit against the resolved production dependencies. No vulnerability-free claim is made. Do not handcraft or invent a lockfile.

## M43 acceptance still required
Run the full release gate on the intended commit, isolated PostgreSQL and fresh evaluation pack, real semantic index coverage, responsive/keyboard/multilingual workflows, public sanitized trace, authenticated citizen/staff lifecycle, and production smoke. Provision real providers separately if desired. A Vercel build is not proof of backend readiness.

## Known scope limits
External intake remains authenticated structured commands, not unrestricted natural language. Real provider credentials and real civic fulfillment are not required for the isolated hackathon workflow; no simulated completion is represented as real. This change does not claim to have exhaustively inspected every source file or resolved every runtime/security issue.

Follow-up safeguards: validate live-only flags and independent binding secrets at startup; process signed WhatsApp batches using stable receipt/account lock order; verify source event aggregate type before outbound dispatch. Regression test definitions cover the new state and body-size guards; they have not been executed in this implementation pass.

## M42 follow-up: dependency resolution and additional source corrections
The only historical frontend lockfile (commit f298fecc) belongs to an earlier Next.js 16/Tailwind/ESLint manifest; the current application uses Next.js 15 and different dependencies. It was deliberately not restored. A separate manual `Resolve frontend dependency lock` workflow now generates the real npm lockfile with lifecycle scripts, audits and tests disabled, and uploads it for explicit commit. Local equivalent: from `frontend`, run `npm install --package-lock-only --ignore-scripts --no-audit --no-fund`. Commit the resulting lockfile with the existing manifest. npm registry DNS was unavailable in the implementation environment; the workflow has not been dispatched and the actual lockfile remains outstanding. Existing six acceptance jobs are unchanged.
Additional source changes: enforce protected-case external confirmation at the locked draft/category boundary, protect external clarification under the case lock, isolate external idempotency scope, propagate service failures for provider retry, normalize outbound destinations consistently, redact secret settings representations, bound access token length, declare certifi directly, avoid stale citizen confirmation requests after session changes, and guard browser storage access. No tests or runtime verification were executed. Targeted source review is not an exhaustive audit of the complete repository.

## M42 dependency and source follow-up
The dependency-only workflow now resolves npm and three Linux/Python 3.12 constraints profiles, then commits only the four generated files on an unchanged main via a non-force push. Read-only resolution and write-only commit jobs are separated. Docker, Render, foundation CI and documented local installation use the shared constraints-aware installer. Missing constraints retain a clearly labelled manifest-only fallback. The registry is inaccessible in the editing runtime, so generated files and workflow execution are not asserted. The six application acceptance jobs remain separate.
Additional targeted review covered ORM/migration bootstrap, identity projections, citizen category pagination, provider transport and offline indexing paths, worker and agent orchestration, deployment manifests and citizen frontend state. Changes: remove duplicate migration Base import; mark authenticated responses non-cacheable; preserve citizen profile language for external conversations; disallow Gemini redirects and bound response parsing; distinguish unsupported content type; load all category pages within a bounded limit; guard storage reads; synchronize settings examples. Existing migrations, data and tests are retained. No claim of exhaustive file-by-file audit or runtime verification. Historical milestone reports are retained as provenance, not current instructions.

## Dependency resolver recovery
The dependency-only run 50054548670 and its retry reported failure with no artifacts; GitHub did not provide job steps or readable logs. Direct registry DNS lookup also failed in the editing runtime. The workflow now uses four independent resolver jobs and a shared local recovery script, with conditional artifact commits. The exact previous failure cause remains unknown. No lockfile is claimed until a real resolver output is committed.
