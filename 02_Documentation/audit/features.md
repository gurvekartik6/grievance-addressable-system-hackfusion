# Feature inventory

The application pairs Next.js App Router and React TypeScript with FastAPI, async SQLAlchemy and PostgreSQL with pgvector. LangGraph coordinates the intake workflow. The local path uses deterministic policy rules and multilingual embeddings. Optional external model assessment is advisory. No live Gemini result is claimed.

| User | Existing journey retained | Changes in this revision |
|---|---|---|
| Citizen | Sign in, ask questions, submit by text or dictation, save drafts, review, confirm, track, upload evidence, receive updates, dispute or confirm | Deadline state, latest alert, dependency indicator, reviewed observation count, review milestones and dispute dates |
| Field officer | Assigned cases, inspection, dependencies, status and resolution proposal | Context for linked cases, approved references, recording times and keyboard-accessible tables |
| Department and reviewer | Queues, routing, human approvals, escalations, staff and evidence management | Review notes within authorized views, confirmed group counts and restricted incident details |
| Administrator | Analytics, master data, policy, staff, disputes, audits, worker and service health | Recent outcomes, warnings, historical filters, scenario comparisons, malformed response recovery and accessible diagnostics |
| Public | Guide, tracking entry, offline help, accessibility preferences | Distinct titles, improved page metadata and corrected live-region semantics. Private portals request no indexing |

# Innovation feature report

| Brief | Result | Evidence and limits |
|---|---|---|
| 6.1 Grievance graph | Extended | Case connections show department, known taluka, category, historical references and alert connections alongside confirmed relationships. M18 checks scope and suppression. No unrestricted district graph |
| 6.2 Root causes | Advisory | Existing recurrence hypotheses include evidence, limitations and investigation suggestions. Verified references add context. No causal proof or calibrated probability |
| 6.3 Resource simulator | Extended | Change staffing in either direction, closure of a department, incoming reports and target days. Compare seven-day queues. Example with 120 open, 20 arrivals/day and two backup staff completing six each gives 176 open. Constant rates, no live transfers or multi-department optimization |
| 6.4 Geographic hotspots | Extended | Filter historic date range, status, department and category before aggregating. Show recurrent categories and late groups. Locations are approximate administrative areas. No parcel coordinates or jurisdiction polygons |
| 6.5 Quality and recurrence | Extended | Historical feedback, median elapsed days, overdue work and recurring categories. Current 35-day submission cohort shows closed confirmations, disputes and currently reopened cases. Counts can overlap |
| 6.6 Coordination | Partial | Existing primary and supporting work orders, dependency status and escalation. Added visible group context. Private uploads remain protected. Cross-department attachment sharing was not introduced |
| 6.7 Decision evidence | Extended | Policy outcome, threshold, source identifiers, available historical resolutions, advisory scores and authorized human notes. Invalidated history is excluded. See judge-trace.json for the data-minimized export |
| 6.8 Early warnings | Extended | Seven days of reports compared with the preceding four weeks. Flag when count reaches five, twice baseline and baseline plus three. Unknown and ambiguous localities excluded. Administrative warning list plus case-specific deadline alerts. No unattended incident creation |
| 6.9 Before and after | Partial | Image input, compression, associated pairs, recording times and human comparison supported. Server record time cannot authenticate camera capture time. No AI visual verdict or real-device camera verification |
| 6.10 Transparency | Extended | Citizen progress includes review, dispute, confirmation, alerts and deadlines. Approved evidence is summarized. Internal remarks and raw employee identifiers stay private. Specific delay causes depend on recorded events |
