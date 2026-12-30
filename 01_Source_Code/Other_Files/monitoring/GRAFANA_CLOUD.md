# Grafana Cloud monitoring for JanSahayak AI

This setup uses Grafana Cloud's managed Metrics Endpoint integration. It does not require a self-hosted Prometheus server, Grafana server, Docker, or Kubernetes.

## Current telemetry already implemented

The FastAPI service exposes Prometheus/OpenMetrics text at:

`GET /api/v1/metrics`

The endpoint:
- Requires an independent Bearer token configured as `DEVOPS_SCRAPE_TOKEN`.
- Returns 404 when the secret is not configured and 403 for invalid credentials.
- Excludes the metrics endpoint and DevOps admin endpoints from request counters.
- Exposes bounded, low-cardinality HTTP request counters, latency histogram, in-flight requests, process age, security response counters, database pool gauges, and infrastructure probe metrics where available.
- Does not use request paths, request IDs, user IDs, IP addresses, grievance IDs, complaint text, or payload values as metric labels.

The metrics are process-local. If the Render service runs multiple instances, each instance maintains its own counters. The Metrics Endpoint integration must be configured to scrape the service URL; do not interpret these counters as globally aggregated across multiple independent processes unless each process is separately scraped and labeled.

## 1. Configure the Render secret

In the Render dashboard, open the `jansahayak-api` web service and add:

- Key: `DEVOPS_SCRAPE_TOKEN`
- Value: a randomly generated secret of at least 32 characters.

Generate a value in PowerShell:

```powershell
$bytes = New-Object byte[] 48
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$token = [Convert]::ToBase64String($bytes)
$rng.Dispose()
$token
```

Copy the value directly into Render's environment variable. Do not commit it to Git, paste it into an issue, or put it in frontend environment variables. Render's Blueprint declares this variable as `sync: false`, so the value must be supplied in the Render dashboard.

Save the environment change and wait for the service redeploy to finish.

## 2. Verify the protected endpoint

Use PowerShell, replacing the URL and token locally:

```powershell
$api = "https://YOUR-RENDER-SERVICE.onrender.com"
$token = "YOUR_DEVOPS_SCRAPE_TOKEN"
Invoke-WebRequest -Uri "$api/api/v1/metrics" -Headers @{ Authorization = "Bearer $token" }
```

A successful response should be HTTP 200 with Prometheus text content. Do not share the token or a screenshot containing it.

Expected metric families include:
- `jansahayak_http_requests_total`
- `jansahayak_http_duration_seconds`
- `jansahayak_http_inflight`
- `jansahayak_process_age_seconds`
- `jansahayak_http_security_responses_total`

The database and worker metrics depend on the corresponding probes and services being available.

## 3. Configure Grafana Cloud Metrics Endpoint

1. Create or open a Grafana Cloud stack: https://grafana.com/products/cloud/
2. In the stack, open **Connections** and find **Metrics Endpoint**.
3. Create a scrape job for the public HTTPS URL:
   `https://YOUR-RENDER-SERVICE.onrender.com/api/v1/metrics`
4. Select **Bearer token** authentication and enter the same `DEVOPS_SCRAPE_TOKEN` value configured in Render.
5. Start with a 60-second scrape interval to limit unnecessary requests.
6. Save/install the integration and wait for at least two scrape intervals.

Grafana Cloud's Metrics Endpoint integration scrapes publicly accessible HTTPS Prometheus/OpenMetrics endpoints and stores the results in managed Grafana Cloud Metrics. The endpoint supports Basic and Bearer authentication.

## 4. Verify metrics in Grafana Cloud

Open **Explore**, select the Prometheus-compatible metrics data source, and run:

```promql
jansahayak_http_requests_total
```

Other useful initial queries:

```promql
sum by (status_class) (rate(jansahayak_http_requests_total[5m]))
```

```promql
sum(rate(jansahayak_http_requests_total{status_class="5xx"}[5m]))
/
clamp_min(sum(rate(jansahayak_http_requests_total[5m])), 0.001)
```

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(jansahayak_http_duration_seconds_bucket[5m]))
)
```

```promql
jansahayak_http_inflight
```

A quiet application may have no request samples yet. Generate a few normal, non-sensitive health/API requests before deciding that ingestion is broken.

## 5. Alerts to configure

Create Grafana-managed alert rules after confirming the metric names and data are arriving:

- API scrape missing / no fresh samples.
- HTTP 5xx ratio above 5% with a minimum request-volume guard.
- p95 API latency above 2 seconds with a minimum request-volume guard.
- Database probe unavailable.
- Worker heartbeat unhealthy.

Use the existing expressions in `monitoring/alerts.yml` as a starting point. They are not automatically installed into Grafana Cloud by this document; create equivalent Grafana-managed rules and configure a contact point (for example, email).

## 6. Scope and limitations

- This first integration monitors the FastAPI backend. It does not automatically provide Vercel edge, browser, or Neon internal infrastructure metrics.
- Vercel frontend performance should be monitored using Vercel Web Analytics / Speed Insights or an appropriate Grafana Cloud frontend integration.
- Neon database platform metrics should be connected through the Neon/Grafana integration if available for the account/plan. The API's database probe and pool gauges are not a substitute for Neon internal metrics.
- Render platform CPU, memory, deploy events, and instance-level telemetry require Render's supported metrics/log integrations or an external integration; they are not all exposed by the application's `/metrics` endpoint.
- The existing `/admin/devops` view is a protected application diagnostic projection. It is separate from Grafana Cloud dashboards.
- Do not add personal data, grievance text, citizen identifiers, precise locations, authentication tokens, or high-cardinality labels to telemetry.
- Keep Grafana Cloud access tokens and the Render scrape token in their respective secret stores. Rotate the scrape token in both places together if it is exposed.

## Official references

- Grafana Cloud Metrics Endpoint integration: https://grafana.com/docs/grafana-cloud/observe-and-act/monitor-infrastructure/integrations/integration-reference/integration-metrics-endpoint/
- Metrics Endpoint reference setups: https://grafana.com/docs/grafana-cloud/observe-and-act/monitor-infrastructure/integrations/metrics-endpoint-reference-setups/
- Grafana Cloud Metrics: https://grafana.com/docs/grafana-cloud/send-data/metrics/metrics-prometheus/
- Grafana Cloud pricing and free tier: https://grafana.com/products/cloud/
