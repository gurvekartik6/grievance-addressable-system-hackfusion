# JanSahayak AI

[Current database review and release checks](docs/release-review.md)

[HackFusion audit and reproducible judge scenarios](audit/README.md) · Local verification, 19 December 2026

Multilingual public grievance management and agent-assisted case coordination. Citizens submit complaints to departments. Department administrators assign work and verify results, officers handle their own cases and the system administrator reviews disputes. It is a release candidate, not an authorized government service or a verified production release.

## M43.1 staff access

1. Sign in to **Admin → Staff accounts**. Each department has one separate **Department email** contact field; setting it records the contact address but does not create a mailbox or grant login access. Use the staff invitation controls separately to invite staff accounts. Select **Invite officer** to add multiple staff members to the department; the department-administrator role remains limited to one active or pending invitation per department. Set an expiry and generate a single-use invitation. The code is shown once: share it privately. Staff open **Department administrator** or **Officer** according to the invitation, sign in through Auth0 with that exact verified email, then enter their name and code under **Activate invited staff account**. If the code is lost, revoke the pending invitation in **Invitation history** and issue a replacement. A department contact alone cannot redeem an invitation. Each staff invitation is bound to that email and department. The app does not send passwords.
2. For returning staff, sign in once to synchronize the verified address on the same issuer and subject. In **Staff accounts**, expand the matching account marked **Review required**, confirm its role and one department, then save. A missing or conflicting address is never inferred. Preserve existing assignments by mapping their owners to Officer in the same department. Reassign open work before moving an officer to a different role or department. Revoke and reissue unused invitations and approvals that predate M43.1. If you preapproved a returning staff member before their first sign-in, revoke the pending approval and confirm their existing account instead.
3. In **Department → Officers**, approve a verified officer address directly without a code, monitor workload and activate or deactivate accounts. Deactivating an officer returns unfinished work to **Queue → Unassigned**. An address reserved by a pending invitation cannot also be approved here. The application checks account status on each request. Provider sign-in and the Auth0 account itself are separate.
4. In **Queue**, the department administrator checks the case, selects an available officer, records the reason and chooses **Approve and assign**. The officer selects **Accept complaint**, **Start work** and **Submit resolution** with evidence. The department verifies the result. The citizen can close it or dispute it. **Admin → Disputes** handles independent review.
5. Protected assignments require explicit clearance in **Admin → Staff accounts**. Keep the initial system administrator account. Additional system administrator invitations are disabled. A legacy role alone cannot confer the new permissions.

Deploy the API and worker from the same revision as the frontend. The new staff screens require workflow version 43. This release uses existing tables and initializes scoped grants transactionally. No production reseed is needed. Auth0 must supply a verified email in the signed API access token or via UserInfo for the same subject. The login flow always requests openid and email. First-time code redemption requires a profile-free local login. When citizen auto-provisioning is disabled, an unprovisioned identity cannot reach the enrollment form. The prior production auto-assignment switch has no effect on the new manual assignment path.

## Architecture

| Layer | Responsibility |
| --- | --- |
| `frontend/app` | Next.js routes, citizen/staff workspaces and reusable UI |
| `frontend/lib` | API client, identity-provider login, localization and session helpers |
| `frontend/lib/locales` | Language catalogs, separate from translation lookup logic |
| `frontend/styles` | Global, responsive and component styling in explicit cascade order |
| `backend/app/api/v1` | FastAPI request validation and authorized endpoints |
| `backend/app/api/v1/endpoints/workspaces` | Account, staff and department API projections with shared scope rules |
| `backend/app/services` | Grievance lifecycle, execution, delivery, recovery and audit |
| `backend/app/agents` | LangGraph advisory workflows, policy signals, retrieval and tracing |
| `backend/app/domain` | Domain and policy rules |
| `backend/app/models` | SQLAlchemy persistence models |
| `backend/app/infrastructure` | Database engine and sessions |
| `migrations` | Alembic schema history |
| `data/source` | Original synthetic category, history and department datasets |
| `scripts` | Explicit operator commands, import, worker and diagnostics |
| `tests` and `frontend/tests` | Regression, integration and release acceptance checks |

