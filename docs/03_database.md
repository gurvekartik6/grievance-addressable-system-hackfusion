# JanSahayak AI --- Domain Model, ERD, and Database Design

**Project:** HackFusion 4.0\
**Artifact:** Domain and persistence architecture\
**Version:** 1.0\
**Status:** Proposed baseline --- validate identifiers and policy rules
before migrations

------------------------------------------------------------------------

## 1. Purpose and design goals

This document translates the approved product capabilities and user
journeys into a domain model and initial PostgreSQL design for
JanSahayak AI.

The design must support: - Reliable grievance registration and lifecycle
management. - Human review and policy-governed decisions. - Department
assignment and cross-department work coordination. - Evidence management
and provenance. - Duplicate and related-issue candidate review without
destructive merging. - SLA monitoring, disputes, notifications, and
auditability. - Durable agent/workflow execution and safe recovery. -
Historical synthetic data import without confusing it with live
operational data. - Semantic retrieval using PostgreSQL and pgvector as
the initial vector store.

This is a proposed logical and physical design baseline. It is not yet a
migration script. Exact source CSV headers, data types, nullability, and
values must be checked against the supplied files before import
migrations are written.

## 2. Architectural decisions

### 2.1 Persistence principles

1.  PostgreSQL is the system of record for operational data.
2.  Domain services own writes. Agents never write directly to tables.
3.  Each business transaction validates authorization, state, policy,
    and aggregate version.
4.  Important state changes and their outbox events are committed in one
    transaction.
5.  Audit and status history are append-only from application workflows.
6.  Evidence binaries live in private object storage; PostgreSQL stores
    metadata and access references.
7.  Historical synthetic records are kept separate from operational
    grievances.
8.  Embeddings are derived data and can be rebuilt from their source
    records.
9.  Model output is stored as an assessment/recommendation, not as
    authoritative policy.
10. Sensitive-case access is enforced at service and query boundaries,
    not merely hidden in the UI.

### 2.2 Architecture style

Start with a **modular monolith** and separate background workers. Keep
module boundaries explicit so high-load or independently operated
modules can be extracted later.

Recommended initial runtime: - FastAPI application. - PostgreSQL with
pgvector. - LangGraph workflow orchestration. - Background worker
consuming PostgreSQL outbox events. - Private S3-compatible object
storage (MinIO locally). - Langfuse and OpenTelemetry for
observability. - Redis only when a concrete cache, rate-limit, or
ephemeral coordination requirement exists.

Do not introduce Kafka, Temporal, Qdrant, or Kubernetes solely for
appearance. Add them when measured workflow durability, throughput,
operations, or scale requirements justify the complexity. PostgreSQL
remains the source of truth.

## 3. Bounded contexts and ownership

  -----------------------------------------------------------------------
  Bounded context         Owns                    Main responsibilities
  ----------------------- ----------------------- -----------------------
  Identity and Access     users, role             Authentication identity
                          assignments, scoped     mapping and
                          permissions,            authorization
                          sessions/identity links 

  Reference and Policy    categories,             Authoritative routing
                          departments,            and policy
                          jurisdictions, policy   configuration
                          versions                

  Grievance               grievances, status      Registration,
                          history, citizen-facing lifecycle, state
                          references              transitions

  Evidence                evidence metadata,      Secure file metadata,
                          processing jobs,        OCR/vision provenance
                          extracted observations  

  Intelligence            classifications, risk   AI/ML assessments and
                          assessments, duplicate  evidence-backed
                          candidates, evidence    recommendations
                          packages                

  Review and Decision     review tasks, human     Human approvals and
                          decisions, policy       decision records
                          evaluations             

  Assignment and          officers, assignments,  Department routing and
  Operations              work orders,            work execution
                          dependencies            

  SLA and Escalation      SLA evaluations,        Due dates, risk
                          escalations             thresholds, escalation
                                                  events

  Dispute and Resolution  disputes, resolution    Citizen challenges and
                          records, recurrence     controlled reopening
                          candidates              

  Workflow Runtime        workflow instances,     Durable orchestration
                          task attempts,          and recovery
                          checkpoints             

  Communication           notifications, delivery Independent
                          attempts, templates     notification lifecycle

  Audit and Observability audit events, outbox    Accountability and
                          events, trace           event publication
                          references              

  Historical Data         source imports,         Synthetic corpus and
                          historical grievances,  retrieval provenance
                          historical embeddings   
  -----------------------------------------------------------------------

Each context owns its schema or clearly named table namespace and
exposes application-service interfaces. Cross-context writes should
occur through application services or domain events, not arbitrary table
updates.

## 4. Core entity inventory

### 4.1 Identity and access

  ---------------------------------------------------------------------------
  Entity                    Purpose                 Key relationships
  ------------------------- ----------------------- -------------------------
  `users`                   Internal platform       role assignments, citizen
                            identity                profile, officer profile

  `citizen_profiles`        Citizen-facing profile  user
                            and preferences         

  `officer_profiles`        Officer                 user, department
                            directory/profile       

  `roles`                   Named role definitions  role assignments

  `permissions`             Fine-grained            role permissions
                            capabilities            

  `user_role_assignments`   User role with scope    user, role,
                            and validity            department/jurisdiction
                                                    scope
  ---------------------------------------------------------------------------

