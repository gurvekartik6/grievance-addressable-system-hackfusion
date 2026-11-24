# JanSahayak AI --- Frontend UX, UI Architecture and Design System

**Version:** 1.0 · **Status:** Proposed product interface specification

## 1. UX goals

Deliver an accessible multilingual citizen experience and a high-signal
operations workspace for authorized officers and administrators. The
interface must communicate uncertainty, human review, policy
restrictions, and workflow status clearly.

## 2. User-facing applications

1.  Citizen portal --- responsive web, Marathi/Hindi/English.
2.  Officer workspace --- review queue, assigned work, evidence,
    decisions.
3.  Department console --- work orders, assignments, dependencies, SLA.
4.  District operations dashboard --- aggregate trends, alerts,
    simulation.
5.  Policy/admin console --- category/policy configuration and audit
    access.
6.  Operator console --- workflow failures, retries, dead letters,
    health.

For the initial build, these can be routes/apps within one Next.js
codebase with explicit layout and authorization boundaries.

## 3. Navigation and information architecture

### Citizen

-   Home / Start complaint.
-   My grievances.
-   Grievance detail and timeline.
-   Clarification requests.
-   Disputes.
-   Profile, language, accessibility.

### Officer

-   My queue.
-   Review tasks.
-   Assigned grievances.
-   Work orders.
-   Search (authorized scope only).
-   Notifications.

### Department administrator

-   Department overview.
-   Unassigned queue.
-   Workload and assignments.
-   Cross-department dependencies.
-   SLA and escalations.
-   Performance insights.

### District administrator

-   District overview.
-   Category/locality trends.
-   Anomaly alerts.
-   Bottleneck intelligence.
-   Scenario simulator.
-   Coordination oversight.

### Operator/policy administrator

-   Workflow health and failed tasks.
-   Outbox/dead-letter queue.
-   Policy versions and publication.
-   Audit and access events.

## 4. Key screens and requirements

### 4.1 Citizen intake wizard

Steps: 1. Language and input mode. 2. Text/voice entry. 3. Transcript
confirmation if voice. 4. Clarification for missing fields. 5. Evidence
upload. 6. Review complete draft. 7. Explicit confirmation. 8.
Registration acknowledgement.

Show a clear distinction between: - AI-extracted suggestion. -
Citizen-confirmed field. - Missing/uncertain field. - Evidence uploaded
and scan-pending/approved/rejected.

Never show "submitted" before server confirmation.

### 4.2 Citizen case detail

-   Tracking reference.
-   Current status and last update.
-   Citizen-visible timeline.
-   Clarification requests and response action.
-   Evidence list with safe preview.
-   Dispute resolution action when eligible.
-   Accessible language switch.

Do not show internal notes, restricted identities, agent prompts, or
other citizens' records.

### 4.3 Officer review workspace

Recommended layout: - Left: queue and filters. - Center: complaint
summary and timeline. - Right: evidence, AI assessment, policy decision,
and actions.

AI assessment panel includes: - Classification candidate and
confidence. - Concise rationale. - Supporting and contradictory evidence
references. - Duplicate/related candidates. - Risk/SLA indicators. -
Missing information. - Applied policy version and allowed/blocked
actions. - "AI-generated; requires review" label where appropriate.

Decision controls are visible only when authorized and valid for current
state. Require reason for rejection, override, or escalation.

### 4.4 Department work queue

-   Work-order status.
-   Owner and department.
-   Due date/SLA.
-   Dependencies and blockers.
-   Evidence and completion submission.
-   Reassignment actions for authorized admins.

Prevent completion UI when mandatory dependencies remain open; backend
must enforce the same rule.

### 4.5 District dashboard

-   Aggregate complaint volume by category and safe geography.
-   SLA performance and trend.
-   Department queue and stage durations.
-   Qualified anomaly alerts with baseline/sample size.
-   Root-cause hypotheses with evidence limitations.
-   Simulation workspace isolated from live data/actions.

Use privacy thresholds and suppress small groups where necessary. Never
expose citizen names, phone numbers, exact addresses, or sensitive case
details.

## 5. Design system

### Foundations

