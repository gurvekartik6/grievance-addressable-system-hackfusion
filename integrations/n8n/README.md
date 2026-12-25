# JanSahayak AI — n8n assignment event integration

The inactive export accepts assignment and reassignment by default. For an existing journal, apply [upgrade_m43.sql](upgrade_m43.sql) as the owner of the dedicated journal database, then import and activate the updated export with the existing credentials. Fresh installations use [setup.sql](setup.sql). Set N8N_LIFECYCLE_EVENTS=true on the API and worker only after the journal and workflow are ready.

The optional events cover officer acceptance, an unavailable assignment, SLA alerts, resolution proposals and verified resolutions. The workflow accepts only three dispatch metadata fields and a matching Idempotency-Key. Names, complaint text, locations, contact details and grievance IDs stay outside this workflow.

An actual assignment event is recorded once in a separate PostgreSQL journal.
Only after the database commits the record does the webhook return
`{"accepted":true,"dispatch_id":"..."}`. The workflow then sends a signed
completion callback to JanSahayak. Each callback has a two-minute lease, a fresh
timestamp and signature, bounded retries (eight attempts maximum), and a retry
trigger every five minutes. The immediate branch runs after acknowledgement;
the schedule is only recovery, so a normal callback is not delayed five minutes.
HTTP transport acknowledgement is tracked separately from grievance/work-order
completion. The backend can intentionally ignore unmatched callbacks while
returning received=true. Check the corresponding backend admin status as well.

This workflow is **not** an assignment engine, SLA escalation engine, or citizen
messaging workflow: authorization, actual officer allocation, escalation and email /
WhatsApp / SMS delivery remain in FastAPI. A protected case must never enter this
workflow. Do not add private case data or broaden the existing event allowlist.

## Files

- [JanSahayak_Assignment_Workflow.json](JanSahayak_Assignment_Workflow.json): n8n import.
- [setup.sql](setup.sql): schema, least-privilege login and callback functions.
- [test_isolated.sql](test_isolated.sql): transactional integration checks using synthetic metadata only.
- [test_workflow.py](test_workflow.py): offline export, input validation and transport checks.
- [generate_workflow.py](generate_workflow.py): reproducible workflow generation.

## 1. Create an isolated journal database

Use an independently owned PostgreSQL 16+ database, **not the application database**.
For Neon, use a new empty project/database or an expressly isolated instance;
never branch live citizen data for this purpose. Ensure the operator has rights to
create roles, schemas, and the pgcrypto extension. The database must be named
`jansahayak_n8n` and contain no existing integration schema/role/pgcrypto extension.
This explicit database-name guard supplements, not replaces, operator verification
of the host. Check resource/billing limits before provisioning.

Using an authorized administrative psql session connected to that dedicated DB,
run `setup.sql` once, with ON_ERROR_STOP enabled. Then use the psql command
(backslash included) to securely set a new password for the limited n8n role:

```text
\password jansahayak_n8n_runtime
```

The workflow login gets only CONNECT, schema USAGE and EXECUTE on three
SECURITY DEFINER functions. It has no direct table access, key access, or DDL
privileges. Do not grant it an administrative role, reuse production credentials,
or run the setup as a shared n8n credential.

In the same private owner session generate the callback key once:

```sql
INSERT INTO jansahayak_n8n.callback_key(secret)
VALUES (encode(jansahayak_n8n_crypto.gen_random_bytes(32),'hex'))
ON CONFLICT DO NOTHING
RETURNING secret;
```

Copy the returned value directly into Render's N8N_CALLBACK_SECRET. The key is
kept in the private database table, not embedded in the workflow. Never save a
screenshot or share the result. If the query returns no row, a key already exists;
retrieve or rotate it only in an authorized private administrative session, and
coordinate rotation with Render and in-flight callbacks.

## 2. Import into n8n

1. In n8n, create a workflow and select **Import from File** in the workflow menu.
   Upload `JanSahayak_Assignment_Workflow.json`.
2. On **Receive assignment event**, select/create a Header Auth credential:
   name `Authorization`, value `Bearer YOUR_GENERATED_TOKEN`. Generate the
   token independently with Python `secrets.token_hex(32)` and use that same
   token (without the Bearer prefix) in Render's N8N_WEBHOOK_TOKEN.
3. Create a Postgres credential for the isolated DB with host, database,
   runtime login `jansahayak_n8n_runtime`, password, port and SSL.
   Require TLS with certificate validation for the remote connection; never ignore SSL errors.