Authentication credentials should be delegated to an OIDC identity
provider where possible. Do not store plaintext passwords. Store only
the minimum identity claims needed by the application.

### 4.2 Reference and policy

  --------------------------------------------------------------------------------
  Entity                       Purpose                     Key relationships
  ---------------------------- --------------------------- -----------------------
  `categories`                 Imported/current category   responsible department
                               and subcategory master      

  `departments`                Department directory        officers, work orders

  `jurisdictions`              Geographic/administrative   department and
                               scopes                      assignments

  `category_policy_versions`   Versioned policy            category
                               interpretation and          
                               operational rules           

  `policy_rules`               Individual deterministic    policy version
                               rules within a policy       
                               version                     
  --------------------------------------------------------------------------------

Preserve imported source identifiers in dedicated `source_*_id` columns.
Do not assume a CSV identifier is a UUID. Use internal UUID primary keys
and unique source-key columns where appropriate.

The category master is authoritative for `sensitive`, `identity_hiding`,
and `auto_resolution_allowed`. Policy evaluation must use a known
version and must fail closed for protected actions if policy cannot be
evaluated.

### 4.3 Grievance and lifecycle

  ----------------------------------------------------------------------------
  Entity                       Purpose                 Key relationships
  ---------------------------- ----------------------- -----------------------
  `grievances`                 Operational complaint   citizen, category,
                               aggregate               status history

  `grievance_status_history`   Append-only lifecycle   grievance, actor
                               transitions             

  `grievance_drafts`           Unconfirmed citizen     citizen
                               intake drafts           

  `grievance_references`       Public-safe tracking    grievance
                               reference mapping       

  `grievance_relations`        Non-destructive         two grievances
                               relationship/group      
                               links                   
  ----------------------------------------------------------------------------

Do not use a draft as a registered grievance. Draft confirmation is an
explicit command that creates the operational grievance.

### 4.4 Evidence

  ----------------------------------------------------------------------------
  Entity                       Purpose                 Key relationships
  ---------------------------- ----------------------- -----------------------
  `evidence_items`             File metadata, storage  grievance
                               key, owner and access   
                               classification          

  `evidence_processing_jobs`   OCR, transcription, or  evidence item
                               vision processing       
                               status                  

  `evidence_observations`      Extracted AI            evidence item, agent
                               observations and        run
                               verification status     
  ----------------------------------------------------------------------------

AI observations are unverified until accepted by an authorized human or
otherwise confirmed through an explicitly approved process. Keep
original evidence immutable; corrected interpretations are new
observations, not destructive edits.

### 4.5 Intelligence and decisions

  --------------------------------------------------------------------------
  Entity                     Purpose                 Key relationships
  -------------------------- ----------------------- -----------------------
  `agent_runs`               Agent/workflow          grievance, workflow
                             execution metadata      

  `classifications`          Versioned               grievance, agent run
                             classification outputs  

  `risk_assessments`         SLA/priority risk       grievance, agent run
                             outputs                 

  `duplicate_candidates`     Potential               two grievances, agent
                             duplicate/related pairs run

  `evidence_packages`        Structured evidence     grievance, agent run
                             bundle for a decision   

  `evidence_package_items`   Evidence references     evidence package
                             within a package        

  `policy_decisions`         Deterministic policy    grievance, policy
                             result and version      version

  `review_tasks`             Human review work item  grievance

  `human_decisions`          Human action and        review task, reviewer
                             rationale               
  --------------------------------------------------------------------------

Do not persist hidden chain-of-thought. Persist concise rationale,
structured outputs, evidence IDs, uncertainty, model/provider/version,
policy version, and action outcomes.

### 4.6 Assignment and work execution

  -----------------------------------------------------------------------------
  Entity                      Purpose                   Key relationships
  --------------------------- ------------------------- -----------------------
  `assignments`               Assignment of grievance   grievance, officer,
                              to                        department
                              officer/team/department   

  `coordination_plans`        Multi-department          grievance
                              execution plan            

  `work_orders`               Department-level work     grievance, department,
                              item                      coordination plan

  `work_order_dependencies`   Directed dependency       predecessor and
                              between work orders       dependent work order

  `work_order_events`         Append-only work-order    work order
                              history                   
  -----------------------------------------------------------------------------

A grievance can have multiple work orders. Work orders must have
explicit ownership and dependency status. A case cannot reach a
completion state while required dependencies remain open.

### 4.7 SLA, disputes, and communications

  -------------------------------------------------------------------------
  Entity                    Purpose                 Key relationships
  ------------------------- ----------------------- -----------------------
  `sla_evaluations`         Snapshot of             grievance, category
                            deterministic SLA       policy version
                            calculation             

  `escalations`             Escalation event and    grievance, work order
                            resolution              

  `disputes`                Citizen challenge to a  grievance, citizen
                            resolution              

  `resolution_records`      Proposed and approved   grievance
                            resolution details      

  `recurrence_candidates`   Possible recurrence     prior and new grievance
                            after resolution        

  `notifications`           Notification intent and user, grievance
                            delivery state          

  `notification_attempts`   Individual provider     notification
                            attempts                
  -------------------------------------------------------------------------

