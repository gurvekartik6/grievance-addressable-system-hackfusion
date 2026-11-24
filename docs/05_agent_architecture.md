# JanSahayak AI --- Agent Architecture and LangGraph Workflow Design

**Version:** 1.0 · **Status:** Proposed implementation design

## 1. Purpose

Define how the 12 logical agent roles and deterministic services
collaborate under a controlled LangGraph supervisor. The design
deliberately avoids making every component an autonomous LLM agent.

## 2. Core architecture decisions

-   LangGraph coordinates bounded workflow steps and human interrupts.
-   A deterministic supervisor/router chooses the next node from
    validated state and policy results.
-   LLMs produce structured proposals, summaries, classifications, and
    hypotheses only where useful.
-   Domain services perform all writes and enforce authorization,
    policy, state, and idempotency.
-   Agents have no direct database credentials and no arbitrary network,
    shell, or SQL access.
-   Long-running workflow state is checkpointed; production durable
    execution strategy must be validated against the selected LangGraph
    persistence/deployment approach.
-   Human approval is an explicit pause/resume boundary.
-   Model reasoning is not exposed. Persist concise rationale and
    evidence references.

## 3. Logical roles

  -------------------------------------------------------------------------------------------------
  Role              Type                          Responsibility           Output
  ----------------- ----------------------------- ------------------------ ------------------------
  Conversation      LLM + deterministic           Multilingual intake and  Draft fields
                    validators                    clarification            

  Classification    LLM/ML                        Category and subcategory Typed classification
                                                  candidates               

  Retrieval         Retrieval service             Similar historical       Ranked source references
                                                  evidence                 

  Duplicate         Embedding + rules             Candidate                Candidate records
  detection                                       duplicate/related pairs  

  Risk intelligence Deterministic/statistical +   SLA/priority signals     Risk assessment
                    optional model                                         

  Verification      Rules + OCR/vision tools      Missing data,            Verification report
                                                  contradictions, evidence 
                                                  observations             

  Policy            Deterministic service         Evaluate                 Policy decision
                                                  permitted/blocked        
                                                  actions                  

  Decision          LLM-assisted + rules          Recommend next action    Decision proposal

  Human review      Human workflow                Approve/correct/reject   Human decision
                                                  gated proposal           

  Assignment        Optimization/rules            Recommend eligible       Assignment proposal
                                                  department/officer       

  Execution         Allowlisted domain tools      Execute approved action  Action result

  Follow-up         Workflow + templates          Citizen updates,         Communication/workflow
                                                  disputes, reminders      event

  Supervisor        Deterministic LangGraph       Sequence, branching,     Next graph node
                    router                        pause/resume             
  -------------------------------------------------------------------------------------------------

## 4. High-level graph

``` mermaid
flowchart TD
    A[Confirmed grievance event] --> B[Load current case and policy]
    B --> C[Classification]
    C --> D[Retrieval]
    D --> E[Duplicate candidates]
    E --> F[Verification]
    F --> G[Risk and SLA assessment]
    G --> H[Policy evaluation]
    H --> I{Deterministic supervisor}
    I -->|Missing details| J[Citizen clarification]
    I -->|Human gate| K[Human review interrupt]
    I -->|Eligible| L[Decision proposal]
    L --> M[Assignment recommendation]
    M --> N[Authorized execution]
    N --> O[Follow-up]
    K -->|Approved| L
    K -->|Needs information| J
    K -->|Rejected| P[Record decision and stop/redirect]
    O --> Q[Persist result and trace]
```

## 5. Shared graph state

Use a typed Pydantic/TypedDict state contract. Suggested fields: -
`workflow_id`, `trace_id`, `correlation_id` - `grievance_id`,
`aggregate_version` - `actor_context` (service identity; no raw
credentials) - `language` - `category_snapshot` and `policy_version` -
`classification_result` - `retrieval_references` -
`duplicate_candidates` - `verification_result` - `risk_assessment` -
`policy_decision` - `decision_proposal` - `human_review_result` -
`assignment_proposal` - `action_result` - `missing_information` -
`errors` and `retry_metadata` - `schema_version`

Do not keep unnecessary PII in graph state. Prefer IDs and short-lived
references. Large files stay in object storage.

## 6. Node contract

Every node follows the same pattern: 1. Validate input schema and
required state. 2. Read through an application-service interface. 3.
Perform one bounded operation. 4. Return a typed result plus provenance
and timing. 5. Never mutate business records directly. 6. Classify
failures as retryable, non-retryable, policy-blocked, or human-required.
7. Emit sanitized telemetry.

Example result envelope:

``` json
{
  "status": "completed",
  "result_schema_version": "1",
  "confidence": 0.82,
  "evidence_refs": ["historical-case-id"],
  "rationale_summary": "Several similar historical reports were found.",
  "warnings": ["Historical records are synthetic and not proof of current conditions."]
}
```

