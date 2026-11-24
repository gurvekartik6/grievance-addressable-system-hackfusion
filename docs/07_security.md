# JanSahayak AI --- Security, Privacy, Access Control and Threat Model

**Version:** 1.0 · **Status:** Proposed security baseline

## 1. Security objectives

Protect citizen information, prevent unauthorized case access or state
changes, preserve integrity of public-service workflows, and make every
privileged operation accountable.

Security must be designed into APIs, workflows, data access, agent
tools, observability, and deployment. Hiding a field in the frontend is
not access control.

## 2. Assets and trust boundaries

### Assets

-   Citizen identity and contact details.
-   Complaint descriptions and locality data.
-   Sensitive/identity-hiding grievances.
-   Uploaded images, PDFs, audio, and derived OCR/transcripts.
-   Department assignments and work orders.
-   Policy configuration and approval decisions.
-   Historical dataset and source provenance.
-   Authentication tokens, service credentials, encryption keys.
-   Audit events, workflow checkpoints, and observability traces.

### Trust boundaries

1.  Citizen browser/mobile client → public API.
2.  Public API → domain services/database.
3.  Domain services → agent/LLM providers.
4.  Agent nodes → allowlisted domain tools.
5.  Application → object storage.
6.  Worker → outbox/event consumers.
7.  Admin interfaces → privileged operations.
8.  Internal observability → public judge-facing sanitized trace.

## 3. Threat model

  -----------------------------------------------------------------------
  Threat                  Example                 Mitigation
  ----------------------- ----------------------- -----------------------
  Broken object-level     Citizen guesses another Verify ownership/scope
  authorization           tracking ID             on every request

  Privilege escalation    Officer invokes         Capability and
                          district-admin endpoint attribute checks
                                                  server-side

  Sensitive data exposure Restricted identity     Field-level
                          appears in dashboard    authorization and
                                                  redaction

  Prompt injection        Uploaded document       Treat all evidence as
                          instructs agent to      untrusted; tool
                          expose records          allowlist

  Tool abuse              Model generates         Typed domain tools
                          arbitrary URL/SQL       only; no arbitrary
                                                  execution

  Duplicate side effect   Retry creates multiple  Idempotency and
                          work orders             reconciliation

  Race condition          Two officers overwrite  Optimistic concurrency
                          case                    and transaction

  Data poisoning          Malicious complaint     Provenance, review,
                          manipulates retrieval   input isolation

  File malware            Uploaded document       MIME checks, scanning,
                          contains malicious      private quarantine
                          payload                 

  Credential leakage      API key committed to    Secret manager,
                          Git                     scanning, rotation

  Trace leakage           Public Langfuse trace   Sanitization, access
                          exposes PII             control, synthetic demo
                                                  data

  Denial of service       Intake/upload flooding  Rate limits, quotas,
                                                  file limits,
                                                  backpressure

  Audit tampering         Privileged user edits   Append-only application
                          history                 path, restricted DB
                                                  role

  Insider misuse          Staff views unrelated   Scoped access, read
                          sensitive case          audit, anomaly
                                                  monitoring
  -----------------------------------------------------------------------

## 4. Identity and access architecture

Use OIDC/OAuth2 with PKCE for interactive clients. Validate issuer,
audience, signature, expiry, and required claims. Use short-lived access
tokens and secure refresh/session handling.

Authorization model: - RBAC: role/capability membership. - ABAC:
jurisdiction, department, assignment, case sensitivity, identity-hiding,
and citizen ownership. - Resource-level policy: actor + action +
resource + current state.

Example capabilities: - `grievance:create_own` - `grievance:read_own` -
`grievance:read_assigned` - `grievance:read_sensitive` -
`review:decide` - `work_order:assign` - `work_order:update` -
`policy:read` - `policy:publish` - `analytics:district_read` -
`audit:read`

Never authorize based only on a role string embedded in a client
request.

## 5. Sensitive and identity-hiding case handling

-   Category master is the source of truth for sensitivity and
    identity-hiding flags.
-   Sensitive/identity-hiding categories require human review and cannot
    be AI-auto-closed.
-   Identity data and complaint content should be separable.
-   Mask identity by default for roles that do not require it.
-   Grant unmasking capability narrowly and log each access.
-   Do not expose exact location or identity in public analytics.
-   Apply access controls to search, retrieval, exports, logs, and
    traces---not just case detail pages.

The citizen must still be able to access their own permitted case
information. Exact visibility rules require product/legal review before
production.

## 6. Data protection

-   TLS for all network traffic.
-   Encryption at rest for database, backups, object storage, and
    secrets.