Notification delivery must be independent from grievance registration.
Failed notifications must not roll back a committed grievance.

### 4.8 Workflow, audit, and integration

  ------------------------------------------------------------------------
  Entity                   Purpose                 Key relationships
  ------------------------ ----------------------- -----------------------
  `workflow_instances`     Durable business        grievance
                           workflow state          

  `workflow_tasks`         Individual task state   workflow instance

  `workflow_checkpoints`   Durable resumable state workflow instance/task

  `workflow_attempts`      Retry and failure       workflow task
                           history                 

  `idempotency_records`    Request/action          actor and operation
                           deduplication           

  `outbox_events`          Transactional event     aggregate reference
                           publication             

  `audit_events`           Append-only             actor and affected
                           security/business audit resource

  `trace_references`       Sanitized observability workflow/agent run
                           references              
  ------------------------------------------------------------------------

### 4.9 Historical synthetic data

  -----------------------------------------------------------------------
  Entity                              Purpose
  ----------------------------------- -----------------------------------
  `historical_import_batches`         Import provenance, checksum, source
                                      filename, import status

  `historical_grievances`             Imported synthetic historical
                                      complaints

  `historical_embeddings`             Embedding vectors and model
                                      metadata

  `historical_department_reference`   Optional mapping from source
                                      department identifiers to internal
                                      reference rows
  -----------------------------------------------------------------------

Keep the source CSV tables logically separate. Preserve source IDs and
source columns. Do not silently normalize away source values. Any
cleaned or transformed values should be stored separately with
transformation provenance.

## 5. Logical ERD

The diagram below focuses on the operational core. Supporting tables
such as audit, outbox, notification attempts, model metadata, and import
batches are described in the entity inventory and should be included in
the physical schema.

``` mermaid
erDiagram
    USERS ||--o| CITIZEN_PROFILES : has
    USERS ||--o| OFFICER_PROFILES : has
    USERS ||--o{ USER_ROLE_ASSIGNMENTS : receives
    ROLES ||--o{ USER_ROLE_ASSIGNMENTS : assigned
    DEPARTMENTS ||--o{ OFFICER_PROFILES : includes
    DEPARTMENTS ||--o{ CATEGORIES : responsible_for

    USERS ||--o{ GRIEVANCE_DRAFTS : creates
    USERS ||--o{ GRIEVANCES : submits
    CATEGORIES ||--o{ GRIEVANCES : classifies
    GRIEVANCES ||--o{ GRIEVANCE_STATUS_HISTORY : records
    GRIEVANCES ||--o{ EVIDENCE_ITEMS : contains

    EVIDENCE_ITEMS ||--o{ EVIDENCE_PROCESSING_JOBS : processed_by
    EVIDENCE_ITEMS ||--o{ EVIDENCE_OBSERVATIONS : yields

    GRIEVANCES ||--o{ AGENT_RUNS : analyzed_by
    GRIEVANCES ||--o{ CLASSIFICATIONS : classified_by
    GRIEVANCES ||--o{ RISK_ASSESSMENTS : assessed_by
    GRIEVANCES ||--o{ DUPLICATE_CANDIDATES : candidate_a
    GRIEVANCES ||--o{ EVIDENCE_PACKAGES : has
    EVIDENCE_PACKAGES ||--o{ EVIDENCE_PACKAGE_ITEMS : contains
    GRIEVANCES ||--o{ POLICY_DECISIONS : evaluated_by
    GRIEVANCES ||--o{ REVIEW_TASKS : requires
    REVIEW_TASKS ||--o{ HUMAN_DECISIONS : receives

    GRIEVANCES ||--o{ ASSIGNMENTS : assigned_through
    GRIEVANCES ||--o{ COORDINATION_PLANS : coordinated_by
    COORDINATION_PLANS ||--o{ WORK_ORDERS : creates
    DEPARTMENTS ||--o{ WORK_ORDERS : owns
    WORK_ORDERS ||--o{ WORK_ORDER_DEPENDENCIES : predecessor
    WORK_ORDERS ||--o{ WORK_ORDER_EVENTS : records

    GRIEVANCES ||--o{ SLA_EVALUATIONS : evaluated_for
    GRIEVANCES ||--o{ ESCALATIONS : escalates
    GRIEVANCES ||--o{ DISPUTES : challenged_by
    GRIEVANCES ||--o{ RESOLUTION_RECORDS : resolved_by
    GRIEVANCES ||--o{ NOTIFICATIONS : communicates

    GRIEVANCES ||--o{ WORKFLOW_INSTANCES : orchestrated_by
    WORKFLOW_INSTANCES ||--o{ WORKFLOW_TASKS : contains
    WORKFLOW_TASKS ||--o{ WORKFLOW_ATTEMPTS : attempts
    WORKFLOW_INSTANCES ||--o{ WORKFLOW_CHECKPOINTS : checkpoints
```

