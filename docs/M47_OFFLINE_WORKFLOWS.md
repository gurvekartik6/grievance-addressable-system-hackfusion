# M47 — Multi-role offline-first workflow upgrade

## Purpose

Upgrade the existing citizen-focused offline preparation experience into a multi-role offline-first workflow platform without replacing the current PWA, service worker, authentication, grievance lifecycle, governance controls, or backend execution architecture.

This document is the implementation contract for the incremental upgrade. It does not claim that multi-role offline synchronization is already implemented.

## Preserve the existing security boundary

The current PWA deliberately caches only public assets and the public offline guide. Continue to enforce these rules:

- Never cache authenticated HTML, Next.js/RSC payloads, API responses, cookies, access tokens, grievance text, staff records, or private evidence in the service-worker Cache API.
- Keep authenticated data in a role-scoped IndexedDB layer, not the public cache.
- Do not weaken existing ownership, role authorization, protected-case rules, draft version checks, confirmation idempotency, audit history, or human approval requirements.
- A locally queued action is a pending command, not an official server-side state transition.
- Show an official receipt, assignment, approval, or resolution only after the server acknowledges and authorizes it.
- Do not automatically submit a grievance merely because connectivity returns.

## Target capabilities

### Citizen

- Persist an explicitly saved offline grievance draft and its metadata locally.
- Recover drafts after tab closure or browser restart, subject to device unlock and account reauthentication.
- Queue explicit create/update/confirm intent with stable operation IDs.
- Keep attachments in a separate upload queue.
- Synchronize and display the official tracking reference only after server acknowledgement.
- Cache a bounded, user-requested snapshot of previously synchronized tracking records.

### Department/reviewer

- Download a bounded, authorized worklist while online.
- Review cached grievance details offline.
- Prepare review notes and assignment proposals offline.
- On reconnect, revalidate role, case ownership, current case version, assignment eligibility, and policy before applying the command.
- Surface stale or rejected proposals for explicit review; never silently overwrite a newer server decision.

### Field officer

- Download only currently assigned work and the minimum evidence needed for the assignment.
- Record inspection notes, status proposals, timestamps, and evidence offline.
- Queue work updates with dependency references to the assignment and preceding actions.
- Revalidate assignment status and authorization on synchronization.
- Treat revoked assignments and stale resolution proposals as conflicts requiring review.

### Administrator

- Initially support read-only, bounded snapshots only where operationally necessary.
- Do not queue privileged policy, staff, role, or security configuration changes for offline execution in the first release.

## Shared local data model

Use native IndexedDB (no additional runtime dependency required initially). Define versioned stores behind a single repository module:

- operations: durable command envelope and synchronization state.
- snapshots: role-scoped, bounded server snapshots with server version and fetched-at metadata.
- attachments: locally staged binary evidence and upload metadata.
- metadata: schema version, account/tenant binding, device installation ID, and last successful sync cursors.

Every operation envelope must include:

- operation_id: client-generated UUID, stable across retries.
- account_id and actor_role: binding established from the authenticated server identity, never trusted from a user-editable payload.
- entity_type, entity_id, and command_type.
- payload_version and a validated command payload.
- base_version or server event cursor where the command is based on previously synchronized state.
- depends_on: operation IDs that must be acknowledged first.
- created_at_client, attempt_count, next_attempt_at.
- sync_state: queued, uploading, acknowledged, conflict, rejected, or needs_user_action.
- last_error_code without storing secrets or unnecessary personal data.

The operation queue must be append-oriented. Do not mutate an acknowledged operation into a different command. Corrections create a new operation linked to the previous one.

## Synchronization protocol

1. Trigger synchronization on authenticated app startup, an online event, visibility restoration, and explicit user action. Background Sync is an optimization only, never the sole mechanism.
2. Verify that the current authenticated account matches the local queue's account binding. Require reauthentication when necessary.
3. Request a server sync session/capability response that defines allowed command types, payload limits, and supported protocol version.
4. Upload operations in dependency order, preserving each operation ID across retries.
5. The server enforces idempotency on the actor/account scope and operation_id and stores the canonical result.
6. The server independently authenticates and authorizes every operation. Client-supplied role, ownership, department, officer identity, and status are never authoritative.
7. The server validates current entity version and workflow transition. Return an explicit acknowledgement, conflict, or rejection per operation.
8. Upload attachments separately using bounded/resumable upload sessions; link them to a grievance only after authorization and consent checks.
9. Download only role-authorized changes after the last acknowledged cursor.
10. Persist server acknowledgements and downloaded cursors transactionally before showing synchronized status.

A transport timeout is an unknown outcome, not proof of failure. Retry with the same operation ID and let the server return the original result.

## Conflict and workflow rules

- Never use last-write-wins for grievance status, assignment, approval, resolution, dispute, or reopen transitions.
- A stale base_version returns a conflict containing the current server version and safe reconciliation metadata.
- Commands with unmet dependencies remain queued.
- A rejected or conflicted command remains visible to the user with a reason and a safe next action.
- Official workflow transitions remain server-authoritative.
- Department assignment and officer resolution proposals are not official until accepted by the server.
- Citizen confirmation/dispute continues to use the existing server lifecycle and idempotency protections.

## Privacy and device security

The existing passphrase-encrypted device vault is a manual recovery mechanism; do not silently repurpose it as a background queue key.

Before persisting authenticated private data, implement an explicit device-unlock/key lifecycle:

