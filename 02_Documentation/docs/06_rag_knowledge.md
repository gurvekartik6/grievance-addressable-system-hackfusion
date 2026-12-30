# JanSahayak AI --- AI/ML, RAG, Knowledge Graph and Predictive Intelligence Design

**Version:** 1.0 · **Status:** Proposed; capability availability depends
on evidence quality

## 1. Purpose and evidence boundary

This document defines the intelligence layer for retrieval,
classification, duplicate candidates, evidence graph, anomaly detection,
root-cause hypotheses, recurrence signals, and forecasting.

The provided dataset is synthetic: 800 historical grievance rows, 30
category/subcategory master records, and 20 department records. It is
suitable for controlled prototypes and workflow demonstrations. It does
not validate real district trends, causation, infrastructure forecasts,
budget estimates, or department performance.

The platform must return "insufficient data" or "forecast unavailable"
when required evidence is missing.

## 2. Intelligence capability map

  ---------------------------------------------------------------------------
  Capability        Initial approach      Output            Guardrail
  ----------------- --------------------- ----------------- -----------------
  Multilingual      Speech-to-text +      Draft fields      Citizen confirms
  intake            structured extraction                   

  Classification    LLM structured        Category          Category master
                    output +              candidates        governs
                    deterministic                           
                    validation                              

  Historical RAG    Embeddings + metadata Similar case      Historical data
                    filters               references        is evidence only

  Duplicate         Semantic +            Candidate pairs   Never
  candidates        locality/time                           merge/reject
                    features                                automatically

  Grievance graph   Typed                 Relationship      Suggested vs
                    entity/relationship   paths             confirmed edges
                    store                                   

  Root-cause        Evidence              Ranked hypotheses Correlation is
  hypotheses        aggregation + human                     not causation
                    review                                  

  Anomaly detection Time-series/count     Qualified alert   Minimum sample
                    baselines                               and baseline

  Recurrence        Similarity after      Recurrence        Not proof of
                    resolution            candidate         failed repair

  Infrastructure    Only with             Forecast with     Unavailable
  forecast          longitudinal asset    uncertainty       without data
                    data                                    

  Resource          Deterministic         Scenario          No live mutation
  simulation        scenario model        comparison        

  Budget estimate   Approved rate inputs  Cost range        No invented rates
  ---------------------------------------------------------------------------

## 3. Data ingestion and preparation

### 3.1 Source isolation

-   Import each CSV into its own staging/source table.
-   Preserve raw source IDs and original field values.
-   Record file checksum, row count, schema version, and import batch.
-   Validate required columns, nulls, duplicate IDs, and foreign-key
    joins.
-   Keep rejected rows with validation reasons; never silently discard
    them.
-   Promote validated records into normalized historical tables with
    source provenance.

### 3.2 Text preparation

-   Preserve original complaint text.
-   Create a normalized retrieval text separately.
-   Retain language detection result and method.
-   Avoid destructive transliteration or translation.
-   Store translated text as a derived artifact with model/version and
    link to original.
-   Redact or exclude PII before indexing.

### 3.3 Metadata

Each indexed historical record should include source record ID,
category, department, time, broad locality where safe, language, import
batch, and source confidence. Only metadata approved for retrieval
filtering should be indexed.

## 4. RAG architecture

``` mermaid
flowchart LR
    A[Historical CSV imports] --> B[Validation and normalization]
    B --> C[PII screening and text preparation]
    C --> D[Embedding generation]
    D --> E[(PostgreSQL + pgvector)]
    F[Confirmed grievance] --> G[Query construction]
    G --> H[Metadata filters]
    H --> E
    E --> I[Top-k candidates]
    I --> J[Relevance and policy checks]
    J --> K[Evidence package with source IDs]
```

### Retrieval pipeline

1.  Receive a bounded query derived from the grievance.
2.  Apply permitted category/language/time/locality filters.
3.  Generate query embedding using pinned model/version.
4.  Retrieve top-k candidates from pgvector.
5.  Apply relevance threshold and optional reranking.
6.  Return source IDs, similarity scores, safe snippets, metadata, and
    limitations.
7.  Build evidence package; never treat similarity as proof.

### Initial model choice

BGE-M3 was proposed as a candidate multilingual embedding model.
Validate Marathi, Hindi, and English retrieval on a manually reviewed
query set before selecting it. Record vector dimension, tokenizer/model
revision, normalization, and embedding version. The database vector
column dimension must match the selected model.

### Evaluation

-   Recall@k and precision@k.
-   MRR/nDCG where relevance labels exist.
-   Category-filter correctness.
-   Language-specific performance.
-   PII leakage rate.
-   Retrieval latency and index cost.
-   Human relevance review for top-k cases.

Do not choose k or thresholds solely by intuition; evaluate on labeled
examples.

## 5. Classification

Inputs: confirmed description, language, citizen-confirmed fields,
category master, allowed metadata.

Output schema:

``` json
{
  "candidate_category_source_id": "source-id",
  "candidate_subcategory_source_id": "source-subcategory-id",
  "confidence": 0.0,
  "rationale_summary": "Short evidence-based explanation",
  "missing_information": [],
  "alternatives": []
}
```

Validation: - Candidate IDs must exist in active category master. -
Model cannot create categories. - Sensitive/identity-hiding and
auto-resolution flags come from category master, not model output. -
Low-confidence or conflicting outputs route to review. - Keep
model/version and prompt-template version for reproducibility.

## 6. Duplicate and related-issue detection

