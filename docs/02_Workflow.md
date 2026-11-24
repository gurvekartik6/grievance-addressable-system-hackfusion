# JanSahayak AI --- User Journeys and Real-World Scenario Design

**Project:** HackFusion 4.0\
**Artifact:** Product and workflow design\
**Version:** 1.0\
**Status:** Design baseline --- validate before implementation

## 1. Purpose

This document translates the JanSahayak AI product feature specification
into user journeys and executable business workflows. It describes how
citizens and public-service personnel interact with the platform, how
the agentic workflow is controlled, and how the system behaves under
normal, exceptional, and failure conditions.

This artifact bridges the product feature specification and the
domain/data model. It is not a database schema and does not authorize
real-world government integrations.

## 2. Product operating principles

1.  **Citizen confirmation:** AI-extracted complaint details remain a
    draft until the citizen confirms them.
2.  **Preserve the complaint:** A successfully registered grievance is
    not lost because an LLM, retrieval service, analytics worker, or
    notification provider is unavailable.
3.  **Policy over prediction:** Deterministic, versioned policy rules
    override model recommendations.
4.  **Human review where required:** Sensitive and identity-hiding
    categories, low-confidence decisions, contradictory evidence, and
    protected actions require authorized human review.
5.  **No silent merging:** Similar complaints remain separate records.
    The system may create duplicate or related-issue candidates for
    review.
6.  **Evidence and provenance:** Recommendations identify evidence,
    source, freshness, uncertainty, and policy version.
7.  **Least privilege:** Each role sees only information authorized for
    its role and jurisdiction.
8.  **Auditable execution:** Protected actions record initiator, policy
    decision, approval, result, and correlation identifiers.
9.  **Graceful degradation:** Optional AI failures do not compromise
    core grievance registration.
10. **No unsupported claims:** Historical synthetic records are not
    proof of current incidents, official service coverage, actual
    department performance, or causal relationships.

## 3. Actors and responsibilities

  -----------------------------------------------------------------------
  Actor                   Responsibilities        Restrictions
  ----------------------- ----------------------- -----------------------
  Citizen                 Submit grievance,       Access only own cases
                          provide evidence,       and explicitly shared
                          confirm details, track  information
                          status, dispute         
                          resolution              

  Intake / Conversation   Understand text/voice,  Cannot submit without
  Agent                   collect details, ask    confirmation or make
                          clarifying questions,   policy decisions
                          prepare draft           

  AI workflow services    Classify, retrieve      Cannot bypass
                          evidence, detect        deterministic policy or
                          candidates, assess      perform protected
                          risk, prepare           actions independently
                          recommendations         

  Reviewing officer       Review sensitive,       Must have appropriate
                          uncertain, conflicting, jurisdiction and
                          or gated cases          permissions

  Assigned officer        Investigate assigned    Cannot access unrelated
                          work, attach evidence,  restricted cases or
                          record outcomes         rewrite audit history

  Department              Manage departmental     Limited to authorized
  administrator           queue, assignments,     department scope
                          workload, and           
                          coordination            

  District administrator  View authorized         No unrestricted access
                          district summaries and  to sensitive
                          escalations             complainant identity

  Policy administrator    Maintain approved,      Changes require
                          versioned policy and    controlled
                          category configuration  authorization and audit

  System operator         Monitor services,       Operational access does
                          queues, retries, and    not automatically grant
                          health                  complaint-content
                                                  access

  External provider (mock Simulated notification  No real government
  in demo)                or integration response department or
                                                  placeholder contact is
                                                  called
  -----------------------------------------------------------------------

## 4. Role-based user journeys

### 4.1 Citizen journey

**Goal:** Submit a clear complaint, receive acknowledgement, follow
progress, and challenge an unsatisfactory resolution.

1.  Open the citizen portal and choose Marathi, Hindi, or English.
2.  Enter a complaint by text or voice.
3.  If voice is used, the system transcribes it and displays the
    recognized text.
4.  Extract proposed category, description, locality, relevant date, and
    optional evidence references.
5.  Ask only for material missing information. Never invent a locality,
    date, asset, or identity.
6.  Show the complete draft and allow corrections.
7.  Obtain explicit citizen confirmation.
8.  Validate the confirmed request on the server.
9.  Create the grievance and initial status-history entry
    transactionally.