- Bind local data to the authenticated account and device installation.
- Use a reviewed Web Crypto design with non-extractable keys where appropriate, explicit unlock/recovery semantics, and key rotation/revocation behaviour.
- Do not persist passwords, bearer tokens, refresh tokens, or passphrases in IndexedDB/localStorage.
- Minimize snapshot size and retention; support user sign-out and account-switch cleanup without silently destroying unsynchronized work.
- Explain that browser-local encryption cannot protect data on a compromised device or against same-origin script compromise.
- Never claim remote revocation can erase a device that remains permanently offline.

This key lifecycle is a prerequisite for persistent authenticated multi-role queues; do not ship a plaintext queue as a shortcut.

## Service worker policy

Keep the current public-only cache allowlist and network-only API/private route behaviour. Increment the cache version only when public cached assets change. The service worker may notify an open client that connectivity changed, but it must not independently read or transmit private IndexedDB records.

## Incremental delivery plan

### M47.1 — Shared offline storage and operation contracts

- Implement versioned IndexedDB schema and repository.
- Implement account binding, operation envelope validation, dependency ordering, and queue inspection.
- Add unit tests for migrations, atomic writes, duplicate operation IDs, ordering, and storage errors.
- No authenticated payload is persisted until the device key lifecycle is implemented.

### M47.2 — Citizen durable draft and sync

- Add explicit offline draft save/recovery using the approved device unlock flow.
- Adapt existing citizen draft create/update/confirm APIs to operation IDs and server acknowledgements.
- Preserve explicit citizen review and confirmation; no automatic grievance submission.
- Add restart, duplicate retry, interrupted sync, expired session, and account-switch tests.

### M47.3 — Field officer offline work

- Add bounded assignment snapshots and offline inspection/work proposals.
- Add attachment staging and resumable upload.
- Revalidate assignment and status version on the server.

### M47.4 — Department offline review and assignment

- Add bounded department worklist snapshots.
- Add offline review and assignment proposals.
- Revalidate current permissions, case version, department ownership, and assignment policy.

### M47.5 — End-to-end reconciliation and hardening

- Add delta download cursors, conflict UX, retention limits, storage quota handling, telemetry, and recovery tooling.
- Verify full citizen → department → officer → resolution → citizen confirmation/dispute lifecycle across disconnected devices.

## Required acceptance scenarios

1. Existing public-only service-worker cache policy remains intact; no private API/page data enters Cache Storage.
2. A locally saved citizen draft survives tab close and browser restart after the approved device unlock process.
3. Repeated synchronization of one operation ID creates exactly one server-side effect.
4. A lost response followed by retry returns the original canonical result.
5. An operation whose dependency is pending cannot overtake it.
6. An expired session pauses sync and preserves the local queue without exposing protected content.
7. Account switching cannot expose one account's cached records or operations to another.
8. A stale department assignment proposal is rejected or conflicted, never silently applied.
9. A revoked officer assignment cannot accept a stale offline resolution proposal.
10. Interrupted attachment upload resumes without duplicate evidence records.
11. Citizen confirmation and dispute preserve existing server idempotency and lifecycle rules.
12. Storage quota exhaustion is surfaced clearly; already queued operations are not falsely marked synchronized.
13. All role workspaces display the distinction between local, queued, acknowledged, conflicted, and rejected states.
14. Existing online workflows and protected-case restrictions remain unchanged.

## Implementation progress on main

The following shared primitives have been added:

- frontend/lib/offline-crypto.ts: PBKDF2-derived AES-256-GCM encryption, device salt and encrypted verifier in IndexedDB, explicit unlock verification, and reset of the local verifier/salt.
- frontend/lib/offline-queue.ts: encrypted-payload-only operation metadata queue, account binding, dependencies, retry metadata, acknowledgement/conflict/rejection states.
- frontend/lib/offline-snapshots.ts: encrypted, role-scoped snapshots with bounded expiry.
- frontend/lib/offline-attachments.ts: account-scoped IndexedDB attachment staging metadata and encrypted Blob storage.
- frontend/lib/offline-sync.ts: dependency-aware batch synchronizer with retry on unknown transport outcomes and explicit server result states.
- frontend/lib/offline-api-transport.ts: initial adapter for citizen draft creation, department officer assignment, officer work-order updates/resolution proposals, and citizen resolution acceptance/dispute.

## Remaining integration and release gates

These primitives do not yet constitute a complete offline-first lifecycle:

- The new device encryption has not been independently security-reviewed or exercised in browser tests. Passphrase-derived keys are re-derived when needed; no password or bearer token is stored.
- Citizen automatic draft persistence is not yet wired into the citizen workspace input lifecycle.
- Department and officer snapshots are not yet wired into their workspace screens or bounded queue download flows.
- The sync adapter is not yet safe for general production replay of all staff commands: server-side idempotency keyed by operation_id must be implemented and tested for each mutation before enabling automatic retries. Existing optimistic version checks are not a substitute for idempotency after an ambiguous network timeout.
- Attachment upload/resume API integration is not yet implemented; the current module only stages encrypted blobs locally.
- The full citizen → department → officer → resolution → citizen lifecycle has not been exercised across disconnected devices.
- Type checking, frontend production build, backend tests, browser restart tests, concurrency tests, and security review remain required.

Do not enable background or automatic replay for staff mutations until the backend idempotency gate is met. Keep explicit user-triggered synchronization and server-authoritative approvals during integration.
