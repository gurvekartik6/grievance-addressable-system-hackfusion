"""Complete JanSahayak domain model registry.

All tables are declared here so Alembic can discover the complete metadata.
Business state transitions and authorization remain service-layer responsibilities.
"""
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from sqlalchemy.orm import relationship

from backend.app.models.base import CommonModel


def _model(name, table, columns, constraints=()):
    attrs = {"__tablename__": table}
    if constraints:
        attrs["__table_args__"] = tuple(constraints)
    for col_name, col_type, options in columns:
        options = dict(options)
        foreign_key = options.pop("foreign_key", None)
        if foreign_key:
            attrs[col_name] = Column(col_type, ForeignKey(foreign_key, **{
                k: options.pop(k) for k in list(options) if k == "ondelete"
            }), **options)
        else:
            attrs[col_name] = Column(col_type, **options)
    return type(name, (CommonModel,), attrs)


def S(name, length=160, **kw): return (name, String(length), kw)
def T(name, **kw): return (name, Text(), kw)
def B(name, **kw): return (name, Boolean(), kw)
def I(name, **kw): return (name, Integer(), kw)
def N(name, precision=12, scale=4, **kw): return (name, Numeric(precision, scale), kw)
def J(name, **kw): return (name, JSONB(), {"default": dict, **kw})
def D(name, **kw): return (name, DateTime(timezone=True), kw)
def FK(name, target, **kw): return (name, UUID(as_uuid=True), {"ForeignKey": target, **kw})


def _fk(name, target, **kw):
    return (name, UUID(as_uuid=True), {"foreign_key": target, **kw})


# Identity and access control (6)
User = _model("User", "users", [
    S("email", 320, unique=True), S("phone_number", 32, unique=True),
    S("display_name", 160, nullable=False), S("preferred_language", 12, nullable=False, default="mr"),
    B("is_active", nullable=False, default=True), B("is_service_account", nullable=False, default=False),
])
ExternalIdentity = _model("ExternalIdentity", "external_identities", [
    _fk("user_id", "users.id", nullable=False, ondelete="CASCADE"),
    S("provider", 40, nullable=False), S("subject", 255, nullable=False),
], [UniqueConstraint("provider", "subject", name="uq_external_identity_provider_subject")])
Role = _model("Role", "roles", [
    S("code", 60, nullable=False, unique=True), S("name", 120, nullable=False),
    T("description"), B("is_system_role", nullable=False, default=False),
])
Permission = _model("Permission", "permissions", [
    S("code", 100, nullable=False, unique=True), T("description"),
])
UserRole = _model("UserRole", "user_roles", [
    _fk("user_id", "users.id", nullable=False, ondelete="CASCADE"),
    _fk("role_id", "roles.id", nullable=False, ondelete="CASCADE"),
    _fk("scope_department_id", "departments.id", ondelete="CASCADE"),
], [
    Index(
        "uq_user_role_global",
        "user_id",
        "role_id",
        unique=True,
        postgresql_where=text("scope_department_id IS NULL"),
    ),
    Index(
        "uq_user_role_department",
        "user_id",
        "role_id",
        "scope_department_id",
        unique=True,
        postgresql_where=text("scope_department_id IS NOT NULL"),
    ),
])
RolePermission = _model("RolePermission", "role_permissions", [
    _fk("role_id", "roles.id", nullable=False, ondelete="CASCADE"),
    _fk("permission_id", "permissions.id", nullable=False, ondelete="CASCADE"),
], [UniqueConstraint("role_id", "permission_id", name="uq_role_permission")])


# Department management (3)
Department = _model("Department", "departments", [
    S("source_department_id", 80, unique=True), S("code", 80, nullable=False, unique=True),
    S("name", 180, nullable=False), T("description"), S("jurisdiction_code", 100, index=True),
    B("is_active", nullable=False, default=True), B("is_real_contact", nullable=False, default=False),
], [Index("uq_department_active_normalized_name",
    text("lower(btrim(regexp_replace(name, '[[:space:]]+', ' ', 'g')))"),
    unique=True, postgresql_where=text("is_active IS TRUE"))])
