# grievance-addressable-system-hackfusion
# JanSahayak AI
### Agentic AI-Powered Grievance Redressal System

JanSahayak AI is an Agentic AI-powered grievance redressal platform designed to simplify citizen grievance management through intelligent classification, historical case retrieval, policy-based decision-making and autonomous backend execution.

The system aims to automate routine grievance workflows while ensuring sensitive cases receive appropriate human oversight.

## Key Features

- **Multilingual Grievance Intake:** Accept complaints through text and voice in Marathi, Hindi and English.
- **Intelligent Classification:** Automatically identify grievance categories, severity and responsible departments.
- **Historical RAG:** Retrieve similar historical grievances and resolution precedents.
- **Policy-Based Decision Engine:** Enforce sensitive-case and identity-protection policies.
- **Autonomous Backend Execution:** Create grievances, assign departments, update statuses and generate work orders.
- **SLA Intelligence:** Monitor deadlines and identify potential delays and escalations.
- **Duplicate Detection:** Identify potentially related grievances without silently merging records.
- **Human-in-the-Loop:** Route sensitive and uncertain cases to human officers.
- **Webhook Integration:** Trigger mock external workflows.
- **Notifications:** Simulate email and WhatsApp status updates.
- **Observability & Auditing:** Track agent execution, tool calls, decisions and AI_SYSTEM actions.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI |
| Agent Orchestration | LangGraph |
| LLM | Gemini / OpenAI |
| Database | PostgreSQL |
| Vector Search | pgvector |
| ORM | SQLAlchemy |
| Observability | Langfuse |
| Background Processing | Python Workers |
| Deployment | Docker |

## Dataset

The project uses three synthetic datasets supplied for HackFusion 4.0:

1. `grievance_category_master.csv` – Category, department mapping, SLA and policy configuration.
2. `mock_grievance_history.csv` – Historical grievance records for RAG and analysis.
3. `department_directory.csv` – Department information, jurisdiction and mock integration channels.

**Note:** All supplied records and contact information are synthetic. They are intended exclusively for development and demonstration.

## Responsible AI Principles

- No automatic rejection of grievances.
- No automatic liability determination.
- Sensitive and identity-hiding cases must remain under human review.
- Historical cases are supporting evidence, not authoritative decisions.
- AI decisions must be explainable and auditable.
- Citizen privacy and identity protection must be maintained.

## Project Status

🚧 **Under Development**

The project is being developed as a modular, production-oriented prototype with an emphasis on system design, backend engineering, reliable database operations and responsible AI.

## Expected Outcome

A working grievance redressal platform that demonstrates how Agentic AI can understand citizen requests, make policy-compliant decisions, execute backend actions and maintain complete operational traceability.

---

**HackFusion 4.0 | Agentic AI for Intelligent Grievance Redressal**

## Foundation milestone M01: local verification

Use Python 3.11 or 3.12 in an isolated virtual environment, from the repository root:

```sh
python -m venv .venv
# Activate the virtual environment for your shell.
python -m pip install '.[dev]'
python -m scripts.data_validation.validate
python -m pytest -q
python -m uvicorn backend.app.main:app --reload
```

Without a database URL, liveness works and readiness returns HTTP 503.
To connect to your own TLS-enabled PostgreSQL instance, copy `.env.example`
to `.env` and configure DATABASE_URL privately. Run `alembic upgrade head`
only against a database you are authorized to migrate. Never use the supplied
synthetic contacts for real communications.

Department POST/PATCH deliberately return 503 until verified identity and
scoped authorization are integrated. Read endpoints are not yet access-controlled;
do not expose this milestone to the public. This is not a production release.
See `docs/M01_foundation_report.md` for verification and remaining work.

## M02 local engineering preview

Copy `.env.example` to `.env`, set a strong URL-safe `POSTGRES_PASSWORD`, then `docker compose up --build -d`. The API is bound to localhost. Import synthetic data with `docker compose exec api python -m scripts.ingest`. Imports are insert-only and atomic; existing deterministic IDs are retained, not updated. History is stored as isolated synthetic evidence, not operational grievances. Do not use this import in a live citizen database.