**ERD note:** `DUPLICATE_CANDIDATES` is a pair relationship between two
grievance records. The Mermaid relationship is conceptual; the physical
table must have two explicit foreign keys (`grievance_id_a`,
`grievance_id_b`) and a check/unique strategy that prevents self-pairs
and duplicate unordered pairs.

## 6. Initial PostgreSQL schema conventions

### 6.1 Common conventions

-   Primary keys: UUID generated by the application or PostgreSQL.
-   Timestamps: `timestamptz`, stored in UTC.
-   Human-readable tracking references: separate from internal UUIDs.
-   Enumerations: prefer constrained text or lookup tables initially;
    use PostgreSQL enum only for stable, tightly controlled values.
-   Mutable aggregate concurrency: integer `version` column.
-   JSONB: use for versioned, schema-validated metadata---not as a
    substitute for relational structure.
-   Foreign keys: explicit and indexed where query patterns require.
-   Deletion: use soft deletion only where a real business/legal
    requirement exists; prefer status and retention controls over
    generic `deleted=true`.
-   PII: separate or tightly scope identity/contact fields; do not
    replicate into analytics or traces.

### 6.2 Core table proposal

The following is a logical column proposal. Final column nullability,
lengths, and constraints must be verified against actual product
requirements and source files.

#### `users`

-   `id UUID PRIMARY KEY`
-   `identity_provider TEXT NOT NULL`
-   `identity_subject TEXT NOT NULL`
-   `email TEXT`
-   `display_name TEXT`
-   `is_active BOOLEAN NOT NULL DEFAULT TRUE`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `updated_at TIMESTAMPTZ NOT NULL`
-   Unique: (`identity_provider`, `identity_subject`)

#### `citizen_profiles`

-   `id UUID PRIMARY KEY`
-   `user_id UUID NOT NULL UNIQUE REFERENCES users(id)`
-   `preferred_language TEXT`
-   `contact_preferences JSONB`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `updated_at TIMESTAMPTZ NOT NULL`

Keep phone/address data out of this table unless needed. If stored,
classify it as PII and apply encryption, access controls, and retention
rules.

#### `departments`

-   `id UUID PRIMARY KEY`
-   `source_department_id TEXT UNIQUE`
-   `name TEXT NOT NULL`
-   `description TEXT`
-   `jurisdiction_id UUID`
-   `is_active BOOLEAN NOT NULL DEFAULT TRUE`
-   `source_metadata JSONB`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `updated_at TIMESTAMPTZ NOT NULL`

#### `categories`

-   `id UUID PRIMARY KEY`
-   `source_category_id TEXT NOT NULL UNIQUE`
-   `parent_source_category_id TEXT`
-   `name TEXT NOT NULL`
-   `responsible_department_id UUID REFERENCES departments(id)`
-   `sensitive BOOLEAN NOT NULL`
-   `identity_hiding BOOLEAN NOT NULL`
-   `auto_resolution_allowed BOOLEAN NOT NULL`
-   `sla_days INTEGER`
-   `is_active BOOLEAN NOT NULL DEFAULT TRUE`
-   `source_metadata JSONB`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `updated_at TIMESTAMPTZ NOT NULL`

The exact category hierarchy and source identifiers must be mapped from
the supplied category master; do not assume the source ID is numeric or
that subcategory rows share the same structure.

#### `grievance_drafts`

-   `id UUID PRIMARY KEY`
-   `citizen_user_id UUID NOT NULL REFERENCES users(id)`
-   `language TEXT NOT NULL`
-   `draft_payload JSONB NOT NULL`
-   `evidence_manifest JSONB`
-   `draft_status TEXT NOT NULL`
-   `expires_at TIMESTAMPTZ`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `updated_at TIMESTAMPTZ NOT NULL`

Draft payload must be validated against a versioned Pydantic schema. It
is not an authoritative grievance record.

#### `grievances`

-   `id UUID PRIMARY KEY`
-   `tracking_reference TEXT NOT NULL UNIQUE`
-   `citizen_user_id UUID NOT NULL REFERENCES users(id)`
-   `category_id UUID NOT NULL REFERENCES categories(id)`
-   `description TEXT NOT NULL`
-   `language TEXT NOT NULL`
-   `locality_reference TEXT`
-   `submitted_at TIMESTAMPTZ NOT NULL`
-   `current_status TEXT NOT NULL`
-   `sensitivity_classification TEXT NOT NULL`
-   `identity_hidden BOOLEAN NOT NULL DEFAULT FALSE`
-   `version BIGINT NOT NULL DEFAULT 1`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `updated_at TIMESTAMPTZ NOT NULL`

Avoid storing exact location unless required. If precise location is
necessary, isolate it in a protected location table with restricted
access and retention.

#### `grievance_status_history`

