# Judge walkthrough

The accompanying JanSahayak-Demo.mp4 is a silent, captioned 132-second replay of a synthetic run. [Recorded evidence](judge-trace.json) contains 33 case-linked actions from four workflows. Rows with the same timestamp can belong to one transaction. Alphabetical tie ordering does not establish execution sequence. A–D are aliases in submission order. No personal identifiers, complaint text or account credentials are needed.

| Segment | Show the judge | Backend proof |
|---|---|---|
| 0:00–0:12 | Show the four cases and explain that the backend is isolated | Check the workflow start and finish times, model names and actor types |
| 0:12–1:00 | A, C016. Park maintenance near the north gate. The local routing score is 0.90. A seven-day SLA applies. Hybrid retrieval returns eligible history. The allowlisted tool records simulated resolution. The citizen disputes it | Find routine.simulated_resolution and the resolved → reopened transition. A dispute requires no intervening staff approval |
| 1:00–1:24 | D, C010. Exposed wire. Pause at triage. Human review is required and protected evidence is withheld | No automatic assignment or resolution action. The next step in the test explicitly approves as a reviewer. Only then does the snapshot show assignment_pending |
| 1:24–2:00 | B and C, C004. Two no-water reports under one test identity. Separate references survive confirmation of the relationship | Find C → B, related_incident, confirmed. A stale update returned 409. The same officer was assigned after approval. Dispatch on B generated a separate update for C |
| 2:00–2:12 | Show the trace export alongside the test file | Review actor, score where applicable, outcomes, source ranks and the decisions above |

## Reproduce on a fresh local database

Use Python 3.12, the repository's development and semantic requirements, PostgreSQL with pgvector and an offline copy of sentence-transformers/paraphrase-multilingual-mpnet-base-v2. Use a local database role permitted to initialize extensions. Run in an isolated shell without production secrets or a production environment file. The example assumes a configured local PostgreSQL user and standard port. The database name must be unused. Run from the repository root.

```bash
set -eu
export PGHOST=127.0.0.1 PGPORT=5432 PGDATABASE=jansahayak_judge_test
export ENVIRONMENT=testing DATABASE_SSL=disable JANSAHAYAK_TEST_DB_HOST=127.0.0.1
export ISOLATED_DEMO_MODE=true RUN_ISOLATED_ACCEPTANCE=1
export DEMO_SIGNING_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export HF_HUB_OFFLINE=1 LOCAL_EMBEDDING_MODEL_PATH=/absolute/path/to/local/mpnet
export DATABASE_URL="postgresql://${PGUSER:?set a local database user}@127.0.0.1:5432/$PGDATABASE"
createdb "$PGDATABASE"
alembic upgrade head
python verify_schema.py
pytest -q -s tests/test_m18_release.py
psql -XqAt -v ON_ERROR_STOP=1 -f audit/export.sql > /tmp/judge-run.json
python -m json.tool /tmp/judge-run.json
```

The fixture provisions temporary credentials and exercises role restrictions. Do not publish the temporary CSV. The additional deadline assertion adjusts one synthetic SLA after the demonstrated case sequence. This export is scoped to a four-case disposable database. Do not run it against other data. The optional external tracing environment requires a separate approved synthetic project and independent verification of public read access.