Authentication requires an external issuer, API audience and trusted RS256 PEM public key (OIDC_ISSUER, OIDC_AUDIENCE, OIDC_PUBLIC_KEY). Use an API-specific audience distinct from the client ID. Provision users, external identities (provider `oidc` by default), roles, permissions and user_roles in the database through a trusted administrator. No public provisioning or login endpoint is provided. Global `department:read` and `category:read` permit reference reads; global `department:write` permits creation, and global or matching department-scoped write permits patch. Category policy changes are not exposed. Static keys require manual rotation; full discovery/JWKS and PKCE UI remain pending.

Frontend: `cd frontend`, `npm install`, `npm run dev`. This is an accessible landing-page foundation, not a connected dashboard.

Integration tests: use a fresh disposable PostgreSQL database with pgvector installed, set DATABASE_URL, DATABASE_SSL=disable only for isolated local testing, run `alembic upgrade head`, then `RUN_DB_INTEGRATION=1 pytest tests/test_postgres_integration.py -q` (PowerShell: set `$env:RUN_DB_INTEGRATION='1'` first). Never point this test at production.

## M03 citizen intake

See [M03 report](docs/M03_report.md) for API, permissions, migration and limitations.

## M04 governance increment
See [M04 report](docs/M04_report.md) for policy provisioning requirements and limitations.

### M04.1
See [live integration report](docs/M04.1_report.md). Use the isolated Neon branch only for integration tests. Set DATABASE_SSL=verify-full and DATABASE_URL locally; never commit credentials.

## M04.2
See docs/M04.2_report.md for live sample verification and remaining blockers. Run `python verify_schema.py` on the isolated database for table/column comparison.

### M04.3 SQL-only ingestion fallback
Run `python -m scripts.export_ingest_sql data/synthetic_import.sql` to regenerate a transaction from the validated source files. Execute the generated file using psql with ON_ERROR_STOP enabled or a SQL client against the isolated Neon testing branch only. Repeat and verify counts by deterministic IDs. This is not a substitute for application integration tests. See docs/M04.3_report.md.

### M04.4 integration gate
Use only an isolated test database. Run `python -m scripts.ingest` twice, `python verify_schema.py`, then set `RUN_DB_INTEGRATION=1` and run `python -m pytest -v`. The new service-level governance and outbox tests are unverified until a direct PostgreSQL driver and connection are available. Do not promote main based on skipped tests.

## M05 prototype
See [M05 report and outstanding integration checklist](docs/M05_report.md). Offline synthetic evidence retrieval and optional LangGraph prototype only; not production wired.

## M05.1 Gemini demo
Install `pip install -e ".[dev,ai]"`. Configure `GEMINI_API_KEY` locally (never commit it). Gemini model and embedding model are configurable. `backend.app.agents.intelligence.assess_demo` is restricted to known nonprotected synthetic examples, with explicit external-processing opt-in. No API route is exposed. See `docs/M05.1_report.md` for limitations and remaining integration work.

## M05.2
See docs/M05.2_report.md. Run synthetic embedding population only on a migrated test database: `python -m scripts.populate_embeddings --allow-external-synthetic --limit 10`. Optional `LANGFUSE_ENABLED=1` enables metadata spans for synthetic semantic retrieval. Officer preview: GET /api/v1/officer/grievances/{case_id}/intelligence. No resume or execution endpoint.

### M06 governed execution
Use `execution:write` scoped to the target department (plus `review:sensitive` for protected cases). Existing human approval and current policy are mandatory. Supporting routes must already be confirmed; this milestone does not allow arbitrary new routes. Run `python -m scripts.execution_worker` for local notification/SLA event processing; no email/SMS delivery. Run `python -m scripts.check_connections --live` after rotating keys and configuring local `.env`. See `docs/M06_report.md` for limitations.

## M07 civic intelligence
See docs/M07_report.md. Global intelligence:admin permission required. GET /api/v1/admin/civic-intelligence and POST /api/v1/admin/civic-intelligence/simulate are advisory synthetic analytics only.

