# JanSahayak AI

Multilingual public grievance management and agent-assisted case coordination. The platform separates citizen intake, independent review, department execution and administration. It is a release candidate, not an authorized government service or a verified production release.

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

Use Python 3.11+ and Node.js 22. Install backend dependencies from the repository root:

```sh
python -m venv .venv
# Activate the virtual environment for your operating system.
python -m pip install -e ".[dev,ai]"
```

Copy `.env.example` to `.env` and configure a separate, authorized testing database. Do not commit credentials. Use [the isolated Neon runbook](docs/isolated-neon-testing.md) for remote demo setup, database migration and account provisioning. Existing provisioned accounts must not be reseeded.

```sh
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In a separate terminal:

```sh
cd frontend
npm install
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

## Policy and integrations

- Citizen confirmation precedes submission.
- Protected and uncertain grievances retain independent review and department-scoped access.
- Routine autonomous fulfillment is restricted to authorized isolated synthetic cases with validated mock receipts. It does not represent real civic work.
- Historical evidence, sentiment and predicted SLA warnings are advisory.
- n8n, Resend and WhatsApp delivery code requires configured authorized providers. Simulation is explicitly distinguished from external delivery.
- Review, execution, resolution, dispute and audit records remain persistent.

See [live communication configuration](docs/LIVE_COMMUNICATION.md) and [release operations](docs/08_release_runbook.md). Older milestone reports in `docs/` are historical records, not current installation instructions.

## Release checks

The full six-job GitHub Actions workflow remains available for manual dispatch and pull requests. Ordinary development pushes do not trigger it. All checks must pass on the intended release commit before the project is treated as verified.

Current limitations include pending full end-to-end acceptance, live provider verification, reproducible frontend dependency locking and complete security audits. Never run acceptance tests or seed mock identities on production.