-   `id UUID PRIMARY KEY`
-   `grievance_id UUID NOT NULL REFERENCES grievances(id)`
-   `from_status TEXT`
-   `to_status TEXT NOT NULL`
-   `actor_type TEXT NOT NULL`
-   `actor_id UUID`
-   `reason_code TEXT`
-   `reason_summary TEXT`
-   `policy_version_id UUID`
-   `created_at TIMESTAMPTZ NOT NULL`

Append-only through application permissions. Add an index on
(`grievance_id`, `created_at`).

#### `evidence_items`

-   `id UUID PRIMARY KEY`
-   `grievance_id UUID NOT NULL REFERENCES grievances(id)`
-   `uploaded_by UUID REFERENCES users(id)`
-   `storage_key TEXT NOT NULL UNIQUE`
-   `original_filename TEXT`
-   `media_type TEXT NOT NULL`
-   `file_size_bytes BIGINT NOT NULL`
-   `sha256_checksum TEXT NOT NULL`
-   `classification TEXT NOT NULL`
-   `scan_status TEXT NOT NULL`
-   `created_at TIMESTAMPTZ NOT NULL`

Do not expose `storage_key` as a public URL. Use short-lived authorized
download URLs or a controlled download endpoint.

#### `agent_runs`

-   `id UUID PRIMARY KEY`
-   `workflow_instance_id UUID`
-   `grievance_id UUID REFERENCES grievances(id)`
-   `agent_name TEXT NOT NULL`
-   `agent_version TEXT NOT NULL`
-   `model_provider TEXT`
-   `model_name TEXT`
-   `model_version TEXT`
-   `input_schema_version TEXT`
-   `output_schema_version TEXT`
-   `status TEXT NOT NULL`
-   `confidence NUMERIC(5,4)`
-   `trace_id TEXT`
-   `started_at TIMESTAMPTZ NOT NULL`
-   `completed_at TIMESTAMPTZ`
-   `error_code TEXT`

Do not store private chain-of-thought or unredacted sensitive prompts.
Persist structured input/output only when retention and access policy
allow it.

#### `classifications`

-   `id UUID PRIMARY KEY`
-   `grievance_id UUID NOT NULL REFERENCES grievances(id)`
-   `agent_run_id UUID NOT NULL REFERENCES agent_runs(id)`
-   `category_id UUID REFERENCES categories(id)`
-   `subcategory_source_id TEXT`
-   `confidence NUMERIC(5,4)`
-   `rationale_summary TEXT`
-   `created_at TIMESTAMPTZ NOT NULL`

#### `risk_assessments`

-   `id UUID PRIMARY KEY`
-   `grievance_id UUID NOT NULL REFERENCES grievances(id)`
-   `agent_run_id UUID REFERENCES agent_runs(id)`
-   `risk_type TEXT NOT NULL`
-   `risk_level TEXT NOT NULL`
-   `score NUMERIC(8,5)`
-   `factors JSONB NOT NULL`
-   `evidence_references JSONB`
-   `created_at TIMESTAMPTZ NOT NULL`

#### `duplicate_candidates`

-   `id UUID PRIMARY KEY`
-   `grievance_id_a UUID NOT NULL REFERENCES grievances(id)`
-   `grievance_id_b UUID NOT NULL REFERENCES grievances(id)`
-   `similarity_score NUMERIC(6,5)`
-   `signals JSONB NOT NULL`
-   `review_status TEXT NOT NULL`
-   `reviewed_by UUID REFERENCES users(id)`
-   `reviewed_at TIMESTAMPTZ`
-   `created_at TIMESTAMPTZ NOT NULL`
-   Check: `grievance_id_a <> grievance_id_b`
-   Canonicalize pair order in application or use a generated canonical
    pair key to prevent reversed duplicates.

#### `policy_decisions`

-   `id UUID PRIMARY KEY`
-   `grievance_id UUID NOT NULL REFERENCES grievances(id)`
-   `policy_version_id UUID NOT NULL`
-   `decision_code TEXT NOT NULL`
-   `allowed_actions JSONB NOT NULL`
-   `blocked_actions JSONB NOT NULL`
-   `reason_codes JSONB NOT NULL`
-   `evaluated_at TIMESTAMPTZ NOT NULL`

Policy decisions must be reproducible from the stored policy version and
relevant inputs.

#### `review_tasks`

-   `id UUID PRIMARY KEY`
-   `grievance_id UUID NOT NULL REFERENCES grievances(id)`
-   `review_reason TEXT NOT NULL`
-   `required_permission TEXT NOT NULL`
-   `status TEXT NOT NULL`
-   `assigned_reviewer_id UUID REFERENCES users(id)`
-   `due_at TIMESTAMPTZ`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `completed_at TIMESTAMPTZ`

#### `human_decisions`

-   `id UUID PRIMARY KEY`
-   `review_task_id UUID NOT NULL REFERENCES review_tasks(id)`
-   `reviewer_id UUID NOT NULL REFERENCES users(id)`
-   `decision_code TEXT NOT NULL`
-   `reason TEXT NOT NULL`
-   `input_grievance_version BIGINT NOT NULL`
-   `created_at TIMESTAMPTZ NOT NULL`

#### `assignments`

