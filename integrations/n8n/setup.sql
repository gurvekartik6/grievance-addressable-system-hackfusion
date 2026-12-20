-- Run ONCE as the owner of a NEW isolated database named jansahayak_n8n.
-- Never execute against the application's grievance database.
BEGIN;
DO $guard$
BEGIN
  IF current_database() <> 'jansahayak_n8n' THEN
    RAISE EXCEPTION 'Use a new dedicated database named jansahayak_n8n';
  END IF;
END
$guard$;

CREATE SCHEMA jansahayak_n8n;
CREATE SCHEMA jansahayak_n8n_crypto;
CREATE EXTENSION pgcrypto WITH SCHEMA jansahayak_n8n_crypto;

-- Non-owner credential for n8n. Set its password separately with psql \password.
CREATE ROLE jansahayak_n8n_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
REVOKE CONNECT ON DATABASE jansahayak_n8n FROM PUBLIC;
GRANT CONNECT ON DATABASE jansahayak_n8n TO jansahayak_n8n_runtime;
REVOKE ALL ON SCHEMA jansahayak_n8n, jansahayak_n8n_crypto FROM PUBLIC;

CREATE TABLE jansahayak_n8n.callback_key (
  singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
  secret text NOT NULL CHECK (length(secret) >= 32)
);
-- No default or public secret. Generate it privately after setup.
CREATE TABLE jansahayak_n8n.dispatch_journal (
  dispatch_id uuid PRIMARY KEY,
  event_id uuid NOT NULL,
  event_type text NOT NULL CHECK (event_type IN ('execution.officer_designated','execution.officer_reassigned','execution.assignment_acknowledged','execution.assignment_unavailable','execution.sla_alert','lifecycle.resolution_proposed','lifecycle.resolved','grievance.submitted','lifecycle.reopened','lifecycle.clarification_requested','lifecycle.closed')),
  recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  callback_state text NOT NULL DEFAULT 'pending' CHECK (callback_state IN ('pending','leased','acknowledged','exhausted')),
  attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 8),
  next_attempt_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  lease_id uuid,
  lease_until timestamptz,
  acknowledged_at timestamptz,
  last_outcome text CHECK (last_outcome IN ('not_acknowledged','lease_expired','http_acknowledged')),
  CHECK ((callback_state = 'leased') = (lease_id IS NOT NULL AND lease_until IS NOT NULL))
);
CREATE INDEX due_callbacks ON jansahayak_n8n.dispatch_journal (next_attempt_at, recorded_at)
  WHERE callback_state IN ('pending','leased');

-- This is the real workflow task: record an already-authorized assignment event.
-- A duplicate never resets its immutable event or callback state.
CREATE FUNCTION jansahayak_n8n.record_event(p_dispatch uuid, p_event uuid, p_type text)
RETURNS TABLE(accepted boolean, dispatch_id uuid, http_status integer)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $func$
DECLARE stored_id uuid;
BEGIN
  IF p_dispatch IS NULL OR p_event IS NULL OR p_type IS NULL OR
     p_type NOT IN ('execution.officer_designated','execution.officer_reassigned','execution.assignment_acknowledged','execution.assignment_unavailable','execution.sla_alert','lifecycle.resolution_proposed','lifecycle.resolved','grievance.submitted','lifecycle.reopened','lifecycle.clarification_requested','lifecycle.closed') THEN
    RETURN QUERY SELECT false, NULL::uuid, 400;
    RETURN;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM jansahayak_n8n.callback_key) THEN
    RAISE EXCEPTION 'Callback key not configured';
  END IF;
  INSERT INTO jansahayak_n8n.dispatch_journal AS j (dispatch_id,event_id,event_type)
    VALUES (p_dispatch,p_event,p_type)
    ON CONFLICT ON CONSTRAINT dispatch_journal_pkey DO UPDATE SET dispatch_id = EXCLUDED.dispatch_id
    WHERE j.event_id = EXCLUDED.event_id AND j.event_type = EXCLUDED.event_type
    RETURNING j.dispatch_id INTO stored_id;
  RETURN QUERY SELECT stored_id IS NOT NULL, stored_id,
    CASE WHEN stored_id IS NOT NULL THEN 200 ELSE 409 END;