OfficerProfile = _model("OfficerProfile", "officer_profiles", [
    _fk("user_id", "users.id", nullable=False, unique=True, ondelete="CASCADE"),
    S("employee_code", 80, unique=True), S("designation", 160),
    J("skills"), I("max_active_workload", nullable=False, default=20),
    B("is_available", nullable=False, default=True),
], [
    CheckConstraint(
        "max_active_workload >= 0",
        name="ck_officer_max_active_workload_nonnegative",
    ),
])
DepartmentMembership = _model("DepartmentMembership", "department_memberships", [
    _fk("department_id", "departments.id", nullable=False, ondelete="CASCADE"),
    _fk("user_id", "users.id", nullable=False, ondelete="CASCADE"),
    S("membership_role", 60, nullable=False, default="officer"),
    B("is_primary", nullable=False, default=False),
], [UniqueConstraint("department_id", "user_id", name="uq_department_membership")])


# Grievance management (8)
Citizen = _model("Citizen", "citizens", [
    _fk("user_id", "users.id", unique=True, ondelete="SET NULL"),
    S("citizen_reference", 100, unique=True), S("full_name", 180),
    S("preferred_language", 12, nullable=False, default="mr"),
    T("contact_phone_encrypted"), T("contact_email_encrypted"),
    B("identity_verified", nullable=False, default=False), J("privacy_preferences"),
])
GrievanceCategory = _model("GrievanceCategory", "grievance_categories", [
    S("source_category_id", 80, unique=True), S("code", 80, nullable=False, unique=True),
    S("name", 180, nullable=False), T("description"),
    _fk("parent_id", "grievance_categories.id", ondelete="RESTRICT"),
    _fk("responsible_department_id", "departments.id", ondelete="RESTRICT"),
    I("sla_days"), B("sensitive", nullable=False, default=False),
    B("identity_hiding", nullable=False, default=False),
    B("auto_resolution_allowed", nullable=False, default=False), J("policy_metadata"),
], [
    CheckConstraint(
        "sla_days IS NULL OR sla_days >= 0",
        name="ck_grievance_category_sla_days_nonnegative",
    ),
])
Grievance = _model("Grievance", "grievances", [
    S("public_reference", 40, nullable=False, unique=True),
    S("source_grievance_id", 80, unique=True),
    _fk("citizen_id", "citizens.id", ondelete="SET NULL"),
    _fk("category_id", "grievance_categories.id", nullable=False, ondelete="RESTRICT"),
    S("title", 240, nullable=False), T("description", nullable=False),
    S("language", 12, nullable=False, default="mr"), S("status", 40, nullable=False, default="submitted"),
    S("priority", 30, nullable=False, default="normal"), N("severity_score", 5, 2),
    S("sentiment_label", 40), S("locality_code", 100, index=True),
    S("location_precision", 30), J("location_data"),
    D("submitted_at", nullable=False, server_default=text("now()")), D("due_at"),
    B("is_sensitive", nullable=False, default=False), B("identity_hidden", nullable=False, default=False),
    I("version", nullable=False, default=1), J("extra_data"),
], [
    Index("ix_grievance_status_created", "status", "created_at"),
    Index("ix_grievance_category_created", "category_id", "created_at"),
    Index("ix_grievance_locality_submitted", "locality_code", "submitted_at"),
])
GrievanceStatusHistory = _model("GrievanceStatusHistory", "grievance_status_history", [
    _fk("grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    S("previous_status", 40), S("new_status", 40, nullable=False),
    _fk("changed_by_user_id", "users.id", ondelete="SET NULL"), T("reason"), J("transition_metadata"),
], [Index("ix_grievance_status_history_grievance", "grievance_id", "created_at")])
GrievanceAttachment = _model("GrievanceAttachment", "grievance_attachments", [
    _fk("grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    _fk("uploaded_by_user_id", "users.id", ondelete="SET NULL"),
    S("object_key", 500, nullable=False, unique=True), S("original_filename", 255, nullable=False),
    S("content_type", 120, nullable=False), I("size_bytes", nullable=False),
    S("sha256_hash", 64), S("processing_status", 40, nullable=False, default="pending"),
    J("extracted_metadata"),
], [
    CheckConstraint(
        "size_bytes >= 0",
        name="ck_grievance_attachment_size_nonnegative",
    ),
])
GrievanceRelation = _model("GrievanceRelation", "grievance_relations", [
    _fk("source_grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    _fk("target_grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    S("relation_type", 50, nullable=False), N("confidence", 5, 4),
    S("confirmation_status", 30, nullable=False, default="suggested"), J("evidence"),
], [
    UniqueConstraint(
        "source_grievance_id",
        "target_grievance_id",
        "relation_type",
        name="uq_grievance_relation",
    ),
    CheckConstraint(
        "source_grievance_id <> target_grievance_id",
        name="ck_grievance_relation_no_self_reference",
    ),
    CheckConstraint(
        "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
        name="ck_grievance_relation_confidence",
    ),
])
DuplicateCandidate = _model("DuplicateCandidate", "duplicate_candidates", [
    _fk("grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    _fk("candidate_grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    N("semantic_score", 6, 5), N("location_score", 6, 5), N("temporal_score", 6, 5),
    S("review_status", 30, nullable=False, default="pending"),
    _fk("reviewed_by_user_id", "users.id", ondelete="SET NULL"),
], [
    UniqueConstraint(
        "grievance_id",
        "candidate_grievance_id",
        name="uq_duplicate_candidate_pair",
    ),
    CheckConstraint(
        "grievance_id < candidate_grievance_id",
        name="ck_duplicate_candidate_canonical_pair",
    ),
    CheckConstraint(
        "semantic_score IS NULL OR (semantic_score >= 0 AND semantic_score <= 1)",
        name="ck_duplicate_semantic_score",
    ),
    CheckConstraint(
        "location_score IS NULL OR (location_score >= 0 AND location_score <= 1)",
        name="ck_duplicate_location_score",
    ),
    CheckConstraint(
        "temporal_score IS NULL OR (temporal_score >= 0 AND temporal_score <= 1)",
        name="ck_duplicate_temporal_score",
    ),
])
GrievanceDepartment = _model("GrievanceDepartment", "grievance_departments", [
    _fk("grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    _fk("department_id", "departments.id", nullable=False, ondelete="RESTRICT"),
    S("involvement_type", 30, nullable=False, default="supporting"),
    S("confirmation_status", 30, nullable=False, default="suggested"),
], [UniqueConstraint("grievance_id", "department_id", name="uq_grievance_department")])


# Assignment and operations (5)
Assignment = _model("Assignment", "assignments", [
    _fk("grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    _fk("department_id", "departments.id", nullable=False, ondelete="RESTRICT"),
    _fk("assignee_user_id", "users.id", ondelete="SET NULL"),
    _fk("assigned_by_user_id", "users.id", ondelete="SET NULL"),
    S("status", 30, nullable=False, default="assigned"), T("assignment_reason"),
    D("assigned_at", nullable=False, server_default=text("now()")), D("accepted_at"), D("completed_at"),
    I("version", nullable=False, default=1),
], [Index("ix_assignment_assignee_status", "assignee_user_id", "status")])
SLARecord = _model("SLARecord", "sla_records", [
    _fk("grievance_id", "grievances.id", nullable=False, unique=True, ondelete="CASCADE"),
    D("target_at", nullable=False), D("warning_at"), D("breached_at"),
    S("status", 30, nullable=False, default="on_track"),
    _fk("policy_version_id", "policy_versions.id", ondelete="SET NULL"),
    J("calculation_snapshot"),
])
WorkOrder = _model("WorkOrder", "work_orders", [
    _fk("grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    _fk("department_id", "departments.id", nullable=False, ondelete="RESTRICT"),
    _fk("assignment_id", "assignments.id", ondelete="SET NULL"),
    S("work_order_number", 60, nullable=False, unique=True), S("title", 240, nullable=False),
    T("instructions", nullable=False), S("status", 30, nullable=False, default="created"),
    D("due_at"), D("completed_at"), S("external_reference", 160), I("version", nullable=False, default=1),
], [Index("ix_work_order_status_due", "status", "due_at")])
WorkOrderDependency = _model("WorkOrderDependency", "work_order_dependencies", [
    _fk("work_order_id", "work_orders.id", nullable=False, ondelete="CASCADE"),
    _fk("depends_on_work_order_id", "work_orders.id", nullable=False, ondelete="RESTRICT"),
    S("dependency_type", 40, nullable=False, default="must_complete_first"),
], [
    UniqueConstraint(
        "work_order_id",
        "depends_on_work_order_id",
        name="uq_work_order_dependency",
    ),
    CheckConstraint(
        "work_order_id <> depends_on_work_order_id",
        name="ck_work_order_no_self_dependency",
    ),
])
ResolutionRecord = _model("ResolutionRecord", "resolution_records", [
    _fk("grievance_id", "grievances.id", nullable=False, unique=True, ondelete="CASCADE"),
    _fk("resolved_by_user_id", "users.id", ondelete="SET NULL"),
    T("resolution_summary", nullable=False), S("resolution_code", 80),
    J("evidence"), D("resolved_at", nullable=False), B("citizen_confirmed"),
])


# Durable workflow execution (4)
WorkflowExecution = _model("WorkflowExecution", "workflow_executions", [
    S("workflow_type", 100, nullable=False), S("subject_type", 80, nullable=False),
    ("subject_id", UUID(as_uuid=True), {"nullable": False, "index": True}),
    S("status", 30, nullable=False, default="pending"),
    S("correlation_id", 100, nullable=False, index=True), S("trace_id", 100, index=True),
    _fk("initiated_by_user_id", "users.id", ondelete="SET NULL"),
    J("checkpoint"), D("started_at"), D("completed_at"), S("last_error_code", 100),
], [Index("ix_workflow_status_updated", "status", "updated_at")])
WorkflowStep = _model("WorkflowStep", "workflow_steps", [
    _fk("workflow_execution_id", "workflow_executions.id", nullable=False, ondelete="CASCADE"),
    S("step_key", 120, nullable=False), S("step_type", 80, nullable=False),
    S("status", 30, nullable=False, default="pending"), I("attempt_count", nullable=False, default=0),
    J("input_summary"), J("output_summary"), T("error_summary"), D("started_at"), D("completed_at"),
], [
    UniqueConstraint("workflow_execution_id", "step_key", name="uq_workflow_step_key"),
    CheckConstraint(
        "attempt_count >= 0",
        name="ck_workflow_step_attempt_count_nonnegative",
    ),
])
IdempotencyRecord = _model("IdempotencyRecord", "idempotency_records", [
    S("scope", 120, nullable=False), S("idempotency_key", 200, nullable=False),
    S("request_hash", 64, nullable=False), S("status", 30, nullable=False, default="in_progress"),
    J("response_snapshot"), S("resource_type", 80),
    ("resource_id", UUID(as_uuid=True), {"nullable": True}), D("expires_at"),
], [UniqueConstraint("scope", "idempotency_key", name="uq_idempotency_scope_key")])
OutboxEvent = _model("OutboxEvent", "outbox_events", [
    S("aggregate_type", 80, nullable=False), ("aggregate_id", UUID(as_uuid=True), {"nullable": False}),
    S("event_type", 120, nullable=False), ("payload", JSONB(), {"nullable": False}),
    S("status", 30, nullable=False, default="pending"), I("attempt_count", nullable=False, default=0),
    D("available_at", nullable=False, server_default=text("now()")), D("published_at"), T("last_error"),
], [
    Index("ix_outbox_status_created", "status", "created_at"),
    CheckConstraint(
        "attempt_count >= 0",
        name="ck_outbox_attempt_count_nonnegative",
    ),
])


# Policy, review, evidence and accountability (5)
PolicyVersion = _model("PolicyVersion", "policy_versions", [
    S("policy_key", 120, nullable=False, index=True), I("version", nullable=False),
    S("status", 30, nullable=False, default="draft"), ("rules", JSONB(), {"nullable": False}),
    D("effective_from"), D("effective_until"),
    _fk("created_by_user_id", "users.id", ondelete="SET NULL"),
], [
    UniqueConstraint("policy_key", "version", name="uq_policy_key_version"),
    CheckConstraint(
        "effective_until IS NULL OR effective_from IS NULL OR effective_until >= effective_from",
        name="ck_policy_effective_date_order",
    ),
])
HumanReview = _model("HumanReview", "human_reviews", [
    S("subject_type", 80, nullable=False), ("subject_id", UUID(as_uuid=True), {"nullable": False, "index": True}),
    S("review_type", 80, nullable=False), S("status", 30, nullable=False, default="pending"),
    _fk("assigned_reviewer_id", "users.id", ondelete="SET NULL"),
    S("decision", 80), T("decision_reason"), J("evidence_snapshot"), D("reviewed_at"),
], [Index("ix_human_review_status_created", "status", "created_at")])
AuditLog = _model("AuditLog", "audit_logs", [
    _fk("actor_user_id", "users.id", ondelete="SET NULL"), S("actor_type", 40, nullable=False),
    S("action", 120, nullable=False), S("subject_type", 80, nullable=False),
    ("subject_id", UUID(as_uuid=True), {"nullable": True, "index": True}),
    S("request_id", 100, index=True), S("correlation_id", 100, index=True),
    J("before_snapshot"), J("after_snapshot"), S("policy_reference", 160), S("source_ip_hash", 128),
], [Index("ix_audit_subject_created", "subject_type", "subject_id", "created_at")])
AIActionLog = _model("AIActionLog", "ai_action_logs", [
    _fk("workflow_execution_id", "workflow_executions.id", ondelete="SET NULL"),
    _fk("agent_run_id", "agent_runs.id", ondelete="SET NULL"),
    S("actor_type", 40, nullable=False, default="agent"), S("action_name", 120, nullable=False),
    S("subject_type", 80), ("subject_id", UUID(as_uuid=True), {"nullable": True}),
    N("confidence", 6, 5), S("policy_outcome", 40),
    _fk("policy_version_id", "policy_versions.id", ondelete="SET NULL"),
    T("sanitized_summary", nullable=False), S("outcome", 40, nullable=False),
], [
    CheckConstraint(
        "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
        name="ck_ai_action_log_confidence",
    ),
])
EvidenceRecord = _model("EvidenceRecord", "evidence_records", [
    S("subject_type", 80, nullable=False), ("subject_id", UUID(as_uuid=True), {"nullable": False, "index": True}),
    S("evidence_type", 80, nullable=False), S("source_type", 80, nullable=False),
    S("source_reference", 500), S("content_hash", 64), T("summary", nullable=False),
    J("provenance"), S("verification_status", 30, nullable=False, default="unverified"),
    _fk("verified_by_user_id", "users.id", ondelete="SET NULL"), D("verified_at"),
])


# Agent execution and intelligence (8)
AgentRun = _model("AgentRun", "agent_runs", [
    _fk("workflow_execution_id", "workflow_executions.id", ondelete="SET NULL"),
    S("agent_name", 120, nullable=False), S("agent_version", 80),
    S("model_provider", 80), S("model_name", 120), S("status", 30, nullable=False, default="running"),
    J("input_summary"), J("output_summary"), N("confidence", 6, 5),
    S("trace_id", 120, index=True), D("started_at"), D("completed_at"), S("error_code", 100),
], [
    Index("ix_agent_run_workflow_created", "workflow_execution_id", "created_at"),
    CheckConstraint(
        "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
        name="ck_agent_run_confidence",
    ),
])
# The existing foreign key orders inserts for linked adapter events.
AIActionLog.run = relationship(AgentRun)

AgentToolCall = _model("AgentToolCall", "agent_tool_calls", [
    _fk("agent_run_id", "agent_runs.id", nullable=False, ondelete="CASCADE"),
    S("tool_name", 120, nullable=False), S("tool_version", 80),
    S("status", 30, nullable=False), J("input_summary"), J("output_summary"),
    I("duration_ms"), S("error_code", 100),
], [
    CheckConstraint(
        "duration_ms IS NULL OR duration_ms >= 0",
        name="ck_agent_tool_duration_nonnegative",
    ),
])
RetrievalEvidence = _model("RetrievalEvidence", "retrieval_evidence", [
    _fk("agent_run_id", "agent_runs.id", ondelete="SET NULL"),
    _fk("grievance_id", "grievances.id", ondelete="SET NULL"),
    _fk("retrieved_grievance_id", "grievances.id", ondelete="SET NULL"),
    S("source_reference", 500), I("rank", nullable=False), N("similarity_score", 7, 6),
    S("excerpt_hash", 64), J("retrieval_metadata"),
], [
    CheckConstraint("rank >= 1", name="ck_retrieval_evidence_rank_positive"),
    CheckConstraint(
        "similarity_score IS NULL OR (similarity_score >= 0 AND similarity_score <= 1)",
        name="ck_retrieval_similarity_score",
    ),
])
IntelligenceFinding = _model("IntelligenceFinding", "intelligence_findings", [
    S("finding_type", 100, nullable=False), S("subject_type", 80, nullable=False),
    ("subject_id", UUID(as_uuid=True), {"nullable": False, "index": True}),
    S("title", 240, nullable=False), T("summary", nullable=False), N("confidence", 6, 5),
    S("status", 30, nullable=False, default="suggested"),
    J("supporting_evidence"), J("contradicting_evidence"),
    _fk("reviewed_by_user_id", "users.id", ondelete="SET NULL"),
], [
    Index("ix_finding_type_created", "finding_type", "created_at"),
    CheckConstraint(
        "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
        name="ck_intelligence_finding_confidence",
    ),
])
GraphNode = _model("GraphNode", "graph_nodes", [
    S("entity_type", 80, nullable=False), S("entity_key", 180, nullable=False),
    S("display_label", 240, nullable=False), S("source_subject_type", 80),
    ("source_subject_id", UUID(as_uuid=True), {"nullable": True}),
    J("attributes"), J("provenance"),
], [UniqueConstraint("entity_type", "entity_key", name="uq_graph_entity_key")])
GraphEdge = _model("GraphEdge", "graph_edges", [
    _fk("source_node_id", "graph_nodes.id", nullable=False, ondelete="CASCADE"),
    _fk("target_node_id", "graph_nodes.id", nullable=False, ondelete="CASCADE"),
    S("relation_type", 80, nullable=False), N("confidence", 6, 5),
    S("confirmation_status", 30, nullable=False, default="suggested"), J("evidence"),
], [
    UniqueConstraint(
        "source_node_id",
        "target_node_id",
        "relation_type",
        name="uq_graph_edge",
    ),
    CheckConstraint(
        "source_node_id <> target_node_id",
        name="ck_graph_edge_no_self_loop",
    ),
    CheckConstraint(
        "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
        name="ck_graph_edge_confidence",
    ),
])
SimulationRun = _model("SimulationRun", "simulation_runs", [
    S("simulation_type", 100, nullable=False),
    _fk("initiated_by_user_id", "users.id", ondelete="SET NULL"),
    S("status", 30, nullable=False, default="completed"),
    ("assumptions", JSONB(), {"nullable": False}), ("input_snapshot", JSONB(), {"nullable": False}),
    J("result_summary"), S("methodology_version", 80),
])
SimulationResult = _model("SimulationResult", "simulation_results", [
    _fk("simulation_run_id", "simulation_runs.id", nullable=False, ondelete="CASCADE"),
    S("metric_key", 120, nullable=False), S("scenario_key", 120, nullable=False),
    N("metric_value", 18, 6), S("unit", 40), J("details"),
])


# Citizen engagement (2)
Notification = _model("Notification", "notifications", [
    _fk("recipient_user_id", "users.id", ondelete="SET NULL"),
    _fk("citizen_id", "citizens.id", ondelete="SET NULL"),
    S("channel", 30, nullable=False), S("template_key", 120, nullable=False),
    S("status", 30, nullable=False, default="pending"), S("destination_reference", 255),
    J("payload"), I("attempt_count", nullable=False, default=0),
    D("scheduled_at", nullable=False, server_default=text("now()")), D("sent_at"), S("provider_reference", 180), T("last_error"),
], [
    Index("ix_notifications_recipient_user_id_recent", "recipient_user_id", text("created_at DESC"), "id"),
    Index("ix_notifications_citizen_id_recent", "citizen_id", text("created_at DESC"), "id"),
    CheckConstraint(
        "attempt_count >= 0",
        name="ck_notification_attempt_count_nonnegative",
    ),
])
CitizenDispute = _model("CitizenDispute", "citizen_disputes", [
    _fk("grievance_id", "grievances.id", nullable=False, ondelete="RESTRICT"),
    _fk("citizen_id", "citizens.id", ondelete="SET NULL"),
    _fk("submitted_by_user_id", "users.id", ondelete="SET NULL"),
    T("dispute_reason", nullable=False), S("status", 30, nullable=False, default="submitted"),
    _fk("resolution_summary_id", "resolution_records.id", ondelete="SET NULL"),
    _fk("reviewed_by_user_id", "users.id", ondelete="SET NULL"),
    S("review_outcome", 80), D("reviewed_at"),
])


ALL_MODELS = [
    User, ExternalIdentity, Role, Permission, UserRole, RolePermission,
    Department, OfficerProfile, DepartmentMembership,
    Citizen, GrievanceCategory, Grievance, GrievanceStatusHistory,
    GrievanceAttachment, GrievanceRelation, DuplicateCandidate, GrievanceDepartment,
    Assignment, SLARecord, WorkOrder, WorkOrderDependency, ResolutionRecord,
    WorkflowExecution, WorkflowStep, IdempotencyRecord, OutboxEvent,
    PolicyVersion, HumanReview, AuditLog, AIActionLog, EvidenceRecord,
    AgentRun, AgentToolCall, RetrievalEvidence, IntelligenceFinding,
    GraphNode, GraphEdge, SimulationRun, SimulationResult,
    Notification, CitizenDispute,
]

OfflineAttachmentUpload = _model("OfflineAttachmentUpload", "offline_attachment_uploads", [
    _fk("grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    _fk("uploaded_by_user_id", "users.id", nullable=False, ondelete="CASCADE"),
    _fk("attachment_id", "grievance_attachments.id", nullable=False, unique=True, ondelete="CASCADE"),
    S("object_key", 500, nullable=False, unique=True),
    S("multipart_upload_id", 500, nullable=False, unique=True),
    S("original_filename", 255, nullable=False),
    S("content_type", 120, nullable=False),
    I("size_bytes", nullable=False),
    S("sha256_hash", 64, nullable=False),
    S("status", 30, nullable=False, default="initiated"),
    J("completed_parts"),
    D("expires_at", nullable=False),
], [
    Index("ix_offline_upload_owner_status", "uploaded_by_user_id", "status"),
    CheckConstraint("size_bytes > 0 AND size_bytes <= 15728640", name="ck_offline_upload_size"),
])

GrievanceDraft = _model("GrievanceDraft", "grievance_drafts", [
    _fk("citizen_user_id", "users.id", nullable=False, ondelete="CASCADE", index=True),
    S("language", 12, nullable=False), J("draft_payload", nullable=False),
    J("evidence_manifest"), S("draft_status", 40, nullable=False),
    I("version", nullable=False, default=1), D("expires_at"),
    _fk("grievance_id", "grievances.id", unique=True, ondelete="RESTRICT"),
])
ALL_MODELS.append(GrievanceDraft)
ALL_MODELS.append(OfflineAttachmentUpload)

CommunitySupport = _model("CommunitySupport", "community_supports", [
    _fk("grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    _fk("citizen_user_id", "users.id", nullable=False, ondelete="CASCADE"),
    S("status", 24, nullable=False, default="supported"),
], [
    UniqueConstraint("grievance_id", "citizen_user_id", name="uq_community_support_citizen_grievance"),
    Index("ix_community_support_grievance_status", "grievance_id", "status"),
])
CommunityActivity = _model("CommunityActivity", "community_activities", [
    _fk("department_id", "departments.id", nullable=False, ondelete="RESTRICT"),
    _fk("created_by_user_id", "users.id", nullable=False, ondelete="RESTRICT"),
    S("title", 180, nullable=False), T("description", nullable=False),
    S("activity_type", 50, nullable=False), S("locality", 120, nullable=False),
    D("starts_at", nullable=False), D("ends_at", nullable=False),
    I("capacity"), S("status", 24, nullable=False, default="draft"),
    S("completion_summary", 500), D("verified_at"),
    _fk("verified_by_user_id", "users.id", ondelete="SET NULL"),
], [
    Index("ix_community_activity_status_start", "status", "starts_at"),
    CheckConstraint("ends_at > starts_at", name="ck_community_activity_dates"),
    CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_community_activity_capacity"),
])
CommunityVolunteer = _model("CommunityVolunteer", "community_volunteers", [
    _fk("activity_id", "community_activities.id", nullable=False, ondelete="CASCADE"),
    _fk("citizen_user_id", "users.id", nullable=False, ondelete="CASCADE"),
    S("status", 24, nullable=False, default="registered"),
    D("verified_at"), _fk("verified_by_user_id", "users.id", ondelete="SET NULL"),
], [
    UniqueConstraint("activity_id", "citizen_user_id", name="uq_community_volunteer"),
    Index("ix_community_volunteer_activity_status", "activity_id", "status"),
])
CivicServiceRating = _model("CivicServiceRating", "civic_service_ratings", [
    _fk("grievance_id", "grievances.id", nullable=False, ondelete="CASCADE"),
    _fk("citizen_user_id", "users.id", nullable=False, ondelete="CASCADE"),
    S("rating_type", 24, nullable=False), I("rating", nullable=False),
    S("resolution_state", 24), T("comment"),
], [
    UniqueConstraint("grievance_id", "citizen_user_id", "rating_type", name="uq_civic_rating_type"),
    CheckConstraint("rating >= 1 AND rating <= 5", name="ck_civic_rating_range"),
])
ALL_MODELS.extend([CommunitySupport, CommunityActivity, CommunityVolunteer, CivicServiceRating])
