# Release candidate operations

## Architecture

Citizen, grievance officer, department officer and administrator Next.js workspaces use Auth0 OIDC PKCE and scoped FastAPI permissions. Neon PostgreSQL stores case data, policy, audit, outbox, workflow metadata and vector evidence. LangGraph local advisory is separate from authorized human execution. Gemini accepts only approved synthetic examples after consent. Langfuse receives metadata, not complaint text.

## Configuration

Use the existing Render and Vercel production projects and Neon main. Do not put secrets in source or browser variables. Server settings: DATABASE_URL, DATABASE_SSL=verify-full, ENVIRONMENT=production, OIDC_ISSUER, OIDC_AUDIENCE, OIDC_JWKS_URL, OIDC_AUTO_PROVISION_CITIZENS, CORS_ORIGINS, GEMINI_API_KEY, LANGFUSE_ENABLED and Langfuse credentials. Vercel uses the existing NEXT_PUBLIC_API_BASE and public OIDC configuration. The consumed STAFF_BOOTSTRAP_SHA256 can be removed from Render after verifying the permanent marker and active administrator. Never expose the original code.

DURABLE_INTAKE_CHECKPOINTS=true enables metadata-only stage resume using existing LangGraph checkpoint tables; enable after confirming table permissions. No complaint text or locality is persisted by the intake graph. DISTRIBUTED_RATE_LIMITS=true limits authenticated access and Gemini requests via database quota records. EMBEDDED_WORKER=true uses the web process. For always-on processing, use a separately approved paid worker with command python -m scripts.execution_worker, the same Neon main connection and necessary AI configuration. Set EMBEDDED_WORKER=false only after the worker is confirmed. A free web service may suspend.

## Release gates

Require all existing CI jobs (verify, postgres, frontend, dependency-security) for the exact commit. Check Render and Vercel production SHA alignment, readiness, CORS and provider diagnostics. Keep previous known-good deployment IDs. If a deployment fails, roll back both services to the same known-good commit using provider dashboards. Do not roll back database migrations automatically. A release tag denotes verified acceptance, not merely committed code.

## Backups

Use the existing Neon restore window and approved encrypted private backups. Configure a scheduled backup job on a trusted host with restricted credentials and encrypted storage. Run pg_dump --format=custom against the direct verified-TLS connection; protect the archive with access controls and encryption. Record checksum, timestamp and retention policy. Never commit dump files or publish CI artifacts containing live data. Restore to an explicitly disposable database, never overwrite main without separate authorization. Backup scheduling and paid hosting are operator configuration, not claimed active.

## Demonstration

Use fictional profiles and grievance descriptions. Administrator issues separate staff invitations; scoped staff activate via their portal. Citizen submits and tracks; reviewer requests clarification or approves; department confirms assignment, designates and acknowledges, completes work orders and adds resolution evidence; independent reviewer approves; citizen accepts or disputes. Administrator reviews operations, history and synthetic simulation. Use a distinct reviewer for dispute resolution. Gemini demonstration requires explicit consent. Do not enter real personal information.

The worker records a shared heartbeat at most once per 30 seconds in existing operational records; the admin dashboard reports recent activity or error, including for a separate worker process. This is a heartbeat, not proof of provider availability.

## Executable backup and deployment gate

The repository includes `scripts/encrypted_backup.py`. It requires a trusted always-on backup host, PostgreSQL client compatible with the server version, `age`, a private `PGSERVICEFILE` and `PGPASSFILE`, an explicitly approved direct Neon host, a private backup directory and an age recipient file. Configure `PGSERVICE`, `JANSAHAYAK_BACKUP_EXPECTED_HOST`, `JANSAHAYAK_BACKUP_DIRECTORY`, and `JANSAHAYAK_BACKUP_RECIPIENT_FILE`. The program uses read-only pg_dump, streams directly to encryption, and creates a SHA-256 checksum. No unencrypted dump is written and no data is uploaded. The operator may schedule `python -m scripts.encrypted_backup` daily using a private host scheduler; do not run this in public CI. Keep the private decryption identity separate. Choose retention and storage based on approved policy. No schedule or storage is provisioned by this commit.

The `release-gate` GitHub Actions job depends on the four existing checks and fails unless all pass. Render Blueprint declares `autoDeployTrigger: checksPass`; for an existing non-Blueprint-managed service, set **After CI Checks Pass** in Render settings. Configure Vercel Deployment Checks to require the same successful release gate before promotion. This repository-side gate is not itself a provider configuration change. Keep current production domains available and verify synchronization after promotion.

Cross-department support uses primary requests and separately authorized receiving departments. Cancel only pending requests, and complete confirmed supporting work before resolution. Advisory recommendations record human investigation/dismissal decisions without executing them. Gemini failures return labeled local evidence; the operations dashboard reports the last observed provider outcome, not guaranteed current availability. Intake records its recovery mode and an opaque trace reference where tracing starts.