END
$func$;

-- Lease one due callback; an expired lease is safe to retry because backend callbacks
-- are idempotent. Generate a fresh timestamp/signature on EVERY attempt.
CREATE FUNCTION jansahayak_n8n.claim_callback()
RETURNS TABLE(dispatch_id uuid, lease_id uuid, stamp text, body text, signature text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $func$
DECLARE claimed jansahayak_n8n.dispatch_journal%ROWTYPE;
  key_text text;
  exact_body text;
  stamp_text text;
BEGIN
  SELECT k.secret INTO STRICT key_text FROM jansahayak_n8n.callback_key AS k WHERE k.singleton;
  UPDATE jansahayak_n8n.dispatch_journal AS j
     SET callback_state='exhausted',lease_id=NULL,lease_until=NULL,last_outcome='lease_expired'
   WHERE j.callback_state='leased' AND j.lease_until <= clock_timestamp() AND j.attempts >= 8;
  SELECT j.* INTO claimed FROM jansahayak_n8n.dispatch_journal AS j
    WHERE j.attempts < 8 AND
      ((j.callback_state='pending' AND j.next_attempt_at <= clock_timestamp())
       OR (j.callback_state='leased' AND j.lease_until <= clock_timestamp()))
    ORDER BY j.next_attempt_at,j.recorded_at,j.dispatch_id LIMIT 1 FOR UPDATE SKIP LOCKED;
  IF NOT FOUND THEN RETURN; END IF;
  UPDATE jansahayak_n8n.dispatch_journal AS j
    SET callback_state='leased', lease_id=gen_random_uuid(),
        lease_until=clock_timestamp()+interval '2 minutes', attempts=j.attempts+1
    WHERE j.dispatch_id=claimed.dispatch_id RETURNING j.* INTO claimed;
  stamp_text := floor(extract(epoch FROM clock_timestamp()))::bigint::text;
  exact_body := json_build_object(
    'dispatch_id',claimed.dispatch_id::text,
    'event_id',claimed.event_id::text,
    'status','completed'
  )::text;
  RETURN QUERY SELECT claimed.dispatch_id, claimed.lease_id, stamp_text, exact_body,
    'sha256=' || encode(jansahayak_n8n_crypto.hmac(
      convert_to(stamp_text || '.' || exact_body,'UTF8'),convert_to(key_text,'UTF8'),'sha256'),'hex');
END
$func$;

-- Only the current lease may settle an attempt. HTTP acknowledgement is transport
-- evidence, not proof the backend found a matching dispatch or closed a grievance.
CREATE FUNCTION jansahayak_n8n.finish_callback(p_dispatch uuid, p_lease uuid, p_ack boolean)
RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $func$
BEGIN
  IF p_ack IS NULL THEN RETURN false; END IF;
  UPDATE jansahayak_n8n.dispatch_journal AS j
    SET callback_state = CASE WHEN p_ack THEN 'acknowledged' WHEN j.attempts >= 8 THEN 'exhausted' ELSE 'pending' END,
        acknowledged_at = CASE WHEN p_ack THEN clock_timestamp() ELSE NULL END,
        next_attempt_at = CASE WHEN p_ack THEN j.next_attempt_at ELSE clock_timestamp() +
          make_interval(secs => least(600,30 * (1 << (j.attempts - 1)))) END,
        last_outcome = CASE WHEN p_ack THEN 'http_acknowledged' ELSE 'not_acknowledged' END,
        lease_id=NULL,lease_until=NULL
    WHERE j.dispatch_id=p_dispatch AND j.callback_state='leased' AND j.lease_id=p_lease;
  RETURN FOUND;
END
$func$;

REVOKE ALL ON ALL TABLES IN SCHEMA jansahayak_n8n FROM PUBLIC, jansahayak_n8n_runtime;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA jansahayak_n8n FROM PUBLIC;
GRANT USAGE ON SCHEMA jansahayak_n8n TO jansahayak_n8n_runtime;
GRANT EXECUTE ON FUNCTION jansahayak_n8n.record_event(uuid,uuid,text),
  jansahayak_n8n.claim_callback(),jansahayak_n8n.finish_callback(uuid,uuid,boolean)
  TO jansahayak_n8n_runtime;
COMMIT;
