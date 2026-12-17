# M38–M41: implementation scope and separate acceptance
## M38 — Autonomous tools and integrations
- Existing policy-gated tools and live outbound Resend, Meta WhatsApp, Twilio SMS and n8n adapters.
- Provider-signed callbacks for email, WhatsApp and SMS; terminal delivery status correlated to existing live outbox receipts. Early callback observations are retained for racing send commits. No raw bodies stored.
- Authenticated opt-in and withdrawal; keyed destination fingerprints, unique operator allowlist mapping, verified OIDC email and signed inbound phone possession proof. Recheck consent before claiming sends; in-flight sends cannot be recalled.
- Signed SMS and WhatsApp inbound commands restricted to VERIFY and STOP; no free-text grievance submission or tracking via external channels. Signed Resend receiving events acknowledge only: email sender headers are not authentication.
- n8n acknowledgement is acceptance, not actual civic work or completion. No automated closure.
## M39 — Observability
- Operations endpoint and localized integration evidence now distinguish provider acceptance, delivered, failed and ambiguous outcomes. Existing metadata-only Gemini/Langfuse observations remain.
## M40 — Frontend
- Account notification preferences with opt-in, challenge, revocation, loading/error and refresh controls. All five existing languages; responsive wrapping and keyboard focus.
## M41 — Engineering
- Reused existing idempotency, notification and outbox schema. No destructive migration or changes to existing grievance workflow.
- Provider libraries added to project dependencies. Code-level change is not a release gate result.
- Configuration and operational instructions in LIVE_COMMUNICATION.md.
## Separate final acceptance (not part of this implementation pass)
- Provision provider credentials, callback endpoints and service numbers; approve recipients and templates; configure consent secret.
- Run six CI jobs, production smoke, provider receipt and Langfuse trace verification, responsive/accessibility review and end-to-end citizen/staff/judge workflows.
- Full production acceptance remains unverified. Do not assert successful live deliveries or release readiness.

Phone verification requires configured signed webhook credentials and public service numbers; the UI displays the destination. Signed inbound email metadata is recorded without storing messages. No full external-channel grievance intake or arbitrary tool execution is implemented.

## External intake and execution extension
- Portal-issued time-limited capability, signed inbound email/SMS/WhatsApp, durable draft conversation, explicit version confirmation for non-protected grievances, localized fixed replies and privacy-safe clarification.
- Opt-in production officer assignment and inspection order dispatch reuse human approval, current eligibility and acknowledgement gates. No physical work completion inferred.
- Deferred: live provider setup and acceptance; n8n completion callback contract implemented; configure actual workflow and secret during provisioning.

- Signed n8n completion and failure callbacks correlate to a claimed dispatch and are exposed separately from message delivery. They never mutate a case or work order.