The application uses PostgreSQL/pgvector, FastAPI, Next.js/React, LangGraph and optional Gemini and Langfuse integrations. Deployment configuration is retained for Render and Vercel; Docker is optional.

## Development setup

Use Python 3.12 and Node.js 22 for the reference deployment (Python 3.11+ remains supported by the manifest). Install backend dependencies from the repository root:

```sh
python -m venv .venv
# Activate the virtual environment for your operating system.
python scripts/install_dependencies.py --profile development --editable
```

Copy `.env.example` to `.env` and configure a separate, authorized testing database. Do not commit credentials. Use [the isolated Neon runbook](docs/isolated-neon-testing.md) for remote demo setup, database migration and account provisioning. Existing provisioned accounts must not be reseeded.

```sh
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In a separate terminal:

```sh
cd frontend
npm ci
npm run dev -- --hostname 127.0.0.1
```

Configure `frontend/.env.local` using `frontend/.env.example`. For isolated local accounts use the local API base and `NEXT_PUBLIC_ISOLATED_DEMO=true`. Do not expose isolated credentials or services publicly. Production uses its configured verified identity provider, HTTPS and scoped grants.

## Dataset lifecycle

The three CSV files in `data/source` are the canonical synthetic inputs. Operational historical retrieval reads imported database evidence. Use the validated importer only against an independently authorized isolated database. Replacement evaluation packs require an isolated target and are not mixed into existing reference records.

SQL exports are derived artifacts, not source files. The retained `data/import_batches/manifest.json` describes the reference export. Generate fresh files only when an offline SQL export is required:

```sh
python -m scripts.export_ingest_sql reports/generated/synthetic_import.sql
python -m scripts.export_batches reports/generated/import_batches
```

The output directory for batches must not already exist. Offline export is not a replacement for transactional application ingestion, target validation or integration testing.

### Fresh evaluation packs and offline semantic retrieval

Use an independently authorized fresh isolated database and the existing isolated configuration.
The optional semantic dependency is separate from the hosted baseline:
```sh
python scripts/install_dependencies.py --profile semantic --editable
```
Install a vetted local multilingual sentence-transformer model with 768-dimensional output (for example paraphrase-multilingual-mpnet-base-v2) in an operator-controlled directory, and set LOCAL_EMBEDDING_MODEL_PATH to that directory. No live complaint text is sent to an external embedding provider. Keep model artifacts immutable and restart the service when changing them.

For a new evaluation pack only, on a fresh isolated target:
```sh
python -m scripts.data_validation.manifest --source-dir path/to/pack
python -m scripts.seed_isolated_demo --source-dir path/to/pack
python -m scripts.dataset_readiness --source-dir path/to/pack --build-index
```
The seed creates 21 scoped identities per department plus four global isolated identities; generated evaluation credentials are written to a new private local file. Never reseed an existing account set. For the original pack, omit --source-dir. An already imported pack can be checked without --build-index; the command exits nonzero when data/policies or semantic coverage are incomplete. The report includes source hashes, policy counts, dataset-derived geographic matching and actual indexed coverage. Locality matches are hints only, not jurisdiction authorization.

## Policy and integrations

- Citizen confirmation precedes submission.
- Protected and uncertain grievances retain independent review and department-scoped access.
- Routine autonomous fulfillment is restricted to authorized isolated synthetic cases with validated mock receipts. It does not represent real civic work.
- Historical evidence, sentiment and predicted SLA warnings are advisory.
- Citizen grievance confirmation can queue a privacy-minimal Resend receipt to the verified OIDC email bound to the exact citizen identity; protected cases are excluded. Other Resend, WhatsApp, Twilio SMS and n8n account updates remain opt-in through the existing consent and allowlist controls. External structured intake uses verified consent and expiring account-bound capabilities. Simulation is explicitly distinguished from external delivery; real provider provisioning is not claimed. See [transactional receipt setup](docs/LIVE_COMMUNICATION.md#citizen-grievance-confirmation-receipt-resend).
- A department administrator approves and assigns each complaint. Officer acceptance creates the primary work order inside the same transaction. A workflow callback never establishes actual civic completion.
- Review, execution, resolution, dispute and audit records remain persistent.

See [live communication configuration](docs/LIVE_COMMUNICATION.md) and [release operations](docs/08_release_runbook.md). Older milestone reports in `docs/` are historical records, not current installation instructions.

## Incident coordination and predictive SLA

Department administrators can confirm or reject suggested relationships between currently eligible cases. Confirmed members retain their own tracking, permissions, work orders and resolution decisions. The department administrator chooses an eligible officer for each case. Lead-case work events produce replay-safe in-app progress notices to confirmed members, without copying evidence or closing their complaints. This is coordination, not automatic shared fulfillment.

The predictive worker uses verified historical duration, elapsed case and stage time, scoped department capacity, blocked work orders and recurrence counts. Its estimates are uncalibrated advisories; deadlines, approvals and officer authority are unchanged. Department administrators can review recommended interventions.

## Release checks

The full six-job GitHub Actions workflow remains available for manual dispatch and pull requests. Ordinary development pushes do not trigger it. All checks must pass on the intended release commit before the project is treated as verified.

M42 stabilization fixes are documented in [M42 stabilization](docs/M42_STABILIZATION.md). The dependency-only workflow resolves npm and Python constraints on main and commits only those files if the branch head is unchanged. See [dependency constraints](locks/README.md). The source-only stabilization pass does not establish that resolution succeeded. Full acceptance, live provider verification, installed dependency vulnerability checks and completion of any outstanding source-review findings remain pending. Never run acceptance tests or seed mock identities on production.

## DevOps and system health
The administrator workspace includes a metadata-only infrastructure monitoring centre. See [M42.1 DevOps setup and privacy boundaries](docs/M42_1_DEVOPS.md) for optional Prometheus, Grafana, OpenTelemetry, GitHub Actions reads and security scanning. Unconfigured services are shown as unconfirmed or not configured; no external monitoring activation or passing security scan is implied.

All four dependency files were committed at `d7da049`. Release CI and Render require the committed target constraints; frontend CI uses npm ci. Windows and other Python targets retain explicit local manifest-only fallback. Actual installs and release acceptance remain M43.

The default Docker image, Render and acceptance CI enforce the committed Linux x86-64 Python 3.12 constraints. The local Compose command also disables raw access logging. Other Python targets use an explicitly separate development environment.

## Offline-first citizen portal
Installable PWA, offline public guidance in five languages, low data mode and in-memory citizen conversation preparation during connection loss. Private API calls and authentication remain network-only. Reconnection requires explicit online save/review and confirmation. See [PWA privacy and acceptance](docs/M42_3_PWA.md).

## Citizen access and jurisdiction
Consent-based assisted draft preparation, private site evidence, reviewer-approved community incident subscriptions and two-person pre-assignment jurisdiction correction. See [Civic access and routing](docs/M42_4_CIVIC_ACCESS.md) for safeguards and acceptance requirements.

Final pre-acceptance source corrections are recorded in [M42 final integration review](docs/M42_FINAL_INTEGRATION_REVIEW.md). Application, browser, provider and deployment acceptance are tracked separately in M43.

Pre-acceptance deployment configuration and safe defaults are recorded in [the deployment environment audit](docs/M42_ENVIRONMENT_AUDIT.md).

## n8n workflow integration

Import the [assignment event workflow](integrations/n8n/JanSahayak_Assignment_Workflow.json) and follow the [isolated journal, credential and callback setup](integrations/n8n/README.md). The export remains inactive and carries no secrets. Actual grievance assignment, SLA escalation and delivery authorization stay in the backend.
