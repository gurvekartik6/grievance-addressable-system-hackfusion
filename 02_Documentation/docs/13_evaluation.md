# JanSahayak AI --- Hackathon Demo Plan, Evaluation Mapping and Presentation Guide

**Version:** 1.0 · **Status:** Proposed demo and submission plan

## 1. Demo objective

Demonstrate that JanSahayak AI is more than a grievance chatbot: it is a
controlled public-service operations workflow that turns a
citizen-confirmed complaint into evidence-backed triage, human review
where required, authorized work coordination, and accountable follow-up.

All demo data must be synthetic. No placeholder email, webhook,
department endpoint, or real government contact may be called.

## 2. Recommended 3-scenario demo

### Scenario A --- Routine complaint

1.  Citizen selects Marathi.
2.  Records or enters a complaint.
3.  System transcribes/extracts fields and asks for missing locality.
4.  Citizen corrects and confirms draft.
5.  Grievance registers and returns tracking reference.
6.  Async workflow classifies and retrieves historical examples.
7.  Policy service confirms permitted next step.
8.  Officer sees evidence package and assignment recommendation.
9.  Work order is created through authorized backend action.
10. Citizen sees status update.

Emphasize: citizen confirmation, asynchronous enrichment, evidence
provenance, deterministic policy, audit.

### Scenario B --- Sensitive complaint

1.  Submit synthetic sensitive-category complaint.
2.  Show category master flags.
3.  AI may summarize/classify but cannot close or bypass review.
4.  Policy service blocks automatic resolution.
5.  Review task is created for authorized reviewer.
6.  Reviewer inspects sanitized evidence and makes decision.
7.  Audit records policy version and reviewer action.

Emphasize: responsible AI, privacy, human oversight.

### Scenario C --- Related cluster and coordination

1.  Show multiple synthetic grievances from a broad locality/time
    window.
2.  Duplicate service creates candidate relationships; records remain
    separate.
3.  Graph shows suggested vs confirmed relationships.
4.  Root-cause panel presents hypotheses and contradictory/missing
    evidence.
5.  District admin requests cross-department plan.
6.  Lead/support work orders and dependency are created.
7.  One delayed dependency triggers escalation.
8.  Case cannot be marked complete until mandatory work is done.

Emphasize: intelligence beyond chatbot, non-destructive grouping,
coordination, reliability.

## 3. Demo sequence (suggested 4 minutes)

  Time         Segment
  ------------ --------------------------------------------------------
  0:00--0:25   Problem and product positioning
  0:25--1:15   Citizen Marathi intake and confirmation
  1:15--2:00   Agent workflow, retrieval, policy and trace
  2:00--2:40   Sensitive case and human review
  2:40--3:30   Duplicate candidates and cross-department coordination
  3:30--4:00   Reliability, audit, impact and closing

Adapt timing to the event's actual presentation limit.

## 4. Evaluation mapping

The HackFusion scoring dimensions recorded in the project brief are:

  -----------------------------------------------------------------------------------
  Dimension                                            Weight Evidence to show
  ------------------------------ ---------------------------- -----------------------
  Problem understanding                                   20% Citizen and officer
                                                              journeys; district
                                                              operations problem

  Technical/agentic                                       20% LangGraph workflow,
  implementation                                              typed nodes, tools,
                                                              checkpoints, policy
                                                              gates

  Innovation                                              15% Grievance graph,
                                                              root-cause evidence,
                                                              anomaly alerts,
                                                              simulation

  Feasibility                                             15% Phased modular
                                                              architecture,
                                                              synthetic-data
                                                              constraints, human
                                                              workflows

  Security/privacy/responsible                            10% Sensitive-case gate,
  AI                                                          RBAC/ABAC, sanitized
                                                              traces, no auto-closure

  Accessibility                                           10% Marathi/Hindi/English
                                                              and accessible intake

  Observability/demo                                      10% Public sanitized trace,
                                                              workflow visualization,
                                                              repeatable demo
  -----------------------------------------------------------------------------------

Verify final weights and deliverables against the current official event
instructions before submission.

## 5. Observability demonstration

Show one public, sanitized Langfuse trace: - Workflow start and
correlation IDs. - Graph node handoffs. - Retrieval source IDs. -
Structured classification output. - Policy outcome and version. - Human
review interrupt/resume. - Tool/action result. - Timestamps and
duration.

Do not show private chain-of-thought, raw complaint text, phone numbers,
exact addresses, audio, secrets, or private evidence. Use synthetic IDs
and safe summaries.

## 6. Demo dataset preparation

-   Import provided CSVs as separate source tables.
-   Validate source keys and joins.
-   Preserve source IDs.
-   Select a few synthetic cases for each scenario.
-   Create clearly labeled test users and role scopes.
-   Ensure sensitive-category fixture reflects master flags.
-   Create repeatable seed script.
-   Avoid editing source CSV values without recording transformation.

## 7. Demo reliability checklist

-   Pre-warm model/provider connections where permitted.
-   Have a manual-text fallback if voice provider fails.
-   Have precomputed sanitized retrieval examples if external
    model/provider is down, clearly labeled as fixture/fallback.
-   Ensure registration still works if LLM is unavailable.
-   Test all demo accounts and permissions.
-   Confirm public trace access and sanitization.
-   Confirm no real notification or government integration is enabled.
-   Reset database to known state before recording.
-   Record a backup demo video.
-   Prepare a concise architecture diagram and one-page problem
    statement.

## 8. Submission package

-   GitHub repository with clear setup instructions.
-   README with architecture, features, limitations, and synthetic-data
    disclaimer.
-   Public sanitized observability trace link.
-   2--5 minute demo video (confirm exact limit from event rules).
-   Architecture and workflow diagrams.
-   Test evidence for critical invariants.
-   Team and technology information required by event form.

## 9. Suggested presentation narrative

"JanSahayak AI does not stop at collecting complaints. It helps citizens
report issues in their language, connects related evidence, identifies
where human judgment is required, coordinates authorized work across
departments, and makes every decision traceable. It does not let an AI
model override policy or silently merge complaints. When evidence is
insufficient, it says so."

## 10. Claims to avoid

Do not claim: - Real-time government integration when only mocked
workflows exist. - Real district prediction validated by synthetic
data. - Root cause proven by correlation. - Autonomous resolution of
sensitive cases. - Real budget savings without validated cost inputs. -
Official SLA or department performance from synthetic records. -
Production-grade security merely because controls are designed.

## 11. Definition of done

-   [ ] Three scenarios run end-to-end.
-   [ ] All demo records synthetic.
-   [ ] No real external contacts invoked.
-   [ ] Public trace sanitized and accessible.
-   [ ] Demo script timed and rehearsed.
-   [ ] Backup video available.
-   [ ] README and setup validated on clean environment.
-   [ ] Evaluation claims match implemented evidence.

## 12. Final artifact

**Master Architecture and Project README** --- consolidate the design
set, implementation entry point, repository map, setup, constraints, and
links to all documents.