## 7. Supervisor routing rules

Routing must be code-driven: - If required intake data is missing:
clarification node. - If category is sensitive or identity-hiding: human
review. - If `auto_resolution_allowed=false`: never route to automatic
closure. - If policy evaluation fails: block protected action and route
to safe hold/manual review. - If model confidence is below configured
threshold: human review or clarification. - If evidence conflicts: human
review. - If duplicate candidates exist: create candidate records; do
not merge. - If assignment constraints fail: unassigned queue and
administrator review. - If a tool result is uncertain: reconciliation
workflow, not blind retry.

Thresholds must be configuration/version controlled and evaluated on
representative validation data; do not invent a universal confidence
threshold.

## 8. Tool design and allowlist

Tools should be narrow domain commands, e.g.: -
`get_grievance_summary(grievance_id)` -
`search_historical_cases(query, filters)` -
`create_duplicate_candidate(pair, evidence)` -
`evaluate_policy(grievance_id, proposed_action)` -
`create_review_task(grievance_id, reason)` -
`propose_assignment(grievance_id, constraints)` -
`create_work_order(approved_command)` -
`send_notification(notification_command)`

A tool must: - Validate caller service identity. - Validate schema and
resource authorization. - Enforce policy/state and idempotency. - Return
typed success/failure. - Write audit/outbox records where applicable. -
Never accept arbitrary SQL, shell commands, or arbitrary URLs.

## 9. Human-in-the-loop design

Use interrupt/resume for: - Sensitive and identity-hiding cases. - Low
confidence or contradictory evidence. - Protected work-order creation
where approval is required. - Reopening disputes. - Policy exceptions,
if the product later supports them.

Review package contains: concise case summary, evidence IDs, source
freshness, supporting and contradictory signals, policy version/outcome,
missing data, model confidence, recommended actions, and impact. It
excludes hidden chain-of-thought.

Resume must validate that: - The reviewer is still authorized. - The
case version has not changed. - The policy version remains valid or has
been re-evaluated. - The review task is still open. - The decision is
idempotent.

## 10. Checkpointing and recovery

Checkpoint at business-safe boundaries, not after every trivial token: -
Intake enrichment started. - Each assessment completed. - Human review
requested. - Assignment plan prepared. - Protected action result
persisted. - Workflow completed.

Persist checkpoint schema version and workflow definition version. On
resume, migrate compatible state or route to manual recovery. Never
replay uncertain side effects without reconciliation.

## 11. Failure taxonomy

  -----------------------------------------------------------------------
  Failure                             Handling
  ----------------------------------- -----------------------------------
  Model timeout/rate limit            Bounded retry, fallback/manual
                                      review

  Invalid structured output           One constrained repair attempt;
                                      then fail safe

  Retrieval unavailable               Mark evidence unavailable; do not
                                      fabricate references

  Policy unavailable                  Block protected actions

  Tool permission denied              Stop and audit security event

  Stale case version                  Reload and recompute

  Human review timeout                Keep task open, escalate queue; do
                                      not auto-approve

  External action uncertain           Reconcile before retry

  Checkpoint incompatible             Manual recovery path
  -----------------------------------------------------------------------

## 12. Evaluation and observability

Measure per-node: - Success/failure and retry rate. - Latency and token
usage. - Structured-output validation rate. - Classification quality on
labeled test set. - Retrieval recall@k and relevance. - Duplicate
precision/recall on reviewed pairs. - Human override rate. -
Policy-block correctness. - Tool authorization failures. - Workflow
completion and recovery rate.

Langfuse traces show sanitized graph topology, node timings, tool names,
evidence IDs, structured outputs, policy results, and action outcomes.
Never publish private chain-of-thought or PII.

## 13. Testing

-   Unit tests per node with deterministic fixtures.
-   Graph path tests for every branch.
-   Policy override tests.
-   Human interrupt/resume tests.
-   Checkpoint migration tests.
-   Tool authorization and idempotency tests.
-   Failure injection for provider outage, worker crash, and uncertain
    action.
-   Evaluation datasets for classification, retrieval, duplicate
    detection, and Marathi/Hindi/English intake.

## 14. Definition of done

-   [ ] Each node has typed input/output contracts.
-   [ ] Supervisor routing is deterministic and reviewed.
-   [ ] No agent has direct database or unrestricted tool access.
-   [ ] Human interrupt/resume validates permissions and versions.
-   [ ] Protected actions are policy-gated.
-   [ ] Checkpoint and recovery semantics are tested.
-   [ ] Langfuse traces are sanitized.
-   [ ] Evaluation harness exists before tuning thresholds.

## 15. Next artifact

**AI/ML, RAG, Knowledge Graph and Predictive Intelligence Design.**
