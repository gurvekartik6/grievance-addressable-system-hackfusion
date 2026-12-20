# M52 performance notes

## How to read the measurements

The baseline used the original versions of the changed files at 76af4d7. The comparison ran locally against the same disposable PostgreSQL 17 integration fixture with the notification migration removed or applied as appropriate. Four pairs ran in alternating order. Each run made a first request per route, 30 sequential warm requests and a burst of eight concurrent requests per route. Each cell below shows the median across four runs. The p95 column uses the nearest-rank percentile within each run. Burst measures the slowest request in each group of eight. Times are milliseconds. Each cell shows baseline → candidate.

The harness runs HTTPX in-process with synthetic role grants. It excludes the public network, Auth0, provider inference, Render startup and Neon wake-up. Random caller IDs produce empty personal queues. No complaint is registered. First request times include route initialization and depend on route order. The test exercises reads and read-only intake. Mutation correctness is covered separately by integration tests. Timing changes on unchanged endpoints show the effect of host variability. Use query counts to evaluate eliminated database round trips.

| Route | SQL calls | First | Warm median | Warm p95 | Burst max |
|---|---:|---:|---:|---:|---:|
| `health/live` | 0 → 0 | 3.36 → 5.68 | 0.48 → 0.51 | 0.72 → 2.02 | 0.74 → 2.54 |
| `health/ready` | 1 → 1 | 10.65 → 13.88 | 1.95 → 2.34 | 2.52 → 4.51 | 18.06 → 23.95 |
| `categories` | 1 → 1 | 56.62 → 85.39 | 4.17 → 5.37 | 6.69 → 7.45 | 38.48 → 40.33 |
| `me` | 1 → 1 | 17.68 → 29.28 | 3.71 → 4.11 | 5.67 → 6.54 | 27.36 → 31.60 |
| `citizen/drafts` | 1 → 1 | 10.77 → 13.46 | 4.99 → 5.02 | 8.30 → 7.88 | 36.97 → 39.12 |
| `citizen/grievances` | 1 → 1 | 12.91 → 14.38 | 5.79 → 5.42 | 9.60 → 8.00 | 40.22 → 49.03 |
| `workspace/access` | 0 → 0 | 46.05 → 50.19 | 1.11 → 1.23 | 2.54 → 2.92 | 9.04 → 12.66 |
| `workspace/notifications` | 1 → 1 | 8.70 → 11.42 | 5.40 → 5.25 | 8.02 → 7.71 | 101.22 → 117.14 |
| `citizen/intake-assistance` | 1 → 1 | 51.53 → 52.59 | 7.04 → 7.14 | 10.59 → 10.98 | 48.05 → 52.23 |
| `admin/operations` | 11 → 7 | 51.64 → 43.95 | 17.77 → 13.88 | 28.62 → 21.14 | 127.84 → 116.98 |
| `admin/operations/failures` | 2 → 2 | 10.68 → 15.09 | 7.79 → 8.06 | 12.64 → 10.88 | 53.18 → 64.83 |
| `admin/service-performance` | 3 → 3 | 27.54 → 34.78 | 10.99 → 10.72 | 17.18 → 16.12 | 72.38 → 78.27 |
| `workspace/role-context` | 0 → 0 | 1.55 → 2.09 | 1.30 → 1.29 | 3.62 → 2.77 | 10.09 → 11.36 |
| `workspace/grievances?mode=department` | 1 → 1 | 14.56 → 16.05 | 6.48 → 6.87 | 11.21 → 13.01 | 51.86 → 53.66 |
| `workspace/support-requests` | 1 → 1 | 12.37 → 15.47 | 5.94 → 6.53 | 11.81 → 10.80 | 44.47 → 42.01 |
| `workspace/department-options` | 1 → 1 | 8.71 → 9.38 | 4.58 → 5.02 | 6.86 → 8.50 | 33.91 → 39.22 |
| `workspace/grievances?mode=officer` | 1 → 1 | 12.46 → 14.00 | 6.40 → 6.16 | 10.47 → 11.91 | 48.67 → 51.16 |
| `officer/work-orders` | 2 → 2 | 14.54 → 16.02 | 8.09 → 7.49 | 14.49 → 13.29 | 51.48 → 58.80 |
| `workspace/completed-work` | 1 → 1 | 8.29 → 9.93 | 5.63 → 4.96 | 9.44 → 8.51 | 40.65 → 35.49 |

## Reproduction and deployment

Run `python -m scripts.profile_m52` from the repository root with development dependencies and the isolated integration database configuration. Use ENVIRONMENT=testing and pin JANSAHAYAK_TEST_DB_HOST to the loopback host in DATABASE_URL. Use the same synthetic data and model configuration on both sides. The profiler prints SQL count, first time, warm median, warm p95 and eight-client maximum in that order. It never contacts an external API endpoint.

Run the normal Alembic upgrade to revision `06_m52_notification_reads` outside a wrapping transaction. The migration uses concurrent indexes on the two inbox ownership paths. The read changes are compatible with the previous schema. Check index validity after interrupted builds.

The service and database are in Singapore and AWS us-east-1 respectively. Test a co-located deployment separately before any infrastructure move. The existing outbox continues to process enrichment and delivery. The worker defers the first vector indexing pass by 20 seconds. The interface can cancel optional analysis while draft persistence continues independently.

For live validation, enable debug timing logs temporarily to compare warm and first-process requests by route template, then correlate slow SQL fingerprints with agent stage durations. First-process requests can be readiness checks. Measure real cold starts from the client as well. The browser records up to 100 recent measurements per API method group in the Performance timeline. Use the Network panel for specific requests. Avoid exporting tokens or complaint data. The free provider limits and external authentication still require live validation.

## Findings and limits

The operations endpoint eliminated four statements per request. Its median improved from 17.77 to 13.88 ms and its p95 from 28.62 to 21.14 ms. Intake latency was essentially unchanged in this local fixture. The department queue p95 rose from 11.21 to 13.01 ms, so these runs do not demonstrate a universal improvement. The support queue fixture did not exercise a full page of populated work orders.

Before release, sampled Render logs included intake stages up to 19,762 ms, retrieval up to 9,916 ms and classification up to 3 ms. These are individual observations, not a production percentile. The production database did not expose pg_stat_statements. Sequential scan counts alone cannot establish execution time. The local notification plan scanned and sorted the table before indexing.

The browser smoke test used a 390-pixel viewport, 350 ms latency and 100,000 bytes per second download. One initial home load took 3.73 seconds and navigation to the citizen page succeeded. Portal browser fixtures use mocked providers. Production cold starts, live provider accuracy and authenticated end-to-end response times remain unmeasured.
