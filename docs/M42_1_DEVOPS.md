# M42.1 — DevOps and system health

## Implemented source architecture

The administrator workspace reads /api/v1/admin/devops and /api/v1/admin/devops/ci through existing OIDC and intelligence:admin authorization. No new staff roles or database migrations. The existing Operations dashboard remains available. The new dashboard renders real process counters, a bounded minute history, database and worker observations, aggregate workflow/tool statistics, current dead-letter history and commit-correlated CI/security results. No placeholder success metrics.

FastAPI ASGI middleware -> process-local counters and histogram -> independent bearer-authenticated Prometheus scrape -> optional Grafana.
The same middleware -> sampled independent OpenTelemetry root spans -> operator-owned OTLP HTTPS collector.
Admin-only endpoint -> bounded database observations and server-side read-only GitHub Actions requests -> dashboard.

## Privacy and status semantics

No raw URL, path parameter, query, headers, body, IP, user or grievance ID, SQL statement, prompt, model output or exception text is included in the new instrumentation. No automatic HTTP/SQL/LLM instrumentation and no client context propagation. The new exporter has its own tracer provider and exports only fixed infrastructure span names, coarse HTTP status class, timestamps and duration. Existing Langfuse remains separate. Database/agent aggregates and dead-letter observations remain within the administrator API, not external exports. The machine scrape credential is separate from OIDC and only grants aggregate infrastructure metrics; it cannot read administrator APIs or perform mutations. Keep the token random, private and at least 32 characters. Unconfigured scrape returns 404. Do not expose scrape secrets in frontend variables.

Counters and minute history are process-local and reset on restart. A response histogram p95 is an upper-bucket estimate, not an exact percentile; values beyond the maximum bucket are labelled. No uptime SLA is inferred from process age or successful polls. A current worker heartbeat is recent activity, not an end-to-end guarantee. API authentication requires the database; a total identity-store outage may prevent even the dashboard from loading. Unconfigured or failed observations are explicitly shown. History of dead letters reflects current records and their last update, not an immutable incident archive.

## Optional external setup

- GitHub: create an expiring fine-grained token restricted to this repository, Actions read-only, set DEVOPS_GITHUB_TOKEN on the backend. Do not reuse a broad write token. The repository is fixed by DEVOPS_GITHUB_REPOSITORY. Only allowlisted workflows/jobs, bounded responses, SHA, status, timestamps and constructed GitHub links are displayed. Cache TTL 90s. GitHub metadata is not forwarded to Grafana. Latest main workflow run may differ from the deployed commit.
- OpenTelemetry: set DEVOPS_OTLP_ENDPOINT to the exact operator-owned HTTPS OTLP HTTP traces endpoint (including /v1/traces), set DEVOPS_OTLP_AUTHORIZATION if required, set DEVOPS_TRACE_SAMPLE_RATE (default 0.1). Configure a private collector/Tempo or Grafana Cloud OTLP endpoint. No vendor credential is included. A configured exporter is not proof of successful delivery. Do not enable automatic instrumentation.
- Prometheus/Grafana local: choose supported pinned PROMETHEUS_IMAGE and GRAFANA_IMAGE (prefer reviewed digests), set DEVOPS_SCRAPE_TOKEN and independent GRAFANA_ADMIN_PASSWORD in local ignored environment. Store the exact scrape token without newline in ignored monitoring/scrape-token. Run `docker compose -f compose.yaml -f monitoring/compose.monitoring.yaml up -d` only on the isolated local stack. Grafana: http://127.0.0.1:3001; Prometheus: http://127.0.0.1:9090. Neither is public; Grafana anonymous access is disabled. Prometheus has no UI login; restrict local port and never publish it. Stop overlay when done. This is optional, not required for deployed admin dashboard.
- Remote Prometheus: scrape only over HTTPS with independent machine token, use the supplied PromQL/dashboard or map the datasource UID jansahayak-prometheus to an authorized datasource. Do not keep free-tier instances artificially awake; choose a monitoring policy consistent with hosting terms. Grafana alert notifications are not configured; Prometheus rules evaluate locally when deployed.
- Render exposes backend RENDER_GIT_COMMIT if available; otherwise set DEVOPS_RELEASE_SHA in deploy environment. Vercel exposes NEXT_PUBLIC_VERCEL_GIT_COMMIT_SHA when system environment variables are available; otherwise set NEXT_PUBLIC_RELEASE_SHA as build metadata. Missing identifiers stay unknown. No claims of deployment success from SHA alone.

## Security scanning

Manual Release security scans workflow audits installed Python and npm production dependencies and builds/scans a local container image with Trivy. It does not deploy or use production secrets. Scan status appears in CI/CD panel if configured. Findings must be remediated during M43; no passing scan is claimed. Existing six-job foundation acceptance workflow remains intact. Resolve genuine npm/Python lockfiles before release.

## Acceptance (deferred to M43)

Check administrator and denied-role behavior, independent scrape authentication, no payload/PII leakage in export, actual nonzero counters, process restart behavior, database/worker status, CI result matching, disabled-provider degradation, regional UI, mobile layout, local Grafana provisioning, and remote trace delivery if configured. No external accounts or live credentials provisioned by this source-only change.

Prometheus also exposes a short cached database connectivity observation and recent recorded worker heartbeat health when available. A missing heartbeat is omitted, not encoded as healthy. Local dashboard panels and alert rules cover both. The optional Render monitoring settings are intentionally not required blueprint inputs; configure only the integrations you intend to activate in the existing service environment.
