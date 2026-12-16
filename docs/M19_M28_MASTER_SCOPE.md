# Final implementation scope
M19 stabilization: unique component identity, mutation/refresh distinction, permission-scoped notifications, secure session renewal, readiness, six CI checks.
M20 validated versioned replacement datasets, locality normalization, dynamic master rules, multilingual embeddings and provenance.
M21 natural multilingual intake, voice, missing-field clarification, population and urgency, tracking and drafts.
M22 evaluated confidence, protected/critical safeguards, authorized routine routing and evidence-backed mock resolution, automatic reopening on dispute.
M23 top-k RAG, evidence explanations, semantic/geographic/temporal incidents, individual updates, pre-breach risk and recurrence.
M24 authorized tools, assignment retry, dependency work orders, mock webhook/n8n dispatch, simulated email/WhatsApp/SMS inbound and outbound, idempotency and recovery.
M25 AI_SYSTEM audit, Langfuse stage traces, recorded rationale, sentiment, citizen receipts and sanitized public trace link.
M26 eight innovations: aggregate GIS hotspots; population-aware priority; explainable receipts; multi-department orchestration; before/after evidence; unseen-scenario lab; rural-first accessibility; unified communications and recovery.
M27 compact existing frontend, consolidated CSS, dynamic translations, accessible role workflows and voice.
M28 full integrated testing: routine, protected, duplicates, pre-breach, dispute, unavailable officer, communication recovery, authenticated deployment, README, trace link and video.
## Boundaries
Keep navigation visible, avoid further theme redesign. Preserve existing records and RBAC. No real contact with synthetic dataset addresses. n8n workflows use approved isolated endpoints only; email/WhatsApp/SMS simulate delivery until providers and recipients are verified. Inbound messages are untrusted and must be authenticated and authorized before actions. No automatic sensitive closure or fabricated repairs. Full acceptance after implementation, normal CI remains enabled.
## Initial M19 changes
Distinct sibling React keys for incident/planner; reset selected citizen case on page change; distinguish acknowledged mutation from subsequent failure; idempotent owner-only in-app notifications for protected grievances, without reference or description in payload. Not yet tested. Session renewal and full staff authorization audit remain open.


## Implementation increment 2
Content-addressed dataset manifest and isolated replacement import command (requires empty reference tables); validate priority and historical SLA consistency; persist import provenance. Local Unicode intake hints extract explicitly reported population and duration; draft recovery resumes the saved stage. Existing backend safety gates remain in force. Isolated assignment retries check durable published unavailable events, revalidate availability and retain human approval. Actual advisory and assignment actions now record AI_SYSTEM audit rows. No provider credentials, public trace sharing, autonomous closure, live sessions, GIS or external messaging configured by this increment. Full acceptance remains deferred. Use `python -m scripts.data_validation.manifest` for a report, `python -m scripts.ingest --source-dir <pack>` only on an explicitly pinned empty isolated database; run embedding provisioning separately. Replacement pack active runtime must use the same directory (`JANSAHAYAK_EVALUATION_DATA_DIR`) in isolated testing only.


## M22 lifecycle increment
Citizen disputes immediately transition to `reopened` (including protected cases, without disclosing identities). New assignment review is blocked until a distinct authorized reviewer acknowledges the reopened dispute and resets prior supporting routes; the reviewer cannot uphold the prior resolution to undo automatic reopening. Existing legacy disputed cases retain their original review path. Previous resolution and SLA history remain intact. Routine automatic designation additionally rejects critical and urgent categories. Browser and unit/integration expectations updated, full acceptance pending. No automatic closure was enabled.


## M23 retrieval and incident increment
Offline model fingerprint identifies the pgvector index. `python -m scripts.populate_embeddings --local --limit 800` populates approved synthetic records on a pinned isolated database when a 768-dimensional local model is installed and configured. Live complaint queries remain local; verified reference hashes and historical resolutions are returned. Empty/unavailable index falls back to existing local in-memory semantic retrieval and reports the basis. Candidate incidents use case/whitespace-normalized locality and same category/time constraints, lexical match or optional local semantic similarity; links remain suggestions, not calibrated or confirmed duplicates. No real model artifact installation or deployment configuration was performed. Tests added but full acceptance remains pending.


## M24 communication increment
An allowlisted typed citizen tool registry and loopback-only authenticated simulation inbox now accept email/WhatsApp/SMS commands for draft creation, explicit draft confirmation, owner-scoped tracking and clarification. A transaction includes the command and replay receipt; duplicate message UUIDs with changed payload fail, successful retries return the stored receipt, and per-account limits apply. No provider headers or untrusted free text grant authority. Only existing isolated identities are accepted. Citizen UI in isolated mode exposes create draft, tracking and clarification; confirmation is available through the existing citizen assistant (or explicit API command). The n8n adapter records a deterministic local acknowledgement of assignment/reassignment, not a remote workflow run. Cumulative retry attempt counts and sanitized failure classifications persist. No actual external provider integration, phone/email verification, autonomous work-order completion or external deployment changes in this increment. Add full integrated tests at M28. Existing production routes and policies retained.


## CI repair, live adapter and M25 increment
Canonical default imports preserve the original SQL manifest and strict comparison; explicit isolated replacement imports retain the dataset fingerprint. Added WhatsApp/SMS labels in all four regional catalogs. Live HTTPS outbound adapters for Resend, WhatsApp Cloud API and n8n are gated by operator configuration and recipient consent. Provider acceptance is recorded separately from delivery; ambiguous delivery cannot auto-retry. Actual activation and authenticated inbound webhook integration are outstanding. M25 advisory runs now store actual model/algorithm, status and trace correlation with the AI_SYSTEM audit entry; no model confidence invented. See docs/LIVE_COMMUNICATION.md. New checks remain pending until CI runs.