-   Application-level encryption for highly sensitive fields where
    justified.
-   Key management and rotation policy.
-   Private object buckets; no permanent public URLs.
-   Short-lived signed URLs or authenticated download proxy.
-   Data minimization in events and telemetry.
-   Retention and deletion policy defined before production.
-   Backups encrypted and restore-tested.
-   Development uses synthetic data; production PII must never be copied
    into public demos.

## 7. Secure file processing

1.  Create upload intent after authorization.
2.  Enforce maximum size and allowlisted file types.
3.  Upload to private quarantine location.
4.  Validate file signature/MIME, checksum, and metadata.
5.  Run malware scanning.
6.  Move approved file to private evidence storage.
7.  Process OCR/vision in isolated worker.
8.  Store extracted observations separately from original evidence.
9.  Mark AI observations unverified until reviewed.
10. Log access and processing provenance.

Never execute uploaded content or follow embedded instructions.

## 8. Agent and LLM security

-   Treat all citizen text, retrieved cases, OCR, and documents as
    untrusted.
-   Prompt injection defenses are layered, not prompt-only.
-   Keep secrets and privileged system prompts out of model context.
-   No direct DB access for agents.
-   Tools use strict schemas, fixed operations, and service
    authorization.
-   Validate tool arguments and returned data.
-   Require policy evaluation before protected action.
-   Enforce human approval for gated actions.
-   Limit tokens, context size, request rate, and provider spend.
-   Redact sensitive fields before external model calls where feasible.
-   Record model/provider/version and sanitized result.
-   Never expose private chain-of-thought.

## 9. API and application security controls

-   Request schema validation and strict field allowlists.
-   Output encoding and safe rendering.
-   CSRF protection for cookie sessions.
-   Explicit CORS allowlist.
-   Security headers and secure cookies.
-   Rate limits and abuse detection.
-   Login/session anomaly controls.
-   SQL parameterization through ORM/query builder.
-   No arbitrary sorting/filtering expressions.
-   Dependency and container image scanning.
-   SAST, secret scanning, and software composition analysis in CI.
-   Error messages avoid stack traces and sensitive resource details.

## 10. Audit and monitoring

Audit: - Actor/service identity. - Action and affected resource. -
Timestamp, correlation, and trace IDs. - Policy version and decision. -
Approval identity and reason. - Before/after state references or safe
diff. - Result and failure code.

Also audit sensitive reads and identity unmasking. Restrict audit
access; protect from modification. Public traces must be synthetic or
sanitized and must not include complaint text, PII, precise addresses,
audio, or private evidence.

## 11. Incident response

Minimum response playbooks: - Suspected credential leak: revoke, rotate,
identify usage, audit. - Sensitive data exposure: restrict access,
preserve evidence, assess scope, notify according to applicable
policy. - Unauthorized case access: disable session/credential, inspect
audit, contain. - Malicious upload: quarantine, block processing, scan
affected storage. - Agent/tool abuse: disable affected tool/model path,
preserve traces, use safe manual workflow. - Database compromise:
isolate, rotate credentials/keys, restore trusted backups, verify
integrity. - Public trace leak: revoke public access, remove/replace
sanitized trace, inspect related logs.

Define incident owners, severity, escalation, communication, and
recovery procedures before production.

## 12. Security testing

-   Role/scope matrix tests.
-   Cross-user and cross-department IDOR tests.
-   Sensitive-case masking tests.
-   Prompt-injection and tool-abuse tests.
-   Upload malware/type/size tests.
-   Rate-limit and abuse tests.
-   CSRF/CORS/session tests.
-   Secret scanning and dependency scanning.
-   Audit tamper and audit failure rollback tests.
-   PII redaction tests across logs, traces, analytics, and events.
-   Backup restore and incident drill.

## 13. Open decisions

-   Identity provider and MFA policy.
-   Citizen authentication and account recovery.
-   Exact jurisdiction hierarchy.
-   Identity-hiding field visibility by role.
-   Data residency and retention requirements.
-   Encryption/key management provider.
-   Applicable legal/privacy obligations and review process.
-   Public observability trace publication process.

## 14. Definition of done

-   [ ] Threat model reviewed.
-   [ ] RBAC/ABAC policy catalog implemented and tested.
-   [ ] Sensitive data classification and masking rules approved.
-   [ ] Agent tools allowlisted and authorization checked.
-   [ ] File processing isolated and scanned.
-   [ ] PII redaction validated.
-   [ ] Secrets and key rotation configured.
-   [ ] Security CI checks active.
-   [ ] Incident response and backup restore exercises completed.

## 15. Next artifact

**Frontend UX, UI Architecture and Design System.**
