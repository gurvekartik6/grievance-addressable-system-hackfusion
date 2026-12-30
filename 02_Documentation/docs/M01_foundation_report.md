# M01 — Engineering foundation increment

Baseline: supplied HackFusion ZIP. Existing design documents and datasets preserved.
This increment addresses portions of roadmap phases 0 and 1, not their full exit criteria.

## Verification
- Source validator: 20 departments, 30 categories, 800 historical grievances; zero errors under implemented rules.
- Pytest: 8 passed locally. Covers source data, broken reference, duplicate ID, sensitive closure, metadata, liveness, unconfigured readiness, blocked writes.
- Alembic offline upgrade: succeeded, 789 lines of PostgreSQL SQL generated. No live migration executed.
- Python compileall: succeeded.
- CI workflow added but not executed remotely.

## Decisions and limitations
- Removed .env and bytecode from distribution. Rotate credentials from original archive if active.
- Consolidated runtime requirements in pyproject.toml; requirements.txt installs the local project. Dependencies are bounded but not locked.
- Department writes fail closed in every environment until authentication and authorization are implemented. This is a temporary availability tradeoff, not an authorization solution. Reads remain unprotected.
- Validation rejects malformed CSVs and inconsistent identifiers, joins, policy flags and dates; it does not certify every possible data constraint. Source data unchanged. No database ingestion attempted.
- No database credentials used, no deployment performed. asyncpg unavailable in review environment; live database integration and clean dependency installation not verified.
- All 14 design documents were inventoried and roadmap requirements inspected; full line-by-line design audit and PDF guide review are outstanding.
- Remaining foundation work: Next.js scaffold, Docker Compose, pgvector, OIDC and scoped authorization, structured trace integration, database integration tests, reproducible dependency lock and remote CI verification.
- Subsequent phases: provenance-aware imports, grievance lifecycle, policy engine, LangGraph, RAG, workers and UI. No agentic AI implementation claimed in M01.