4. Attach that same credential to **Record event once**, **Claim and sign callback**,
   and **Settle current lease**. Do not select a credential for the webhook HTTP
   request; it is signed by the database instead.
5. Verify the HTTP callback URL in **Send signed completion**. The export
   targets the known Render backend; for isolated integration acceptance use a
   dedicated HTTPS test deployment and test key, never the production URL.
6. Keep execution-data saving disabled (including errors/manual runs); metadata
   and temporary signature values should not be retained in n8n execution history.
   Limit who can edit the workflow or use credentials.
7. Test against an isolated n8n instance/database/backend, then publish the
   configured production workflow. The Webhook node displays the production URL.

The export is intentionally inactive and contains no credentials. The SQL journal
provides real durable deduplication and retries even on n8n Cloud without exposing
environment variables to a Code node. Versions use built-in nodes, not community
packages; check node compatibility on your installed n8n version.

## 3. Render variables

In the backend service's Environment dashboard, add the exact values:

| Variable | Value |
| --- | --- |
| N8N_WEBHOOK_URL | Production HTTPS URL from the published Webhook node |
| N8N_WEBHOOK_TOKEN | Random token from the Header Auth credential (without Bearer) |
| N8N_CALLBACK_SECRET | Private callback key generated in the isolated journal DB |

Keep SIMULATED_CHANNELS=false, ISOLATED_DEMO_MODE=false and LIVE_CHANNELS=false
until authorized integration acceptance. LIVE_CHANNELS is a global switch, not
an n8n-only switch: enabling it also enables separately configured eligible
communication channels. Leave other providers unconfigured or their recipient
allowlist empty if not authorized; confirm consent, settings and privacy before
any live delivery. Save without deploying until ready, then deploy deliberately.

## 4. Validation

Offline checks (requires Python 3 and Node.js):

```sh
python integrations/n8n/test_workflow.py
```

For PostgreSQL SQL checks, connect to an empty, dedicated disposable database
named jansahayak_n8n, run setup.sql, then test_isolated.sql with psql
ON_ERROR_STOP. The tests refuse to run if a live key or journal entries exist;
the synthetic event/key and lease manipulations roll back. They check first
record, duplicate, conflict, rejection of an unsupported event, body/HMAC,
lease ownership, retry backoff and exhaustion. Do not run them on an operational
journal. The existing CI PostgreSQL job runs this in a separate local container
database with no deployment credentials.

Runtime acceptance (not established by the offline tests):
- Unauthenticated/invalid requests fail without recording a row.
- Only the two documented events are accepted; a duplicate cannot reset state,
  and a conflicting identifier returns 409.
- The response is the backend's exact JSON acknowledgement and is sent only after
  a committed insert.
- The raw HTTP request body is byte-for-byte the signed string.
- A matching claimed dispatch receives a valid signed completion callback;
  the admin view shows workflow_completed only for matching authorized metadata.
- A deliberate isolated callback outage retries after the lease/backoff, then
  stops at the cap. No further callback is sent after acknowledgement.
- Restart n8n with a pending callback and check recovery; do not trigger real
  grievance mutations, real contacts, or live messages for tests.

The Render webhook requires LIVE_CHANNELS=true and the matching secret. Use
an isolated HTTPS test backend configured by the operator for genuine end-to-end
testing. Never send synthetic callback identifiers to the production service.

## 5. Operational limitations

A successful callback reports completion of the journal task only. For delivery
issues, review the private journal as its owner:

```sql
SELECT callback_state, count(*) FROM jansahayak_n8n.dispatch_journal GROUP BY callback_state;
```

Exhausted callbacks require operator reconciliation before any manual replay.
There is no automatic deletion of audit metadata; define an approved retention
policy before deployment (deleting a journal row removes that dispatch's duplicate
protection). The recovery trigger is configurable: five-minute polling consumes
up to 288 executions/day even when empty. Increase interval according to n8n plan
limits and acceptable retry latency. The immediate webhook branch still runs
without waiting for the schedule. A new callback key or URL does not itself
establish provider connectivity.

No real external workflow, provider or production database has been activated by
adding this export. The remaining SLA escalation and provider messaging tasks
should continue to use the existing backend workers rather than inventing
unsupported n8n event types or duplicate messaging actions.


## Live communication delivery status monitor

See [README_DELIVERY_STATUS.md](README_DELIVERY_STATUS.md) and import [JanSahayak_Delivery_Status_Monitor.json](JanSahayak_Delivery_Status_Monitor.json) for the optional provider-confirmed Email / WhatsApp / SMS delivery monitor. It is an observability sink only and does not send messages or replace agents.