-   `id UUID PRIMARY KEY`
-   `grievance_id UUID NOT NULL REFERENCES grievances(id)`
-   `department_id UUID NOT NULL REFERENCES departments(id)`
-   `officer_user_id UUID REFERENCES users(id)`
-   `assignment_status TEXT NOT NULL`
-   `assigned_by UUID REFERENCES users(id)`
-   `assigned_at TIMESTAMPTZ NOT NULL`
-   `ended_at TIMESTAMPTZ`

#### `coordination_plans`

-   `id UUID PRIMARY KEY`
-   `grievance_id UUID NOT NULL REFERENCES grievances(id)`
-   `lead_department_id UUID NOT NULL REFERENCES departments(id)`
-   `status TEXT NOT NULL`
-   `approved_by UUID REFERENCES users(id)`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `completed_at TIMESTAMPTZ`

#### `work_orders`

-   `id UUID PRIMARY KEY`
-   `coordination_plan_id UUID REFERENCES coordination_plans(id)`
-   `grievance_id UUID NOT NULL REFERENCES grievances(id)`
-   `department_id UUID NOT NULL REFERENCES departments(id)`
-   `owner_user_id UUID REFERENCES users(id)`
-   `title TEXT NOT NULL`
-   `description TEXT`
-   `status TEXT NOT NULL`
-   `due_at TIMESTAMPTZ`
-   `version BIGINT NOT NULL DEFAULT 1`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `updated_at TIMESTAMPTZ NOT NULL`

#### `work_order_dependencies`

-   `id UUID PRIMARY KEY`
-   `predecessor_work_order_id UUID NOT NULL REFERENCES work_orders(id)`
-   `dependent_work_order_id UUID NOT NULL REFERENCES work_orders(id)`
-   `dependency_type TEXT NOT NULL`
-   `status TEXT NOT NULL`
-   Check: predecessor and dependent IDs must differ.
-   Unique: (`predecessor_work_order_id`, `dependent_work_order_id`)

Prevent dependency cycles in the domain service or with a validated
graph operation; a simple foreign key cannot prevent cycles.

#### `disputes`

-   `id UUID PRIMARY KEY`
-   `grievance_id UUID NOT NULL REFERENCES grievances(id)`
-   `citizen_user_id UUID NOT NULL REFERENCES users(id)`
-   `reason TEXT NOT NULL`
-   `status TEXT NOT NULL`
-   `reviewed_by UUID REFERENCES users(id)`
-   `decision_reason TEXT`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `resolved_at TIMESTAMPTZ`

#### `workflow_instances`

-   `id UUID PRIMARY KEY`
-   `workflow_type TEXT NOT NULL`
-   `business_reference_type TEXT NOT NULL`
-   `business_reference_id UUID NOT NULL`
-   `status TEXT NOT NULL`
-   `current_node TEXT`
-   `workflow_version TEXT NOT NULL`
-   `correlation_id TEXT NOT NULL`
-   `trace_id TEXT`
-   `started_at TIMESTAMPTZ NOT NULL`
-   `updated_at TIMESTAMPTZ NOT NULL`
-   `completed_at TIMESTAMPTZ`

#### `workflow_tasks`

-   `id UUID PRIMARY KEY`
-   `workflow_instance_id UUID NOT NULL REFERENCES workflow_instances(id)`
-   `task_key TEXT NOT NULL`
-   `status TEXT NOT NULL`
-   `attempt_count INTEGER NOT NULL DEFAULT 0`
-   `available_at TIMESTAMPTZ`
-   `locked_at TIMESTAMPTZ`
-   `last_error_code TEXT`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `updated_at TIMESTAMPTZ NOT NULL`
-   Unique: (`workflow_instance_id`, `task_key`)

#### `workflow_checkpoints`

-   `id UUID PRIMARY KEY`
-   `workflow_instance_id UUID NOT NULL REFERENCES workflow_instances(id)`
-   `checkpoint_key TEXT NOT NULL`
-   `checkpoint_version TEXT NOT NULL`
-   `state_payload JSONB NOT NULL`
-   `created_at TIMESTAMPTZ NOT NULL`

Checkpoint payloads must be schema-versioned, encrypted or redacted
where appropriate, and free of unnecessary PII.

#### `idempotency_records`

-   `id UUID PRIMARY KEY`
-   `scope_key TEXT NOT NULL`
-   `idempotency_key TEXT NOT NULL`
-   `request_hash TEXT NOT NULL`
-   `response_status INTEGER`
-   `response_reference TEXT`
-   `created_at TIMESTAMPTZ NOT NULL`
-   `expires_at TIMESTAMPTZ`
-   Unique: (`scope_key`, `idempotency_key`)

A reused key with a different request hash must be rejected.

#### `outbox_events`

-   `id UUID PRIMARY KEY`
-   `aggregate_type TEXT NOT NULL`
-   `aggregate_id UUID NOT NULL`
-   `event_type TEXT NOT NULL`
-   `payload JSONB NOT NULL`
-   `occurred_at TIMESTAMPTZ NOT NULL`
-   `published_at TIMESTAMPTZ`
-   `attempt_count INTEGER NOT NULL DEFAULT 0`
-   `last_error_code TEXT`