10. Write an outbox event in the same transaction.
11. Return the grievance reference and acknowledgement.
12. Allow status tracking and clarification responses.
13. When marked resolved, allow the citizen to confirm satisfaction or
    dispute the resolution.
14. Record a dispute and route it through authorized review/reopening.

**Alternate paths** - Citizen abandons draft: no grievance is created. -
Voice transcription is uncertain: show transcript and ask for
correction. - Evidence upload fails: retain draft and allow retry; do
not claim evidence was attached. - AI service is unavailable: offer a
manual form or save draft; do not block confirmed registration solely
because enrichment is down. - Sensitive category is identified: explain
that additional review may be required without exposing restricted
routing details.

### 4.2 Reviewing officer journey

1.  Sign in through the approved identity provider.
2.  Open the authorized review queue.
3.  Filter by priority, category, SLA risk, age, or review reason.
4.  Inspect permitted complaint details and evidence.
5.  Review AI summary, classification, confidence, related-case
    candidates, and evidence references.
6.  Inspect supporting and contradictory evidence.
7.  Review deterministic policy outcome and exact policy version.
8.  Choose an allowed action: approve, correct, request clarification,
    reject recommendation, escalate, or route for specialist review.
9.  Enter a reason where required.
10. Confirm the action.
11. Backend revalidates authorization, state, policy, and record version
    before commit.
12. Record the decision and update the workflow.

**Alternate paths** - Insufficient evidence: request clarification or
mark assessment inconclusive. - AI conflicts with policy: policy
prevails; show the conflict. - Concurrent update: show version conflict
and refresh; do not overwrite newer update. - Missing permission: deny
and record a security event. - Audit persistence failure for a protected
transaction: roll back the protected state change.

### 4.3 Assigned officer journey

1.  Open the officer work queue.
2.  Review assigned grievances and work orders.
3.  Inspect case summary, priority, SLA due date, and permitted
    evidence.
4.  Acknowledge assignment if required.
5.  Record investigation notes and actions.
6.  Attach supporting evidence or completion report.
7.  Request a dependency or escalation if another department is needed.
8.  Submit a proposed outcome.
9.  Workflow validates mandatory steps and approvals.
10. Case moves to the next authorized state.

An officer cannot mark a cross-department case complete while mandatory
dependencies remain open. Prior status history cannot be deleted or
rewritten.

### 4.4 Department administrator journey

1.  Open department dashboard.
2.  Review incoming, unassigned, overdue, and at-risk work.
3.  Inspect workload recommendations and constraints.
4.  Assign or reassign work within jurisdiction and officer capability.
5.  Review dependency requests from other departments.
6.  Accept, decline with reason, or request clarification.
7.  Monitor stage duration, repeated transfers, and bottleneck
    indicators.
8.  Escalate cases approaching or breaching SLA.
9.  Review completion evidence and unresolved work.

Assignment recommendations are advisory. Authorization, jurisdiction,
availability, required skills, and capacity are deterministic
constraints.

### 4.5 District administrator journey

1.  Open district operations dashboard.
2.  View aggregated trends, category distribution, SLA performance, and
    department workload.
3.  Inspect locality clusters only at an approved privacy-preserving
    level.
4.  Review anomaly alerts with sample sizes, baselines, and limitations.
5.  Open an evidence package for a cluster or bottleneck.
6.  Request investigation or cross-department coordination.
7.  Compare staffing or workload scenarios in the what-if simulator.
8.  Review assumptions and estimated impact.
9.  Approve only actions permitted by the administrator's role.
10. Track resulting work and outcomes.

Dashboards must not expose citizen names, phone numbers, exact
addresses, or sensitive case details. An anomaly alert indicates unusual
reporting, not a verified incident. Simulations do not change live
staffing, budget, or assignments. Cost estimates are unavailable when
approved cost rates are missing.

## 5. End-to-end business workflows

### 5.1 Workflow A --- Citizen intake and registration

**Trigger:** Citizen starts a new grievance.

**Preconditions:** Portal is available; language is selected; current
category configuration is available.

