-- Run with psql -XAt on the disposable, four-case acceptance database only.
BEGIN READ ONLY;
WITH cases AS (
SELECT g.id, w.id AS execution, chr(64+(row_number() over(order by g.submitted_at))::int) AS alias,
c.code, c.sla_days, g.status, w.checkpoint AS cp, w.status AS workflow,
w.started_at, w.completed_at
FROM grievances g JOIN workflow_executions w ON w.subject_id=g.id
JOIN grievance_categories c ON c.id=g.category_id WHERE w.workflow_type='intake_advisory'
)
SELECT jsonb_pretty(jsonb_agg(jsonb_build_object(
'case',alias,'category',code,'slaDays',sla_days,'snapshot',status,'workflow',workflow,
'decision',cp->>'outcome','mode',cp->>'retrieval_mode','started',started_at,'finished',completed_at,
'history',(select jsonb_agg(jsonb_build_object('from',previous_status,'to',new_status,'time',created_at) order by created_at) from grievance_status_history h where h.grievance_id=c.id),
'evidence',(select jsonb_agg(jsonb_build_object('source',x->>'source_reference','lexicalRank',x->'lexical_rank','semanticRank',x->'semantic_rank')) from jsonb_array_elements(cp->'hybrid_evidence') x),
'actions',(select jsonb_agg(jsonb_build_object('actor',a.actor_type,'action',a.action_name,'model',r.model_name,'confidence',a.confidence,'outcome',a.outcome,'time',a.created_at) order by a.created_at, a.action_name) from ai_action_logs a join agent_runs r on r.id=a.agent_run_id where a.subject_id=c.id),
'links',(select jsonb_agg(jsonb_build_object('other',d.alias,'type',l.relation_type,'status',l.confirmation_status)) from grievance_relations l join cases d on d.id=l.target_grievance_id where l.source_grievance_id=c.id)
) order by alias)) FROM cases c HAVING count(*)=4;
ROLLBACK;
