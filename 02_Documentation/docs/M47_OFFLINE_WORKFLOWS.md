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

## M47.6 — Resumable evidence uploads and cross-device reconciliation

The following implementation is now present on `main`:

- `backend/app/infrastructure/object_storage.py`: private S3-compatible multipart adapter, short-lived part URLs, server-side AES256 encryption, object verification and short-lived download URLs.
- `backend/app/api/v1/endpoints/offline_attachments.py`: owner-scoped initiate, part URL, remote-part reconciliation, completion and authorized download endpoints.
- `backend/app/models/registry.py` and `migrations/versions/07_m47_resumable_uploads.py`: durable upload-session metadata linked to `grievance_attachments`.
- `frontend/lib/offline-crypto.ts`: binary AES-GCM encryption/decryption for locally staged evidence.
- `frontend/lib/offline-attachments.ts`: encrypted local staging, stable attachment IDs, S3 multipart upload, remote-part reconciliation and resumable retries.
- `frontend/app/civic-access.tsx`: citizen evidence staging and resume controls. Uploaded images are sanitized server-side, EXIF metadata is discarded, and evidence remains explicitly unverified.
- `backend/app/api/v1/endpoints/offline_sync.py`: role-scoped `GET /offline/snapshot` for citizen, department and officer worklists, plus command synchronization.
- `frontend/app/offline-citizen-cache.tsx`: encrypted citizen intake, draft, tracking, lifecycle and timeline snapshots; dependency-aware citizen command synchronization.
- Citizen offline submission now queues a profile upsert, idempotent server draft creation, and a separate explicit citizen confirmation. The server resolves the draft ID through the acknowledged create-operation receipt. Dependent commands are synchronized in ordered rounds; the official grievance receipt appears only after server acknowledgement.
- `frontend/app/offline-staff-cache.tsx` and `frontend/app/staff-desk.tsx`: encrypted staff worklists and recently opened case details, plus queued assignment, work-order and resolution commands.
- Officer resolution proposals and independent approvals can be queued and replayed; the existing resolution service still enforces assignment, completed work, evidence, policy and independent-review rules.
- Uploaded private attachments are surfaced through the existing authorized site-evidence view with short-lived signed download URLs.

### Object-storage deployment configuration

Configure these backend environment variables in Render (or the selected backend host):

- `OBJECT_STORAGE_ENDPOINT`: HTTPS S3-compatible endpoint.
- `OBJECT_STORAGE_REGION`: provider region.
- `OBJECT_STORAGE_BUCKET`: private bucket name.
- `OBJECT_STORAGE_ACCESS_KEY` and `OBJECT_STORAGE_SECRET_KEY`: write credentials, stored only as host secrets.
- `OBJECT_STORAGE_PRESIGN_SECONDS`: 60–900 seconds; default 600.

Production settings now require a configured HTTPS object-storage endpoint and credentials. The bucket must remain private and must not allow anonymous reads.

Configure bucket CORS for the exact deployed frontend origins only. Permit `PUT`, allow the required signed request headers, expose the `ETag` response header, and set a short preflight cache lifetime. Do not use wildcard origins for production. The frontend cannot complete multipart uploads unless the object store exposes ETag to the browser.

Example S3 CORS policy (replace the origin with the exact Vercel production domain and add the exact staging domain separately):

```json
[
  {
    "AllowedOrigins": ["https://YOUR-VERCEL-DOMAIN"],
    "AllowedMethods": ["PUT", "GET", "HEAD"],
    "AllowedHeaders": ["*"],
    "ExposeHeaders": ["ETag"],
    "MaxAgeSeconds": 300
  }
]
```

Run the database migration before deploying the backend:

```powershell
alembic upgrade head
```

Install the updated project dependencies so the backend includes `boto3`.

### Cross-device consistency model

The server remains the source of truth. Each authenticated device refreshes its role-scoped worklist from the API when online. Offline snapshots are encrypted and bound to the identity issuer/subject. Offline commands use stable operation IDs and server-side idempotency. On reconnect, the server revalidates the actor's current grants, department/assignment scope, grievance version and legal workflow transition. A second device therefore sees the committed server state on its next refresh; stale queued commands become conflicts or rejections rather than overwriting newer work.

## Remaining integration and release gates

The following are still required before production release:

- Configure a real private S3-compatible bucket, credentials and exact-origin CORS. No storage credentials or bucket have been provisioned by this code change.
- Apply migration `07_m47_resumable_uploads` to the intended database. Do not run migrations against production until the migration is reviewed and a backup/rollback plan exists.
- Verify object-store lifecycle rules to abort incomplete multipart uploads after the application's two-day upload-session expiry; the application does not yet run a scheduled S3 multipart cleanup worker.
- The current resumable uploader supports JPEG and PNG evidence up to 15 MB. Server-side sanitization converts uploads to metadata-stripped JPEG and marks them unverified. PDF/video and arbitrary document uploads are not enabled.
- A citizen can stage evidence for a previously synchronized grievance. Evidence for a brand-new offline grievance must be attached after its explicit submission is synchronized and the server assigns a grievance ID; the UI does not yet automate pending-draft-to-new-grievance attachment binding.
- The offline snapshot is bounded to 100 records per page. The current UI does not yet implement automatic pagination for worklists exceeding one page.
- Staff snapshots contain the authorized queue and recently opened case details saved on that device; they are not a full export of every case in the department. Open and encrypt the required case details while online before relying on them offline.
- Not every possible workflow command is enabled offline. In particular, protected-case actions and unimplemented staff mutations remain online-only. Never bypass human review or role checks to broaden offline support.
- Cross-device reconciliation depends on the user reconnecting and refreshing/synchronizing. Real-time push delivery to disconnected devices is not possible; there is no claim that another device instantly receives changes while offline.
- Run frontend production build, backend lint/tests, migration tests, S3-compatible integration tests, browser restart tests, concurrent duplicate completion tests, expired-upload recovery, account-switch tests and two-device lifecycle tests. These could not be executed through the repository write integration in this session.

Do not claim the complete lifecycle is production-verified until those release gates pass. Keep the local/queued/acknowledged/conflicted/rejected distinction visible and preserve the server as the sole authority for official workflow state.