Outbox payloads should contain identifiers and minimal event data, not
full complaint text or sensitive evidence.

#### `audit_events`

-   `id UUID PRIMARY KEY`
-   `actor_type TEXT NOT NULL`
-   `actor_id UUID`
-   `action TEXT NOT NULL`
-   `resource_type TEXT NOT NULL`
-   `resource_id UUID`
-   `reason_code TEXT`
-   `policy_version_id UUID`
-   `correlation_id TEXT`
-   `trace_id TEXT`
-   `metadata JSONB`
-   `created_at TIMESTAMPTZ NOT NULL`

Treat audit events as append-only. Restrict read access and redact
sensitive metadata.

## 7. Historical import and retrieval model

### 7.1 Import isolation

Create distinct import tables for the supplied CSV files, preserving the
source structure: - Category master import. - Department directory
import. - Historical grievance import.

For every import batch, record: - Original filename. - File checksum. -
Import timestamp. - Importer identity or system process. - Source row
count. - Accepted/rejected row counts. - Validation errors. - Import
schema version.

Keep the source identifiers intact. Build explicit mapping tables only
where internal UUID references are required.

### 7.2 Join and mapping rules

Use the supplied dataset relationships: - Historical grievance
`category_id` → category master `category_id`. - Historical grievance
`department_id` → department directory `department_id`. - Category
master `responsible_department_id` → department directory
`department_id`.

The exact SQL types and source column names must be verified from the
files. Do not coerce source identifiers to integers without inspecting
the data.

### 7.3 Retrieval embeddings

Store historical embeddings with: - Historical record ID. - Embedding
model/provider and version. - Vector dimension. - Text
normalization/version. - Creation timestamp. - Source import batch ID.

Use pgvector initially. Re-embedding should be possible without changing
the source historical row. Retrieval results must include historical
source IDs and must be described as supporting evidence, not
authoritative truth.

## 8. Indexing and query patterns

Initial index candidates (confirm with `EXPLAIN ANALYZE` and realistic
test data):

  ----------------------------------------------------------------------------------
  Table                        Index                         Purpose
  ---------------------------- ----------------------------- -----------------------
  `grievances`                 unique (`tracking_reference`) Citizen lookup

  `grievances`                 (`citizen_user_id`,           Citizen case history
                               `created_at DESC`)            

  `grievances`                 (`current_status`,            Officer queues
                               `updated_at`)                 

  `grievances`                 (`category_id`,               Category analytics
                               `submitted_at DESC`)          

  `grievance_status_history`   (`grievance_id`,              Timeline
                               `created_at DESC`)            

  `evidence_items`             (`grievance_id`,              Case evidence
                               `created_at`)                 

  `review_tasks`               (`status`, `due_at`)          Review queue

  `assignments`                (`department_id`,             Department queue
                               `assignment_status`,          
                               `assigned_at`)                

  `work_orders`                (`department_id`, `status`,   Work queue
                               `due_at`)                     

  `work_order_dependencies`    (`dependent_work_order_id`,   Dependency evaluation
                               `status`)                     

  `workflow_tasks`             (`status`, `available_at`)    Worker polling

  `outbox_events`              partial index on unpublished  Event publisher
                               rows                          

  `audit_events`               (`resource_type`,             Resource audit history
                               `resource_id`,                
                               `created_at DESC`)            

  `duplicate_candidates`       (`review_status`,             Candidate review queue
                               `created_at DESC`)            
  ----------------------------------------------------------------------------------

For outbox polling, consider a partial index:
`CREATE INDEX ... ON outbox_events (occurred_at) WHERE published_at IS NULL;`

For semantic search, choose pgvector index type and parameters only
after measuring corpus size, recall, and latency. Do not assume an
approximate index is always better for the initial 800-record corpus.

## 9. Transaction boundaries and consistency rules

### 9.1 Citizen registration transaction

One database transaction must: 1. Validate the confirmed draft and
idempotency record. 2. Insert grievance. 3. Insert initial
status-history row. 4. Insert audit event. 5. Insert outbox event. 6.
Store idempotent response reference. 7. Commit.

Do not call an LLM or notification provider inside this transaction.

### 9.2 Human decision transaction

One transaction must: 1. Verify reviewer authorization and scope. 2.
Lock or compare the grievance aggregate version. 3. Validate current
state and policy version. 4. Insert human decision. 5. Apply permitted
state transition. 6. Append status history and audit event. 7. Insert
outbox event. 8. Commit.

If audit persistence fails, the protected state change must roll back.

### 9.3 Cross-department plan transaction

One transaction must create the coordination plan, work orders,
dependency records, audit event, and outbox event. Notifications are
asynchronous.

### 9.4 External side effects

Use an action execution record and idempotency key for any side effect
outside PostgreSQL. If the result is uncertain, reconcile before retry.
Never blindly repeat an operation that might have succeeded.

## 10. State and integrity constraints

-   A grievance tracking reference is unique and immutable.
-   A grievance's source category and policy context are recorded for
    reproducibility.