**Main flow** 1. Capture text or voice input. 2. For voice, run
speech-to-text and retain transcript metadata. 3. Extract structured
draft fields. 4. Validate required fields and detect missing or
ambiguous information. 5. Ask targeted clarification questions. 6. Show
complete draft, category, and evidence list. 7. Obtain explicit citizen
confirmation. 8. Validate confirmed request server-side. 9. Create
grievance and initial status-history entry in one transaction. 10. Write
outbox event in the same transaction. 11. Return grievance reference and
acknowledgement. 12. Process AI enrichment asynchronously.

**Failure handling** - Transcription failure: offer retry or manual text
entry. - AI extraction failure: fall back to manual draft. - Database
failure before commit: do not claim registration. - Notification failure
after commit: keep grievance registered and retry notification
independently. - Duplicate request retry: use idempotency key.

``` mermaid
sequenceDiagram
    actor Citizen
    participant UI as Citizen Portal
    participant API as Grievance API
    participant DB as PostgreSQL
    participant Outbox as Outbox Worker
    participant AI as AI Workflow
    Citizen->>UI: Submit and confirm draft
    UI->>API: Confirmed grievance + idempotency key
    API->>DB: Validate and create grievance
    API->>DB: Add status history + outbox event
    DB-->>API: Commit
    API-->>UI: Acknowledgement + grievance reference
    UI-->>Citizen: Show tracking reference
    Outbox->>DB: Read pending event
    Outbox->>AI: Start enrichment workflow
    AI-->>DB: Persist assessments and evidence references
```

**Acceptance criteria** - No grievance before citizen confirmation. -
Successful registration returns a stable reference. - Repeating an
idempotent request does not create a duplicate. - AI enrichment failure
does not undo a committed grievance. - Every status transition is
recorded.

### 5.2 Workflow B --- Classification, retrieval, risk, and policy

**Trigger:** A grievance is committed and its enrichment event is
consumed.

1.  Load grievance and current version.
2.  Load applicable category master and policy version.
3.  Run classification and produce typed category/subcategory
    candidates.
4.  Retrieve similar historical cases and retain source IDs.
5.  Detect duplicate/related-issue candidates.
6.  Calculate deterministic SLA dates and risk indicators.
7.  Run deterministic policy evaluation using category master fields.
8.  Build structured evidence package with supporting/contradictory
    evidence, freshness, confidence, and missing information.
9.  Determine next allowed workflow route.
10. Persist outputs with model/version, timestamps, and trace
    identifiers.

**Routing rules** - Sensitive or identity-hiding category: mandatory
human review. - `auto_resolution_allowed = false`: no automatic
closure. - Low confidence or conflicting evidence: human review or
clarification. - Missing required fields: clarification workflow. -
Policy service unavailable: fail closed for protected actions. -
Historical cases are evidence only and never override current category
policy.

``` mermaid
flowchart TD
    A[Committed grievance] --> B[Load category master and policy version]
    B --> C[Classification]
    C --> D[Historical retrieval]
    D --> E[Duplicate and related-case candidates]
    E --> F[Deterministic SLA and risk calculation]
    F --> G[Deterministic policy evaluation]
    G --> H[Build evidence package]
    H --> I{Policy and confidence gates}
    I -->|Human review required| J[Review queue]
    I -->|Clarification required| K[Citizen clarification]
    I -->|Allowed next step| L[Decision and assignment recommendation]
    G -->|Policy unavailable| M[Protected action blocked]
```

**Acceptance criteria** - Category master policy is authoritative. -
Recommendations record evidence and model/version metadata. - Historical
records do not authorize automatic closure. - Policy gates are enforced
outside the LLM. - Unavailable policy dependency blocks protected
actions.

### 5.3 Workflow C --- Human review

1.  Create review task with reason code and required reviewer
    permission.
2.  Expose task to authorized queue.
3.  Reviewer inspects case and evidence package.
4.  Reviewer checks source evidence and policy outcome.
5.  Reviewer selects allowed action and supplies reason.
6.  Backend revalidates authorization, state, policy version, and record
    version.
7.  Commit decision, state transition, and audit record transactionally.
8.  Publish follow-up work through outbox.
9.  Preserve both AI recommendation and human decision.

