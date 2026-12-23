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

The following incremental implementation is now present on main:

- `frontend/lib/offline-crypto.ts`: PBKDF2-derived AES-256-GCM encryption, device salt and encrypted verifier in IndexedDB, explicit unlock verification, and reset of the local verifier/salt.
- `frontend/lib/offline-queue.ts`: encrypted-payload-only operation metadata queue, account binding, dependencies, retry metadata, acknowledgement/conflict/rejection states.
- `frontend/lib/offline-snapshots.ts`: encrypted, role-scoped snapshots with expiration.
- `frontend/lib/offline-attachments.ts`: account-scoped encrypted Blob staging and upload-state metadata.
- `frontend/lib/offline-sync.ts`: dependency-aware batch synchronizer, recovery of interrupted uploads, retry on unknown outcomes, and explicit server result states.
- `frontend/lib/offline-api-transport.ts`: authenticated client for the backend batch synchronization endpoint.
- `backend/app/api/v1/endpoints/offline_sync.py`: bounded authenticated batch endpoint. Each operation commits independently and returns an operation-level acknowledgement, conflict, rejection, or deferred result.
- `backend/app/services/idempotency.py`: transactional idempotency helper. Repeated operation IDs with the same request return the original stored result; reuse with a different body conflicts.
- Existing staff mutation routes now support optional idempotency keys for officer assignment/designation, work-order creation, work-order status updates, and department assignment approval. Existing clients that omit the header retain their current behaviour.
- Citizen resolution acceptance and dispute routes support optional idempotency keys. Citizen draft creation already had a durable idempotency implementation and is available through the batch endpoint.
- `frontend/app/private-draft.tsx`: citizen encrypted copy now supports opt-in automatic saving after the user unlocks/enables it. The passphrase remains in component memory only and is not persisted.
- `frontend/app/offline-staff-cache.tsx` and `frontend/app/staff-desk.tsx`: department/officer authorized grievance queue snapshots can be encrypted locally and restored; selected staff mutations can be queued offline and explicitly synchronized after reconnect.

## Remaining integration and release gates

The following are deliberately not claimed as complete:

- The new encryption/key lifecycle needs independent security review and browser tests. The current passphrase-derived key design is a local-device protection layer, not protection against compromised same-origin JavaScript or a compromised device.
- Citizen automatic local persistence is opt-in and applies to the existing encrypted conversation snapshot. It is not silent server submission. The citizen must reconnect and explicitly save/review before server submission.
- Staff offline queueing currently supports the explicitly mapped assignment/designation, work-order creation, and work-order status update commands. Other staff workflow actions remain online-only until they receive equivalent idempotent server handlers and queue mappings.
- The department/officer snapshot currently stores the authorized grievance queue. Full case detail, officer work-order queue, support-request detail, evidence and attachments are not all included in the snapshot.
- The offline sync endpoint supports citizen draft creation, department assignment, officer work-order creation/update, and citizen resolution acceptance/dispute. It does not yet support every possible workflow command.
- `frontend/lib/offline-attachments.ts` stages encrypted attachments locally, but resumable server-side upload is not implemented. The repository's existing site-evidence flow accepts bounded JSON/base64 evidence; a resumable object-storage upload protocol and storage provider are not currently established by this increment.
- Full citizen → department → officer → resolution → citizen confirmation/dispute across multiple disconnected devices has not been exercised.
- TypeScript checks, Python lint/type checks, frontend production build, backend tests, browser restart tests, concurrent duplicate-operation tests, quota tests and security review remain required before deployment.

Do not enable offline execution for any command not listed in the supported sync endpoint. Never show a local queue acknowledgement as an official grievance, assignment, approval, or resolution. Server authorization and current-version checks remain authoritative.