-   Status transitions occur only through a domain service.
-   Status history is append-only.
-   A duplicate candidate cannot reference the same grievance twice.
-   A duplicate candidate pair is unique regardless of pair ordering.
-   A work-order dependency cannot point to itself.
-   Dependency graph must remain acyclic.
-   A work order must belong to a grievance and authorized department.
-   Completion requires all mandatory dependencies and required
    evidence.
-   `auto_resolution_allowed=false` blocks automated closure.
-   Sensitive and identity-hiding categories require human review.
-   Citizen dispute does not erase resolution history.
-   A stale aggregate version is rejected.
-   A reused idempotency key with a different request body is rejected.
-   An unpublished outbox event remains retryable and observable.

## 11. Security and privacy controls

1.  Enforce authorization in backend services and data-access methods.
2.  Apply jurisdiction and department scope to every officer/admin
    query.
3.  Use separate permissions for viewing sensitive case identity and
    complaint content.
4.  Keep evidence objects private; use short-lived access URLs.
5.  Encrypt traffic and sensitive stored fields.
6.  Store secrets in a secret manager or deployment environment, never
    in source control.
7.  Validate MIME type, file size, checksum, and malware scan status for
    uploads.
8.  Treat complaint text and attachments as untrusted input; defend
    against prompt injection.
9.  Allowlist tools and actions; never allow arbitrary SQL, shell, or
    unrestricted HTTP from agents.
10. Redact PII from Langfuse traces, logs, and analytics.
11. Define retention and deletion rules before production.
12. Log access to sensitive records.

## 12. Migration and implementation sequence

Recommended order:

1.  **Foundation:** extensions, UUID strategy, common timestamps,
    migration tooling.
2.  **Reference data:** departments, categories, source identifiers,
    import batches.
3.  **Identity and access:** users, roles, scoped role assignments,
    profiles.
4.  **Grievance core:** drafts, grievances, status history, idempotency.
5.  **Evidence:** metadata, private storage integration, processing
    jobs.
6.  **Policy:** policy versions, rules, decisions.
7.  **Workflow and audit:** workflow instances/tasks/checkpoints, audit,
    outbox.
8.  **Intelligence:** agent runs, classifications, risk assessments,
    duplicate candidates, evidence packages.
9.  **Review and operations:** review tasks, human decisions,
    assignments, work orders, dependencies.
10. **SLA and citizen follow-up:** SLA evaluations, escalations,
    disputes, resolutions, notifications.
11. **Historical corpus:** import tables, validation, historical
    records, embeddings.
12. **Indexes and performance:** query plans, load tests, vector
    retrieval evaluation.

Do not implement all tables in one migration. Keep migrations small,
reversible where practical, and covered by integration tests.

## 13. Required tests before schema freeze

-   Source CSV contract tests: headers, row counts, nulls, IDs, and join
    integrity.
-   Migration up/down tests on a clean database.
-   Foreign-key and unique-constraint tests.
-   Category-to-department mapping tests.
-   Sensitive/identity-hiding policy tests.
-   Citizen confirmation and idempotent registration tests.
-   Transaction rollback test when audit insert fails.
-   Outbox publisher retry and duplicate-delivery tests.
-   Concurrent update/version conflict tests.
-   Duplicate candidate pair-order tests.
-   Work-order dependency cycle tests.
-   Mandatory dependency completion tests.
-   Restricted-case access tests for every role and scope.
-   Evidence access and upload-validation tests.
-   Historical retrieval provenance tests.
-   PII redaction tests for logs and traces.
-   Backup and restore exercise.

## 14. Decisions to resolve before implementation

The following require explicit product/engineering decisions rather than
assumptions:

1.  What is the exact hierarchy of category and subcategory rows in the
    supplied master?
2.  Are source department/category identifiers strings, integers, or
    mixed? Verify exact values.
3.  What is the authoritative jurisdiction model for the demo?
4.  Which fields are mandatory for each category?
5.  Which state transitions are allowed for each grievance type?
6.  What are the exact SLA start, pause, and stop rules?
7.  What identity provider and citizen authentication method will the
    demo use?
8.  What data is visible to a citizen when identity hiding is enabled?
9.  What is the evidence retention and deletion policy?
10. What are the allowed work-order completion and approval rules?
11. Which actions require two-person approval, if any?
12. Which analytics thresholds and minimum sample sizes will be used?
13. What is the required vector embedding dimension and selected model?
14. What trace fields are allowed in public judge-facing observability?

## 15. Definition of done

-   [ ] Bounded contexts and write ownership reviewed.
-   [ ] Logical ERD reviewed against user journeys.
-   [ ] Source CSV schemas inspected and mapped exactly.
-   [ ] Operational and historical data separation agreed.
-   [ ] State transitions and protected actions specified.
-   [ ] Sensitive-data access model reviewed.
-   [ ] Transaction boundaries approved.
-   [ ] Idempotency, outbox, and recovery strategy approved.
-   [ ] Indexes justified by query patterns.
-   [ ] Migration and test plan accepted.