**Acceptance criteria:** Only authorized reviewers decide gated cases;
decisions are attributable; stale versions cannot overwrite newer
decisions; human decisions do not erase prior assessments.

### 5.4 Workflow D --- Duplicate and related-issue candidate review

1.  Compare complaint text semantically.
2.  Compare broad locality and time window where available and
    permitted.
3.  Produce candidate score and feature-level explanation.
4.  Store candidate relationship between existing grievance IDs.
5.  Display both records separately to authorized reviewer.
6.  Reviewer labels relationship: duplicate candidate, related issue,
    not related, or needs more evidence.
7.  Preserve both original grievances and histories.
8.  If approved, create a non-destructive group/relationship record; do
    not merge grievances.

**Acceptance criteria:** No automatic rejection or merge; candidate
generation is distinct from human confirmation; both IDs and histories
remain intact; restricted details remain protected.

### 5.5 Workflow E --- Cross-department coordination

1.  Decision workflow proposes lead and supporting departments.
2.  Validate jurisdiction and category-to-department routing.
3.  Obtain authorized confirmation where required.
4.  Create lead and supporting work orders.
5.  Record dependencies between work orders.
6.  Assign each work order to authorized department queue.
7.  Departments update tasks and attach evidence.
8.  Dependency service evaluates completion prerequisites.
9.  When mandatory dependencies complete, move case to next eligible
    state.
10. If dependency is delayed, raise escalation and recalculate risk.

``` mermaid
sequenceDiagram
    participant Decision as Decision Workflow
    participant Policy as Policy Service
    participant Coord as Coordination Service
    participant Lead as Lead Department
    participant Support as Supporting Department
    participant Audit as Audit Service
    Decision->>Policy: Validate coordination proposal
    Policy-->>Decision: Allowed actions and constraints
    Decision->>Coord: Create coordination plan
    Coord->>Lead: Create lead work order
    Coord->>Support: Create dependent work order
    Coord->>Audit: Record plan and actor
    Support-->>Coord: Submit completion evidence
    Coord->>Coord: Evaluate dependencies
    Coord-->>Lead: Notify dependency satisfied
    Lead-->>Coord: Submit lead task outcome
    Coord->>Coord: Check mandatory tasks
```

**Acceptance criteria:** Lead ownership is explicit; dependencies are
persisted and evaluated; mandatory dependencies block completion; each
department sees only authorized work; notification failure does not lose
work orders.

### 5.6 Workflow F --- SLA monitoring and escalation

1.  Calculate due date using submission time and configured category SLA
    days.
2.  Apply pause/exclusion rules only when explicitly defined by approved
    policy.
3.  Evaluate approaching or breached status using deterministic
    thresholds.
4.  Create escalation event when configured threshold is crossed.
5.  Notify authorized queue through independently retryable notification
    workflow.
6.  Record escalation, notification attempts, and outcomes.
7.  Re-evaluate after status or policy changes.

**Acceptance criteria:** SLA calculation is deterministic; values and
policy versions are traceable; notification failure does not alter SLA
state; no pause rule is invented.

### 5.7 Workflow G --- Dispute and authorized reopening

1.  Verify citizen authorization for grievance.
2.  Capture dispute reason and optional evidence.
3.  Create dispute linked to original grievance.
4.  Preserve prior resolution and status history.
5.  Route dispute to authorized reviewer.
6.  Reviewer assesses dispute and evidence.
7.  If reopening is approved, execute validated state transition.
8.  Otherwise record reason and communicate outcome.
9.  Continue follow-up and audit tracking.

**Acceptance criteria:** Dispute is a separately preserved record/event;
prior resolution is not deleted; reopening requires authorization;
similarity alone cannot reopen a case.

### 5.8 Workflow H --- Recovery after failure

1.  Detect stalled task using heartbeat, timeout, or queue-age
    monitoring.
2.  Load last durable checkpoint and workflow version.
3.  Inspect action records and idempotency keys.
4.  If action is known not to have occurred, retry within retry budget.
5.  If action may have occurred, reconcile before retrying.
6.  If safely repeatable, retry with same idempotency key.
7.  If retries are exhausted, move to dead-letter/manual recovery queue.
8.  Record recovery attempt, reason, and outcome.

