# grievance-addressable-system-hackfusion
# JanSahayak AI
### Agentic AI-Powered Grievance Redressal System

JanSahayak AI is an Agentic AI-powered grievance redressal platform designed to simplify citizen grievance management through intelligent classification, historical case retrieval, policy-based decision-making and autonomous backend execution.

The system aims to automate routine grievance workflows while ensuring sensitive cases receive appropriate human oversight.

## Key Features

- **Multilingual Grievance Intake:** Accept complaints through text and voice in Marathi, Hindi and English.
- **Intelligent Classification:** Automatically identify grievance categories, severity and responsible departments.
- **Historical RAG:** Retrieve similar historical grievances and resolution precedents.
- **Policy-Based Decision Engine:** Enforce sensitive-case and identity-protection policies.
- **Autonomous Backend Execution:** Create grievances, assign departments, update statuses and generate work orders.
- **SLA Intelligence:** Monitor deadlines and identify potential delays and escalations.
- **Duplicate Detection:** Identify potentially related grievances without silently merging records.
- **Human-in-the-Loop:** Route sensitive and uncertain cases to human officers.
- **Webhook Integration:** Trigger mock external workflows.
- **Notifications:** Simulate email and WhatsApp status updates.
- **Observability & Auditing:** Track agent execution, tool calls, decisions and AI_SYSTEM actions.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI |
| Agent Orchestration | LangGraph |
| LLM | Gemini / OpenAI |
| Database | PostgreSQL |
| Vector Search | pgvector |
| ORM | SQLAlchemy |
| Observability | Langfuse |
| Background Processing | Python Workers |
| Deployment | Docker |

## Dataset

The project uses three synthetic datasets supplied for HackFusion 4.0:

1. `grievance_category_master.csv` – Category, department mapping, SLA and policy configuration.
2. `mock_grievance_history.csv` – Historical grievance records for RAG and analysis.
3. `department_directory.csv` – Department information, jurisdiction and mock integration channels.

**Note:** All supplied records and contact information are synthetic. They are intended exclusively for development and demonstration.

## Responsible AI Principles

- No automatic rejection of grievances.
- No automatic liability determination.
- Sensitive and identity-hiding cases must remain under human review.
- Historical cases are supporting evidence, not authoritative decisions.
- AI decisions must be explainable and auditable.
- Citizen privacy and identity protection must be maintained.

## Project Status

🚧 **Under Development**

The project is being developed as a modular, production-oriented prototype with an emphasis on system design, backend engineering, reliable database operations and responsible AI.

## Expected Outcome

A working grievance redressal platform that demonstrates how Agentic AI can understand citizen requests, make policy-compliant decisions, execute backend actions and maintain complete operational traceability.

---

**HackFusion 4.0 | Agentic AI for Intelligent Grievance Redressal**
