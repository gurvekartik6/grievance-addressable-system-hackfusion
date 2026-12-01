# JanSahayak AI — M14 release acceptance

## Release boundary

This independent student-developed hackathon project is not an official government service. Use fictional demonstration data only. The four portals operate on the same backend and authorization model. All live changes are human-authorized, case-version checked and audited. Local LangGraph intake uses deterministic policy, category, retrieval, verification, SLA and recommendation stages. Gemini is a separate consent-based synthetic-only demonstration, not autonomous processing of real complaints. Polling displays recorded state rather than invented live progress.

## Operator checklist

1. Verify CI release-gate on the exact main commit. Confirm Render live and Vercel READY for that same SHA. Confirm read-only production smoke passed (liveness, database readiness, anonymous protection, CORS, homepage).
2. Confirm Neon main has a recent healthy worker observation and no unexplained due/dead-letter events. A checkpoint reference is not proof of Langfuse delivery; verify the actual trace separately.
3. Open the website using separate browser profiles. Use the existing administrator to issue individual role-specific invitations. Do not disclose invitation codes, passwords or tokens. Activate grievance and department accounts from their respective portal. An additional independent reviewer is needed for disputes. Staff scope should match the synthetic service category.
4. Citizen: verify all five interface language choices, optional speech permission, editable transcript, local category suggestion, draft save, explicit confirmation, tracking and notifications. Use fictional locality and issue.
5. Reviewer: load case, review recorded agent stages and evidence, request clarification, review the response, reject once to return to triage, then approve for assignment.
6. Department: confirm routing, designate an eligible officer, acknowledge, create work, request departmental support using a separately scoped account, verify dependency blockers, complete work and submit a resolution with evidence.
7. Reviewer: independently approve. Citizen disputes. Another independent reviewer reopens. Repeat approval and new work, then independently approve and citizen accepts. Verify timeline, audit, notifications and active workload.
8. Administrator: examine operational filters, service observations, pending events, staff scope management, historical analytics and advisory recommendations. Test invitation revocation and prevent deactivation of an assigned officer.
9. Officer: open synthetic Gemini demo, select an approved example, consent and run. Confirm explicit completed provider result, verified semantic references and no self-duplicate; fallback is not a pass. Check the corresponding trace reference in Langfuse using the authorized dashboard. Do not send real complaint data to the provider.
10. Device acceptance: check mobile width, keyboard navigation, readable Marathi/Hindi/Gujarati/Telugu text, browser speech locale support, and confirmation cancellation. Browser voice recognition may use external browser services; use fictional text.
11. Record pass/fail, exact commit, role, action and sanitized symptom. Final approval belongs to the project owner. Create a stable release tag only after actual acceptance and synchronized production deployments.

## Test separation

CI uses disposable PostgreSQL, locally signed OIDC tokens and mocked browser identity/provider responses. It exercises real application permission checks, transactions and state transitions without altering Neon main data. CI success is not equivalent to real Auth0 sign-in, microphone recognition, Gemini availability or trace delivery. Current regional dictionaries cover the principal interface and staff vocabulary, but human review is needed for natural-language quality and dynamic user content remains unchanged.

## Hosting and future work

Free Render may suspend the embedded worker. Always-on hosting, private scheduled encrypted backup storage, provider-enforced deployment gates, additional asset/financial datasets and approved real-complaint external processing remain separate infrastructure/data decisions. See the release runbook for safeguards and rollback.

## M15 workflow and provider verification

Staff invitations now require an active department for non-administrator roles. Existing global staff must be scoped through the administrator UI; no existing staff grants are automatically changed. Work creation, updates and resolution require an acknowledged designated primary officer. Resolution evidence must cover every participating department in the current assignment cycle; reopening cancels old support routes without deleting historical work. Dependency escalation may report a confirmed prerequisite across scopes, but cannot mutate the other department's work. The planner polls while visible. The optional `AI_DIAGNOSTIC_RUN_ID` setting triggers a single synthetic-only provider diagnostic per unique ID in production. Results distinguish provider failure, verified retrieval and remotely visible Langfuse traces. Remove the setting after verification. No provider credentials or citizen data leave their designated trusted services.

## Request feedback and error recovery

The shared API client applies a bounded request timeout, recognizes safe business-rule errors, and never automatically retries a mutation. Request correlation IDs are available for support. Database conflicts, service failures, invalid inputs and unexpected exceptions return sanitized responses. Route transitions and long requests have accessible indeterminate indicators; slow requests show a wait message, not invented completion percentages. Failed draft saves preserve typed data. Browser acceptance checks a deliberately delayed category request and a conflict followed by a successful draft save. Real device review remains necessary.