**Acceptance criteria:** Worker restart does not lose state; retries do
not duplicate side effects; uncertain outcomes are reconciled; exhausted
workflows remain visible.

## 6. Scenario catalogue and expected behavior

  ------------------------------------------------------------------------------
  ID                Scenario          Expected behavior        Guardrail
  ----------------- ----------------- ------------------------ -----------------
  SC-01             Marathi voice     Transcribe, extract      No submission
                    complaint         draft, show, confirm,    without
                                      register                 confirmation

  SC-02             Missing locality  Ask clarification        Never invent
                                                               locality

  SC-03             Sensitive         Restrict access and      No AI
                    complaint         route to human review    auto-closure

  SC-04             Similar           Create candidate         Preserve both
                    complaints        relationship             records

  SC-05             Locality cluster  Show cluster with        Not a verified
                                      provenance and sample    incident
                                      size                     

  SC-06             Weak root-cause   Return inconclusive      No causal claim
                    evidence          assessment               

  SC-07             Unusual complaint Generate qualified       Baseline and
                    increase          anomaly alert            minimum sample
                                                               required

  SC-08             Infrastructure    State forecast           No fabricated
                    data unavailable  unavailable              forecast

  SC-09             Staffing          Compare isolated what-if No live
                    simulation        scenarios                assignment
                                                               changes

  SC-10             Cost rates        Mark estimate            No invented rates
                    missing           incomplete/unavailable   

  SC-11             Multiple          Create lead/support work Explicit
                    departments       orders and dependencies  ownership

  SC-12             Supporting        Flag dependency and      Do not complete
                    department        escalate                 case
                    delayed                                    

  SC-13             Resolved issue    Create recurrence        Similarity is not
                    appears again     candidate                proof of failed
                                                               repair

  SC-14             Assignment delay  Surface queue/stage      No unsupported
                                      bottleneck               misconduct claim

  SC-15             Image             Preserve AI and officer  AI observation
                    interpretation    interpretations          remains
                    disputed                                   unverified

  SC-16             Citizen disputes  Create dispute and route Reopening
                    resolution        for review               requires
                                                               authorization

  SC-17             LLM unavailable   Preserve grievance and   Registration
                                      queue enrichment         remains available

  SC-18             Worker crash      Resume from checkpoint   Idempotent side
                                      and reconcile            effects

  SC-19             Concurrent        Reject stale write and   Optimistic
                    updates           request refresh          concurrency

  SC-20             Unauthorized      Deny and record security Scoped
                    access            event                    authorization

  SC-21             Notification      Retry independently      Do not roll back
                    failure                                    grievance

  SC-22             Audit persistence Roll back protected      No unaudited
                    failure           transaction              protected action

  SC-23             Agent contradicts Enforce deterministic    Policy wins
                    policy            policy                   

  SC-24             Uncertain         Reconcile before retry   No blind
                    external result                            duplicate action
  ------------------------------------------------------------------------------

## 7. State models

These are conceptual state models. Exact enum names and permitted
transitions must be finalized in the domain model. Every transition
needs a source state, target state, actor permission, policy condition,
required fields, and audit event.

### 7.1 Grievance lifecycle

``` mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> AwaitingCitizenConfirmation
    AwaitingCitizenConfirmation --> Draft: Citizen edits
    AwaitingCitizenConfirmation --> Submitted: Citizen confirms
    Draft --> Abandoned: Citizen abandons
    Submitted --> EnrichmentPending
    EnrichmentPending --> Triage
    EnrichmentPending --> EnrichmentDelayed: AI unavailable
    EnrichmentDelayed --> Triage: Enrichment resumes
    Triage --> AwaitingClarification
    AwaitingClarification --> Triage: Citizen responds
    Triage --> HumanReview
    HumanReview --> Assigned: Approved for assignment
    HumanReview --> AwaitingClarification: More information needed
    Assigned --> InProgress
    InProgress --> AwaitingDependency
    AwaitingDependency --> InProgress: Dependency satisfied
    InProgress --> ResolutionProposed
    ResolutionProposed --> Resolved: Authorized resolution
    Resolved --> Disputed: Citizen disputes
    Disputed --> HumanReview
    HumanReview --> Reopened: Reopening approved
    Reopened --> Assigned
    Resolved --> Closed: Closure criteria satisfied
```

