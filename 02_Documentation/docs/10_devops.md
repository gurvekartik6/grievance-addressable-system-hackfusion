# JanSahayak AI --- Infrastructure, DevOps, Deployment and CI/CD Design

**Version:** 1.0 · **Status:** Proposed staged deployment design

## 1. Deployment objectives

Provide reproducible local development, secure test/staging
environments, and a reliable demo deployment. Production-scale
infrastructure is a target architecture, not a requirement to deploy
every component immediately.

## 2. Environment strategy

  -----------------------------------------------------------------------
  Environment             Purpose                 Data
  ----------------------- ----------------------- -----------------------
  Local                   Developer workflow and  Synthetic fixtures
                          integration             

  CI                      Automated tests/builds  Ephemeral synthetic DB

  Staging/demo            Judge and team          Synthetic/sanitized
                          validation              only

  Production (future)     Real service operations Governed real data
                          after approvals         
  -----------------------------------------------------------------------

Never use production citizen data in public demo or CI.

## 3. Initial deployment topology

``` mermaid
flowchart TB
    U[Browser] --> EDGE[HTTPS ingress / reverse proxy]
    EDGE --> WEB[Next.js frontend]
    EDGE --> API[FastAPI API]
    API --> DB[(PostgreSQL + pgvector)]
    API --> OBJ[(Private object storage)]
    API --> OUT[(Outbox table)]
    OUT --> WORKER[Background worker]
    WORKER --> LLM[Approved LLM/STT/TTS providers]
    WORKER --> OBS[Langfuse / OpenTelemetry]
    API --> OBS
    WORKER --> DB
```

For local development use Docker Compose for PostgreSQL/pgvector, object
storage, observability services as needed, API, frontend, and worker.

## 4. Container strategy

-   Multi-stage builds.
-   Non-root runtime user.
-   Minimal base images.
-   Pin dependencies and image versions.
-   Health checks.
-   Read-only filesystem where practical.
-   Drop unnecessary Linux capabilities.
-   No secrets in image layers.
-   Separate frontend, API, and worker images if deployment requires
    independent scaling.
-   Scan images for known vulnerabilities.

## 5. CI pipeline

``` mermaid
flowchart LR
    A[Pull request] --> B[Formatting and lint]
    B --> C[Type checks]
    C --> D[Unit tests]
    D --> E[Integration and migration tests]
    E --> F[API contract and OpenAPI diff]
    F --> G[Security and secret scans]
    G --> H[Build images]
    H --> I[Deploy preview/staging]
    I --> J[Smoke and E2E tests]
    J --> K[Approval]
    K --> L[Release]
```

Required gates: - Formatting/lint. - Static type checks. -
Unit/integration tests. - Migration validation. - Contract
compatibility. - Secret and dependency scanning. - Container build and
scan. - Critical Playwright journeys. - AI evaluation regression suite
for changed prompts/models.

## 6. Deployment process

1.  Build immutable artifact from a tagged commit.
2.  Run migration compatibility checks.
3.  Back up database before risky schema changes.
4.  Apply backward-compatible migrations.
5.  Deploy API/worker.
6.  Run readiness and smoke tests.
7.  Deploy frontend.
8.  Monitor error rate, latency, queue age, and workflow failures.
9.  Roll back application if needed; database rollback must follow a
    reviewed migration strategy.
10. Record release and migration versions.

Prefer expand-migrate-contract for schema changes. Avoid destructive
migration in the same release as code that still uses old columns.

## 7. Configuration and secret management

-   Environment-specific configuration.
-   Secret manager for production credentials.
-   Short-lived credentials where supported.
-   Rotation process and owner.
-   No secrets in GitHub Actions logs or artifacts.
-   `.env.example` contains placeholder names only.
-   Restrict provider keys by environment and quota.

## 8. Scaling path

Start with a single API deployment and separate worker. Scale in this
order based on measured bottlenecks: 1. Increase worker concurrency
within provider/database limits. 2. Add API replicas behind ingress. 3.
Tune PostgreSQL indexes and connection pooling. 4. Add Redis for
demonstrated caching/rate-limit need. 5. Add durable workflow engine
such as Temporal if long-running workflow requirements exceed current
approach. 6. Add Kafka if event volume/consumer isolation justifies it.
7. Consider Qdrant if vector workload exceeds pgvector operational
envelope. 8. Kubernetes only when operational/team maturity justifies
it.

Do not introduce these technologies solely for a diagram.

## 9. Observability and alerting

Metrics: - API request rate, latency, and error ratio. - DB pool
saturation and slow queries. - Worker queue age and throughput. - Outbox
unpublished count and oldest event age. - Workflow duration, retries,
stuck workflows. - LLM/provider latency, errors, and spend. -
Notification success/failure. - Disk/storage utilization.

Logs: structured, correlated, PII-minimized.

Traces: OpenTelemetry across API and worker; Langfuse for sanitized
LLM/agent traces.

Alert on user-impacting conditions and actionable thresholds; tune
thresholds from baseline.

## 10. Backup and disaster recovery

-   Automated encrypted PostgreSQL backups.
-   Point-in-time recovery where supported.
-   Object storage versioning/backup policy.
-   Restore drills with documented RPO/RTO targets approved by project
    owners.
-   Verify database and object-store consistency.
-   Protect backups with separate credentials and access policy.
-   Document recovery sequence and incident owner.

Do not claim recovery objectives until tested.

## 11. Demo deployment profile

A cost-conscious demo may use: - Managed PostgreSQL with pgvector or a
controlled hosted DB. - One API instance and one worker. - Frontend
hosting. - Private object storage. - Langfuse with sanitized traces. -
Synthetic dataset only. - Rate-limited provider keys and fallback
behavior.

Confirm provider quotas, data processing terms, region, and public trace
sanitization before the demo.

## 12. Definition of done

-   [ ] Local environment reproducible from README.
-   [ ] CI gates pass.
-   [ ] Secrets absent from repository and images.
-   [ ] Staging deployment reproducible.
-   [ ] Health/readiness checks work.
-   [ ] Logs/metrics/traces correlated.
-   [ ] Backups and restore test completed.
-   [ ] Rollback and migration process documented.
-   [ ] Demo environment uses synthetic data only.

## 13. Next artifact

**Testing Strategy, Quality Engineering and Reliability Plan.**
