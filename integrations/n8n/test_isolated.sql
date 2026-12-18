-- Run only on a NEW empty integration test DB after setup.sql.
-- All fixtures are rolled back. No network requests are made.
BEGIN;
DO $test$
DECLARE
  d uuid := '10000000-0000-4000-8000-000000000001';
  e uuid := '20000000-0000-4000-8000-000000000001';
  c record;
  next_c record;
  r record;
  sample_key text := repeat('a',64);
  expected text;
BEGIN
  IF current_database() <> 'jansahayak_n8n' OR EXISTS (SELECT 1 FROM jansahayak_n8n.dispatch_journal)
    OR EXISTS (SELECT 1 FROM jansahayak_n8n.callback_key) THEN
    RAISE EXCEPTION 'Use an empty isolated test database with no live key or events';
  END IF;
  IF has_table_privilege('jansahayak_n8n_runtime','jansahayak_n8n.callback_key','SELECT') OR
     has_table_privilege('jansahayak_n8n_runtime','jansahayak_n8n.dispatch_journal','UPDATE') THEN
    RAISE EXCEPTION 'Excessive runtime privileges';
  END IF;
  INSERT INTO jansahayak_n8n.callback_key(secret) VALUES(sample_key);
  SELECT * INTO r FROM jansahayak_n8n.record_event(d,e,'execution.officer_designated');
  IF r.accepted IS NOT TRUE OR r.http_status <> 200 OR r.dispatch_id <> d THEN RAISE EXCEPTION 'Initial record'; END IF;
  SELECT * INTO r FROM jansahayak_n8n.record_event(d,e,'execution.officer_designated');
  IF r.accepted IS NOT TRUE OR (SELECT count(*) FROM jansahayak_n8n.dispatch_journal) <> 1 THEN
    RAISE EXCEPTION 'Duplicate dispatch';
  END IF;
  SELECT * INTO r FROM jansahayak_n8n.record_event(d,e,'execution.officer_reassigned');
  IF r.accepted IS NOT FALSE OR r.http_status <> 409 THEN RAISE EXCEPTION 'Conflicting dispatch'; END IF;
  SELECT * INTO r FROM jansahayak_n8n.record_event(d,e,'execution.sla_alert');
  IF r.http_status <> 400 THEN RAISE EXCEPTION 'Undocumented event'; END IF;
  SELECT * INTO c FROM jansahayak_n8n.claim_callback();
  IF c.dispatch_id IS DISTINCT FROM d OR c.lease_id IS NULL THEN RAISE EXCEPTION 'Claim not returned'; END IF;
  IF (c.body::jsonb) IS DISTINCT FROM jsonb_build_object('dispatch_id',d::text,'event_id',e::text,'status','completed') THEN
    RAISE EXCEPTION 'Incorrect callback payload';
  END IF;
  expected := 'sha256=' || encode(jansahayak_n8n_crypto.hmac(convert_to(c.stamp || '.' || c.body,'UTF8'),
    convert_to(sample_key,'UTF8'),'sha256'),'hex');
  IF c.signature IS DISTINCT FROM expected THEN RAISE EXCEPTION 'Incorrect signature'; END IF;
  IF EXISTS (SELECT 1 FROM jansahayak_n8n.claim_callback()) THEN RAISE EXCEPTION 'Duplicate in-flight lease'; END IF;
  IF jansahayak_n8n.finish_callback(d,gen_random_uuid(),true) THEN RAISE EXCEPTION 'Unowned lease accepted'; END IF;
  IF NOT jansahayak_n8n.finish_callback(d,c.lease_id,false) THEN RAISE EXCEPTION 'Callback failure not recorded'; END IF;
  IF EXISTS (SELECT 1 FROM jansahayak_n8n.claim_callback()) THEN RAISE EXCEPTION 'Retry backoff missed'; END IF;
  UPDATE jansahayak_n8n.dispatch_journal SET next_attempt_at=clock_timestamp()-interval '1 second' WHERE dispatch_id=d;
  SELECT * INTO next_c FROM jansahayak_n8n.claim_callback();
  IF next_c.lease_id IS NULL OR next_c.lease_id=c.lease_id THEN RAISE EXCEPTION 'Retry lease not rotated'; END IF;
  IF jansahayak_n8n.finish_callback(d,c.lease_id,true) THEN RAISE EXCEPTION 'Stale lease accepted'; END IF;
  IF NOT jansahayak_n8n.finish_callback(d,next_c.lease_id,true) THEN RAISE EXCEPTION 'HTTP acknowledgement'; END IF;
  IF EXISTS (SELECT 1 FROM jansahayak_n8n.claim_callback()) THEN RAISE EXCEPTION 'Acknowledged message retried'; END IF;

  -- Exercise the terminal retry cap without waiting for the wall clock.
  UPDATE jansahayak_n8n.dispatch_journal SET callback_state='pending', attempts=7,
    next_attempt_at=clock_timestamp()-interval '1 second', acknowledged_at=NULL WHERE dispatch_id=d;
  SELECT * INTO next_c FROM jansahayak_n8n.claim_callback();
  IF NOT jansahayak_n8n.finish_callback(d,next_c.lease_id,false) THEN RAISE EXCEPTION 'Last failure'; END IF;
  IF (SELECT callback_state FROM jansahayak_n8n.dispatch_journal WHERE dispatch_id=d) <> 'exhausted' THEN
    RAISE EXCEPTION 'Retry limit not applied';
  END IF;
END
$test$;
ROLLBACK;