### 7.2 Work-order lifecycle

``` mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> AwaitingApproval
    Proposed --> Created: Approval not required
    AwaitingApproval --> Created: Approved
    AwaitingApproval --> Cancelled: Rejected with reason
    Created --> Assigned
    Assigned --> Accepted
    Accepted --> InProgress
    InProgress --> Blocked: Dependency or issue
    Blocked --> InProgress: Blocker resolved
    InProgress --> CompletionSubmitted
    CompletionSubmitted --> Completed: Evidence and checks accepted
    CompletionSubmitted --> InProgress: More work required
    Created --> Cancelled: Authorized cancellation
```

### 7.3 Workflow execution lifecycle

``` mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running
    Running --> WaitingForHuman
    Running --> WaitingForDependency
    Running --> Succeeded
    Running --> RetryScheduled: Retryable failure
    RetryScheduled --> Running
    Running --> Failed: Non-retryable failure
    Running --> ReconciliationRequired: Side effect uncertain
    ReconciliationRequired --> Running: Safe to resume
    ReconciliationRequired --> ManualRecovery
    RetryScheduled --> DeadLetter: Retry budget exhausted
    Failed --> ManualRecovery
    WaitingForHuman --> Running: Authorized decision received
    WaitingForDependency --> Running: Dependency satisfied
```

## 8. Permissions and approval matrix

  ----------------------------------------------------------------------------------------
  Action                Citizen       Assigned     Reviewer     Department  District admin
                                       officer                       admin 
  ---------------- ------------ -------------- ------------ -------------- ---------------
  Create own                Yes             No           No             No              No
  grievance                                                                

  View own                  Yes             No           No             No              No
  grievance                                                                

  View assigned              No            Yes  If assigned         Within   If explicitly
  case                                               review     department      authorized
                                                                     scope 

  View sensitive      Own case,        Only if           If        Only if         Only if
  case                  limited   specifically   authorized   specifically    specifically
                         fields     authorized                  authorized      authorized

  Confirm own AI            Yes             No           No             No              No
  draft                                                                    

  Approve gated              No             No           If      Only with       Only with
  recommendation                                 authorized       reviewer        reviewer
                                                                permission      permission

  Assign work                No             No           If   Within scope          Within
                                                 separately                delegated scope
                                                 authorized                

  Approve                    No             No           If        Only if Only if granted
  reopening                                      authorized        granted 

  View aggregated      Own-case        Limited   Authorized     Department  District scope
  metrics                status                       scope          scope 

  Change policy              No             No           No     No, unless    Only through
                                                                designated    policy-admin
                                                                             authorization
  ----------------------------------------------------------------------------------------

This is a starting matrix. Implement explicit capabilities and scopes,
not only broad role-name checks. Apply role-based and attribute-based
controls where appropriate.

## 9. Data touched by each workflow

  -----------------------------------------------------------------------
  Workflow                            Main records / concepts
  ----------------------------------- -----------------------------------
  Citizen intake                      User identity reference, draft,
                                      grievance, evidence metadata,
                                      status history, idempotency record,
                                      outbox event

  AI enrichment                       Agent run, model/version,
                                      classification, retrieval
                                      references, duplicate candidates,
                                      risk assessment, policy decision,
                                      evidence package

  Human review                        Review task, reviewer decision,
                                      reason, grievance version, audit
                                      event

  Duplicate review                    Candidate pair, relationship
                                      decision, reviewer, evidence
                                      references

  Coordination                        Coordination plan, work orders,
                                      dependency edges, assignments,
                                      audit events

  SLA                                 Category SLA configuration, due
                                      date, SLA evaluation, escalation,
                                      notification event

  Dispute/reopening                   Dispute, evidence, review task,
                                      state transition, audit event

  Recovery                            Workflow instance, checkpoint, task
                                      attempt, idempotency key,
                                      reconciliation result, dead-letter
                                      item
  -----------------------------------------------------------------------

**Data design rules** - Keep imported synthetic reference data separate
from operational grievance records. - Preserve original source
identifiers and provenance. - Historical synthetic grievances are an
evidence corpus, not current operational cases. - Store evidence files
privately; keep metadata and access rules in the database. - Avoid
duplicating sensitive PII into agent traces and analytics events. - Use
append-only records for audit and status history. - Use explicit version
fields for mutable aggregates such as grievances and work orders.

