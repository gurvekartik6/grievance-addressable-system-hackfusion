# M47 — production system health

The administrator System Health view uses independently bounded observations rather
than a single all-or-nothing database query. It never treats configured credentials
as successful provider access.

| Observation | Evidence |
| --- | --- |
| Database | SELECT 1 and elapsed milliseconds, independent of aggregate SQL |
| Worker | Shared heartbeat less than 90 seconds old; stale heartbeat is distinct from missing heartbeat |
| Gemini | Last classification observation or explicit synthetic diagnostic, with safe error code |
| Langfuse | Opt-in authentication, metadata-only test trace, then exact trace readback |
| Semantic retrieval | Separate synthetic embedding/search diagnostic for configured Gemini and optional offline local model |
| Prometheus | Authorized scrape observed by the API process; not proof of remote ingestion |
| OpenTelemetry | Last actual exporter success or failure, not proof of remote storage |

Monitoring failures return an allowlisted section name and generic status, never
database exception strings, URLs, secrets, or complaint data. Missing aggregates
are unavailable rather than zero. Historical provider observations are dated;
they are not guarantees of current uptime. All admin authorization and machine
scrape authentication remain unchanged.

## Production configuration and verification

Keep secrets only in the existing backend host environment. Gemini model IDs
may use the provider's `models/` prefix. Langfuse enable accepts 1, true, yes,
or on. Keep the correct provider keys and host settings; a configured value is
not proof of authentication or delivery.

The existing explicit `AI_DIAGNOSTIC_RUN_ID` opt-in receives one M47 diagnostic
per unique value (the ID is hashed and namespaced). Restarts do not repeat the
same M47 run. To request another bounded synthetic verification, set a new
unique ID and redeploy. No citizen text is transmitted; no grievance is created
or changed. The diagnostic writes only its operational observation records.
Missing or incompatible embedding indexes are not automatically populated;
review the existing index population procedure before any indexing operation.

For Prometheus, point the separately authenticated scraper at the API metrics
endpoint. An authenticated scrape updates the process-local observation time.
For OpenTelemetry, configure the HTTPS OTLP HTTP traces endpoint and applicable
authorization header, and a nonzero sample rate. Check the actual exporter
observation, then independently verify ingestion in the collector UI. Empty
settings remain not configured.

## Release gate

Run the existing manually dispatched Backend foundation workflow on main and
require all six jobs to succeed. Confirm Vercel and Render deploy the identical
commit; check the public readiness/liveness endpoints and the administrator
System Health panel. Local unit tests do not establish provider connectivity;
database integration tests must run only against a disposable PostgreSQL
database. Never use production credentials for the local regression test suite.