## M08
See [M08 report](docs/M08_report.md). Start frontend with `cd frontend`, `npm install`, `npm run dev`. Set `NEXT_PUBLIC_API_BASE` to the trusted backend API prefix (default http://localhost:8000/api/v1). Development bearer token only; no interactive OIDC yet.

## M08.1
See docs/M08.1_report.md. Open /citizen, /officer, /department or /admin and authenticate with a development access token. Run frontend translation test with Node 22: `node --experimental-strip-types --test tests/i18n.test.cjs` from frontend. Production build and OIDC remain pending.

### M09 hardening increment
See `docs/M09_report.md`. Configure `OIDC_JWKS_URL` to a trusted HTTPS provider key endpoint and `OIDC_ISSUER` / `OIDC_AUDIENCE` to expected API claims. Production requires HTTPS origins and verified database TLS. Interactive login is still pending. Use only an isolated synthetic test database; never run migrations against Neon main for demo verification.

### M09.1 public-client sign-in (unverified integration)
Copy `frontend/.env.example` to `frontend/.env.local`. Configure a trusted public OAuth/OIDC client supporting S256 and browser token endpoint CORS; register exact redirect `http://localhost:3000/` for development and the HTTPS origin root for deployment. Configure the backend issuer, API audience and JWKS separately. Scope must request an API access token accepted by the backend. No client secret belongs in frontend configuration. Login uses access tokens only; refresh/reload requires sign-in. See `docs/M09.1_report.md` for limitations and test results.

### M09.2 isolated operations
Before running the ingestion CLI or database diagnostic, set `ENVIRONMENT=testing`
and `JANSAHAYAK_TEST_DB_HOST` to the exact endpoint host independently verified
in Neon branch metadata. Never use the main endpoint. The host pin is not branch
attestation. Direct migration and test commands still require operator verification.

### M09.2.1 database acceptance
See docs/M09.2.1_report.md. Independently confirm the non-default testing branch's exact endpoint before setting ENVIRONMENT=testing and JANSAHAYAK_TEST_DB_HOST. Online Alembic and opt-in database tests now enforce the hostname guard. Use `python -m scripts.ingest` twice, then `python -m scripts.verify_import` and `python verify_schema.py` on the verified testing endpoint. Alternatively the supplied `data/import_batches` contains ordered SQL transactions and a SHA256 manifest for SQL-only operators; replay is insert-only, and content verification is still mandatory. Never execute on main. Offline Alembic generation is unchanged.

M09.3: see docs/M09.3_report.md for synthetic AI pipeline and remaining acceptance gates.

M09.4 partial clarification implementation: see docs/M09.4_report.md.

## Website staff invitations

Existing globally authorized administrators can open /admin → Invitations, select a role, generate a single-use code (1–72 hours), and share it privately. Staff register with separate identities and activate the selected workspace using the code. Citizen registration is unchanged. For a fresh deployment without any active global administrator, an authorized infrastructure operator must configure STAFF_BOOTSTRAP_SHA256 as the SHA-256 hex digest of a privately generated random setup code (32 random bytes, URL-safe). Register a separate administrator identity and use the private setup code in the ordinary staff activation form. Remove the environment variable after successful activation. A permanent database marker prevents reuse; the bootstrap is refused when an active global administrator exists. Never publish setup codes or add them to frontend variables. No direct database edits or new schema migrations are necessary. The existing demonstration staff roles are global; restrict real deployments to appropriately scoped staff and trusted administrators.

## Gemini demonstration workspace

Authorized reviewers can open Intelligence, select a fixed synthetic example and explicitly consent to a live Gemini classification and embedding query. A live grievance can use the same advisory endpoint only if its description exactly matches a permitted nonprotected synthetic dataset row and its category agrees with the source. No citizen identifiers, locality, arbitrary complaint text, or case records are sent to the provider. The result is advisory only and never updates routing or workflow state. Requires existing server-side GEMINI_API_KEY, network access and pgvector schema; empty semantic matches are possible if embeddings have not been populated. Provider failures are surfaced without blocking the local grievance workflow. Browser and unit tests mock the provider; use the actual UI for live provider acceptance.

## Staff operations and event recovery

Staff invitations optionally target an active department; a blank scope is explicitly global demonstration access. Existing accounts and invitations are preserved. Administrators can inspect invitation history, revoke pending invitations, and update the scope or active status of managed non-admin staff accounts. Administrative accounts are protected from changes through this interface. The execution worker now processes review and manual-enrichment events and quarantines unknown event types in the existing dead-letter queue. Department detail returns assignment acknowledgement and authoritative work-order totals; officer lifecycle includes clarification history.

## Finalization: local agent stages and monitoring

Automatic intake runs six bounded local LangGraph stages (classification, policy, retrieval, verification, risk, recommendation). The transactional outbox and database workflow records persist completed stage metadata; interrupted transactions are replayed from the start, not resumed at a partial stage. No complaint text is exported and no AI stage authorizes execution. Authorized officers may retry delayed enrichment or use manual review. The operations dashboard includes department filters, historical scenario visualization and configuration-only AI health indicators. Worker status is process-local; free web hosting can suspend it. Production-grade continuous processing requires an always-on worker and separately approved hosting configuration.

## Release candidate walkthrough (synthetic data only)

1. Sign in as administrator. In Invitations, issue a separate invitation for a grievance officer and department officer. Select the responsible department for scoped accounts, or explicitly choose global demonstration access for cross-department scenarios. Never share invitation codes publicly.
2. Register each staff identity separately, activate it using the role-specific invitation, and register an independent citizen. Use only fictional complaint and profile information.
3. Citizen: submit a draft and record its public reference. Officer: open Queue, review AI evidence and approve routing or request clarification. Use retry/manual review for delayed enrichment.
4. Department: confirm approved assignment, designate an eligible officer, acknowledge using that officer identity, create and complete work orders, then propose a resolution. Independent reviewer approves; citizen accepts or disputes. A different reviewer must assess a dispute.
5. Administrator: inspect Operations, service health, invitation history, recovery and synthetic historical intelligence. The simulation does not change live cases. Gemini demonstration requires consent and only sends approved synthetic examples.
6. Production acceptance checks and live provider diagnostics are a separate phase. Keep CI enabled; no release tag is warranted until verification. See scripts/production_smoke.py and scripts/check_connections.py. Backup and restore should be rehearsed in a disposable database. Never restore onto production without approval.

## Release operations

See [release candidate runbook](docs/08_release_runbook.md) for architecture, environment configuration, deployment gates, rollback, backups, and the four-role walkthrough. The optional durable intake graph persists only stage metadata and bounded advisory outputs; raw case text is kept in a local closure. The production quota service uses existing idempotency records and a separate transaction. Always-on hosting and scheduled backup storage require operator configuration.

## M13 — Agentic experience

The public homepage shows the designed six-stage intake architecture (explicitly illustrative), while authenticated case views render recorded stages only. Citizen conversational assistance is local, multilingual keyword-guided category matching against active database routes, and never sends complaint text externally; the existing editable draft and explicit confirmation remain authoritative. Department planning is a read-only policy-and-state-based recommendation; using a proposal fills the existing form, never executes it. The AI command center refreshes observed workflow and service data. Gemini remains consent-based and restricted to approved synthetic examples; no real citizen text is sent to Gemini. Background updates use polling, not streamed agent events.

## Civic-service interface refresh

The public portal uses a restrained civic-service design with a separate citizen registration and tracking route, clear service areas and staff entry points. The footer identifies the independent student project and directs actual grievances to official services. The citizen registration form remains the single source of draft fields; category suggestions are optional, local and advisory. Technical workflow and external synthetic AI details remain available in authorized workspaces. English, Hindi and Marathi interface labels and the current configured service categories/departments are localized. User-entered descriptions and evidence are intentionally not automatically translated.

## M14 release acceptance

See [M14 release acceptance](docs/M14_release_acceptance.md) for the final four-role demonstration, regression coverage, five-language acceptance, provider checks and approval gates. Do not treat automated CI or a trace reference as completed live acceptance.
