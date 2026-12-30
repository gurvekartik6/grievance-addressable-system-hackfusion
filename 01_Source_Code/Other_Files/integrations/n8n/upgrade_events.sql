-- Existing isolated journal only. Retain credentials, grants, leases and history.
BEGIN;
DO $guard$
BEGIN
  IF current_database() <> 'jansahayak_n8n' OR to_regprocedure('jansahayak_n8n.record_event(uuid,uuid,text)') IS NULL THEN
    RAISE EXCEPTION 'Existing isolated journal required';
  END IF;
END
$guard$;
ALTER TABLE jansahayak_n8n.dispatch_journal DROP CONSTRAINT dispatch_journal_event_type_check,
 ADD CONSTRAINT dispatch_journal_event_type_check CHECK (event_type IN ('execution.officer_designated','execution.officer_reassigned','execution.assignment_acknowledged','execution.assignment_unavailable','execution.sla_alert','lifecycle.resolution_proposed','lifecycle.resolved','grievance.submitted','lifecycle.reopened','lifecycle.clarification_requested','lifecycle.closed'));
CREATE OR REPLACE FUNCTION jansahayak_n8n.record_event(p_dispatch uuid, p_event uuid, p_type text)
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

COMMIT;