## 10. Failure behavior and user-facing messages

  -----------------------------------------------------------------------
  Failure                 System behavior         User-facing behavior
  ----------------------- ----------------------- -----------------------
  Speech-to-text          Offer retry or manual   "Voice transcription is
  unavailable             text entry              temporarily
                                                  unavailable. You can
                                                  type your complaint."

  LLM unavailable         Queue enrichment;       "Your grievance is
                          preserve confirmed      registered. Some
                          grievance               analysis is delayed."

  Retrieval unavailable   Continue only with      Never imply historical
                          capabilities not        evidence was retrieved
                          requiring retrieval;    
                          mark evidence           
                          unavailable             

  Policy service          Block protected         "This action needs
  unavailable             actions; retain case    review and cannot be
                          safely                  completed right now."

  Database unavailable    Do not claim success    "We could not register
  before commit                                   your grievance. Please
                                                  retry."

  Notification provider   Retry notification      Show tracking reference
  unavailable             independently           if registration
                                                  succeeded

  Worker crash            Resume from durable     No duplicate citizen
                          checkpoint              submission

  Concurrent update       Reject stale write      "This case was updated
                                                  by another user.
                                                  Refresh to review the
                                                  latest version."

  Audit persistence       Roll back protected     Safe failure; no
  failure                 transaction             partial protected
                                                  action

  External action result  Reconcile before retry  Show pending status
  unknown                                         rather than claiming
                                                  success
  -----------------------------------------------------------------------

## 11. Observability and audit requirements

Every workflow should carry: - `workflow_id` - `trace_id` -
`correlation_id` - `grievance_id` where applicable - `actor_id` or
service identity - `tenant_id` or jurisdiction scope where applicable -
workflow and task version - timestamps and duration - agent/service name
and version - model/provider/version when an LLM is used - tool/action
identifier and sanitized input/output - confidence and evidence
references where relevant - policy decision and policy version -
approval identity and decision reason - result, retry count, and failure
classification

**Privacy requirements** - Never log private chain-of-thought. - Never
publish raw complaint text, citizen identifiers, phone numbers, exact
addresses, audio, or private evidence in public traces. - Public
judge-facing traces use synthetic or sanitized data. - Trace access is
permission-controlled and logged. - Define retention and deletion
behavior before production deployment.

## 12. Journey-level non-functional requirements

  -----------------------------------------------------------------------
  Area                                Requirement
  ----------------------------------- -----------------------------------
  Reliability                         Registration and state changes are
                                      transactionally reliable

  Idempotency                         Retries do not create duplicate
                                      grievances or protected side
                                      effects

  Concurrency                         Stale updates are detected and
                                      rejected

  Security                            Every API and workflow action
                                      enforces server-side authorization

  Privacy                             Sensitive fields are minimized,
                                      masked, and scoped

  Accessibility                       Citizen intake supports clear
                                      language, mobile layouts, and
                                      keyboard-accessible controls

  Localization                        Marathi, Hindi, and English content
                                      is explicit and reviewed; machine
                                      translation is not assumed correct

  Observability                       Each asynchronous workflow is
                                      traceable end-to-end

  Performance                         Long-running AI work does not block
                                      registration response

  Recoverability                      Workers resume safely and expose
                                      unrecoverable work for manual
                                      intervention

  Explainability                      Show evidence-based rationale and
                                      uncertainty, not private model
                                      reasoning
  -----------------------------------------------------------------------

## 13. Synthetic-data limitations and validation

The provided synthetic dataset contains historical grievance examples,
category master entries, and a department directory. It can support
local workflow demonstrations, retrieval experiments, category routing,
and controlled test scenarios.

It does **not**, by itself, establish: - Actual public-service incidents
or prevalence. - Verified locality-level service gaps. - Causal root
causes. - Real infrastructure condition or maintenance history. - Real
department staffing, officer availability, or budget rates. - Official
SLA compliance or actual department performance. - Validated predictive
accuracy in a live district.

For capabilities requiring additional evidence, show "insufficient data"
or "forecast unavailable" rather than fabricate a result.