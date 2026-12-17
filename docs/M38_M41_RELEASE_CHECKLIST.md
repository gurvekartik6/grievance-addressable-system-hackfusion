# M38–M41 implementation and verification
## M38 — Autonomous tools and integrations
- Existing allowlisted agent tools, approval gates, outbox and Resend/WhatsApp/n8n adapters are retained.
- Added opt-in real SMS transport with configuration checks, generic payload, provider acceptance validation and bounded explicit rate-limit retries.
- Invalid n8n URLs fail closed. No new external credentials or real recipients are configured.
- Remaining: signed inbound webhooks, verified channel binding/opt-out, final delivery callbacks, live provider receipt verification and further production tool acceptance.

## M39 — Observability and judge experience
- Added administrator-only live integration evidence with 30-day counts, separate configuration and acceptance states, and no private payloads.
- No fabricated successes or test delivery claims. Existing Langfuse diagnostics are preserved.
- Remaining: deployed trace verification, real integration acceptance and full judge walkthrough.

## M40 — Frontend and accessibility
- Added accessible, localized integration evidence in all five existing languages. Keyboard-accessible table region and semantic headings.
- Operations failure requests reject stale responses after session changes; operational health is cleared on token changes.
- Remaining: full browser/mobile and assistive-technology validation.

## M41 — Engineering stabilization
- Added regression tests for SMS configuration, payload, provider response, malformed webhook URLs, authorization and redacted aggregate evidence.
- No schema migration; existing outbox and notification records are reused.
- Run the existing six-job Backend foundation workflow on main. It is configured for manual dispatch or pull requests, not pushes. Verify all six jobs and deployed smoke tests before declaring final release.
- No CI or live delivery success is assumed. Keep live delivery disabled until explicitly verified.