-   Typography: readable sans-serif with reliable Devanagari coverage.
-   Spacing: consistent 4/8-point scale.
-   Layout: mobile-first citizen UI; dense but readable desktop
    operations UI.
-   Color: semantic status colors with text/icon labels; do not rely on
    color alone.
-   Motion: restrained; respect reduced-motion preferences.
-   Components: buttons, inputs, select, textarea, stepper, status chip,
    timeline, evidence card, review panel, data table, empty state,
    error state, alert banner, confirmation dialog.

### Status vocabulary

Use consistent labels: - Draft. - Awaiting confirmation. - Submitted. -
Analysis pending. - Needs clarification. - Human review. - Assigned. -
In progress. - Awaiting dependency. - Resolution proposed. - Resolved. -
Disputed. - Reopened. - Closed.

Map backend enums to localized display strings in a single translation
catalog.

## 6. Accessibility and localization

-   WCAG 2.2 AA target for implemented user journeys.
-   Keyboard navigation and visible focus.
-   Proper labels, descriptions, error associations, and landmarks.
-   Screen-reader announcements for async status changes.
-   Minimum contrast and scalable text.
-   Marathi/Hindi/English translation review by fluent speakers.
-   Avoid relying on machine translation for legal/policy-critical text
    without review.
-   Use locale-aware dates/numbers.
-   Preserve original citizen language and show translated content as
    derived.

## 7. Frontend architecture

Recommended: - Next.js App Router. - React + TypeScript strict mode. -
Tailwind CSS with design tokens. - Typed API client generated from
OpenAPI where practical. - Server components for safe data loading;
client components for interactive controls. - Feature-based folders with
shared design system. - Form validation aligned with backend Pydantic
contracts. - Centralized auth/session and authorization-aware
navigation. - Query/cache library selected based on actual needs. -
WebSocket or server-sent events for live updates only where needed;
polling fallback.

Suggested structure:

``` text
frontend/
  app/
    (citizen)/
    (officer)/
    (department)/
    (district-admin)/
    (platform-admin)/
  components/
    ui/
    forms/
    evidence/
    workflow/
    charts/
  features/
    intake/
    grievances/
    review/
    work-orders/
    analytics/
    simulation/
  lib/
    api/
    auth/
    permissions/
    i18n/
    validation/
  tests/
```

## 8. Frontend state and error behavior

-   Server is source of truth for workflow state.
-   Do not optimistically display protected action success before API
    confirmation.
-   Use aggregate version in mutations.
-   On `VERSION_CONFLICT`, reload and explain.
-   On network failure, preserve unsent draft locally only under
    privacy-safe rules.
-   Never cache sensitive evidence or restricted case data in shared
    browser storage.
-   Clear session-scoped data on logout.
-   Show offline/pending states honestly.

## 9. Analytics visualization rules

-   Show sample size and time window.
-   Distinguish observed counts from predictions.
-   Show uncertainty and data limitations.
-   Use safe geographic aggregation.
-   No unsupported causal language.
-   Simulations visibly marked "What-if --- does not change live
    operations."
-   Export permissions and audit required for sensitive datasets.

## 10. Testing

-   Component tests for forms, state chips, timelines, and permission
    gating.
-   Playwright end-to-end journeys for citizen, officer, and admin.
-   Accessibility scans and keyboard walkthrough.
-   Localization snapshots and text overflow tests.
-   API contract tests.
-   Visual regression for critical screens.
-   Responsive testing across mobile/tablet/desktop.
-   Security tests for unauthorized route access and cached data
    leakage.

## 11. Definition of done

-   [ ] All role journeys have screen flows.
-   [ ] Citizen confirmation and registration states are unmistakable.
-   [ ] Sensitive information is masked according to server
    authorization.
-   [ ] Review panels show evidence and policy outcomes.
-   [ ] Department dependency constraints are clear.
-   [ ] Dashboard distinguishes observed facts from inference.
-   [ ] Marathi/Hindi/English localization reviewed.
-   [ ] Accessibility target tested.
-   [ ] Critical Playwright journeys pass.

## 12. Next artifact

**Backend Architecture and Internal Module Design.**