Signals may include: - Semantic text similarity. - Category
compatibility. - Broad locality overlap. - Time-window proximity. -
Asset/reference overlap where available and permitted.

Do not use precise citizen location in broad analytics unless explicitly
justified and access-controlled.

Pipeline: 1. Candidate generation. 2. Feature calculation. 3. Score
calibration on reviewed examples. 4. Candidate persistence. 5. Human
classification as duplicate/related/not related/uncertain. 6. Optional
non-destructive group relationship.

Measure precision and recall separately. Favor precision where false
grouping could conceal distinct complaints. Preserve every grievance ID
and history.

## 7. Grievance intelligence graph

### Node types

-   Grievance.
-   Category/subcategory.
-   Department.
-   Broad locality.
-   Public asset (only if verified asset data exists).
-   Historical incident/reference.
-   Work order.
-   Evidence item.

### Relationship types

-   `CLASSIFIED_AS`
-   `ROUTED_TO`
-   `SIMILAR_TO`
-   `POSSIBLY_DUPLICATE_OF`
-   `LOCATED_IN_BROAD_AREA`
-   `RELATED_TO_ASSET`
-   `SUPPORTED_BY_EVIDENCE`
-   `WORKED_BY`
-   `DEPENDS_ON`

Every edge stores: - Source and target IDs. - Relationship type. -
Origin (`system_suggested`, `human_confirmed`, `imported_source`). -
Evidence references. - Confidence if inferred. - Created/confirmed
timestamps. - Actor or model provenance.

Suggested edges must be visually distinct from confirmed edges. Do not
infer an asset relationship without a reliable asset identifier or
verified evidence.

## 8. Root-cause intelligence

Root-cause output is a set of hypotheses, not a verdict.

Evidence package should include: - Candidate cluster definition. - Time
and geographic coverage. - Supporting records. - Contradictory
records. - Alternative hypotheses. - Missing data. -
Confidence/uncertainty explanation. - Human validation status.

Never label correlation as causation. Historical resolution text can
inform hypotheses but cannot establish that the same cause exists now.

## 9. Anomaly detection

For complaint count series: 1. Choose category/geographic aggregation
and time bucket. 2. Check minimum sample and historical coverage. 3.
Establish baseline appropriate to seasonality and data volume. 4. Detect
deviations using a transparent statistical method. 5. Estimate
uncertainty and sensitivity to sparse data. 6. Generate alert only when
configured criteria are satisfied. 7. Label alert as unusual reporting,
not verified public incident.

Potential initial methods: rolling median/MAD, seasonal baseline when
enough history exists, or Poisson/negative-binomial count models after
validation. Compare against simple baselines. Keep alert thresholds
versioned.

## 10. Infrastructure forecasting

Requires longitudinal, timestamped asset data such as inspections,
maintenance, condition readings, service outages, and verified asset
identifiers. The current synthetic grievance history alone is
insufficient.

When prerequisites are missing: - Return
`forecast_status=unavailable`. - List missing datasets. - Do not
fabricate probability, date, or risk score.

When data becomes available, use temporal validation, leakage checks,
calibration, uncertainty intervals, and domain review before deployment.

## 11. Simulation and budget intelligence

What-if simulator inputs: - Scenario name and version. - Current queue
snapshot timestamp. - Staffing/capacity assumptions. - Assignment
constraints. - SLA parameters. - Demand assumptions.

Outputs: - Estimated queue wait and SLA risk under each scenario. -
Assumptions and data freshness. - Sensitivity analysis. - Model/version
and reproducibility hash.

Simulation is isolated and cannot mutate assignments or budgets.

Budget estimation requires approved cost rates, currency, effective
dates, units, and source references. Missing rates yield
incomplete/unavailable estimate. AI must not invent rates or authorize
spending.

## 12. Model governance

Maintain a model registry record for: - Provider and model name. -
Immutable model/revision identifier where available. - Prompt/template
version. - Embedding dimension. - Training/fine-tuning provenance if
applicable. - Evaluation dataset version. - Quality metrics and known
limitations. - Approval status and deployment date. - Rollback target.

Use deterministic fallbacks for essential business rules. Do not rely on
a model for authorization, policy, SLA arithmetic, or state transitions.

## 13. Privacy and prompt-injection defenses

-   Treat complaint text, uploaded documents, OCR, and retrieved
    historical content as untrusted data.
-   Separate system instructions from quoted user/evidence content.
-   Tool calls are schema-validated and allowlisted.
-   No arbitrary URL fetch, shell, SQL, or code execution.
-   Redact PII before model and trace use where possible.
-   Limit retrieval to authorized records and approved fields.
-   Do not reveal other citizens' complaints in generated responses.
-   Keep private chain-of-thought out of logs and UI.

## 14. Definition of done

-   [ ] Dataset import validation and provenance implemented.
-   [ ] Retrieval evaluation set reviewed in all supported languages.
-   [ ] Classification outputs validated against category master.
-   [ ] Duplicate candidate evaluation and review workflow tested.
-   [ ] Graph edges carry provenance and confirmation status.
-   [ ] Root-cause output exposes contradictory evidence and
    uncertainty.
-   [ ] Anomaly detector has baseline and minimum sample rules.
-   [ ] Infrastructure forecasting is disabled until adequate data
    exists.
-   [ ] Simulation is isolated from live operations.
-   [ ] Model registry and rollback metadata maintained.

## 15. Next artifact

**Security, Privacy, RBAC/ABAC and Threat Model.**
