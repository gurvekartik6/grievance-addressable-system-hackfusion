# M05 — bounded offline intelligence prototype
Based on M04.4 and docs 05/06. Adds deterministic synthetic-only lexical retrieval with category filtering, restricted evidence exclusion, source IDs and hashes, policy/clarification gates, optional LangGraph interrupt/resume prototype. Resume never authorizes execution. No API or worker wiring; only use synthetic inputs because graph checkpoints retain descriptions. Policy and category inputs are not authoritative live records. No LLM, embeddings, vector index, classification model, duplicate detection, durable checkpoints, Langfuse, multilingual extraction or production integration yet. Jaccard overlap is a relevance heuristic, not confidence. Install `pip install -e ".[dev,ai]"` to execute graph test. Local tests: 34 passed, 5 skipped (4 PostgreSQL and 1 LangGraph). No Neon writes in M05.

## Outstanding M04 acceptance checklist
- [ ] Full ingestion of 20 departments, 30 categories, 800 historical rows
- [ ] Full repeat-import verification
- [ ] Complete schema comparison including constraints and indexes
- [ ] Live citizen registration tests
- [ ] Live governance transaction tests
- [ ] Live outbox concurrency, retry and dead-letter tests
- [ ] OIDC integration and continuous outbox worker

## Outstanding M05 acceptance checklist
- [ ] Install LangGraph and execute interrupt/resume test
- [ ] Durable checkpoints with PII minimization and authorized resume
- [ ] Live evidence adapter, embeddings, pgvector indexing, evaluation
- [ ] Structured classification and multilingual intake
- [ ] Duplicate candidates, verification and risk signals
- [ ] Trusted case/policy loading and authenticated orchestration wiring
- [ ] Agent traces, bounded retries, observability and integration tests
