# Scientific methods

## Scope

Documents intended numerical and pathway methods for Human Safety Simulator. LLMs must not calculate scientific statistics.

## Principles

1. Prefer simple, transparent statistical baselines.
2. Complex models must outperform appropriate baselines before recommendation use.
3. State limitations on every method and user-facing result.
4. Distinguishing observed, generated, and inferred evidence is mandatory.
5. Pathway enrichment is **hypothesis support**, not proof of toxicity.
6. Prioritization scores are **not** clinical toxicity probabilities.

## Planned method families (MVP onward)

| Family                      | Tools (illustrative)                          | Role                        | Limitation                       |
| --------------------------- | --------------------------------------------- | --------------------------- | -------------------------------- |
| Normalization / QC          | pandas/Polars, NumPy                          | Prepare matrices            | Does not imply biology           |
| Differential expression     | SciPy, statsmodels, PyDESeq2 when appropriate | Gene-level contrasts        | Model assumptions; batch effects |
| Pathway analysis            | GSEApy / decoupler                            | Enrichment / activity       | Not toxicity proof               |
| Dimensionality / SC (later) | Scanpy, AnnData                               | Single-cell when introduced | Deferred from MVP                |
| Probabilistic models        | PyMC only when justified                      | Uncertainty when needed     | Requires baseline comparison     |
| Generated profiles          | Synthesize Bio adapter                        | Model-estimated responses   | Not observed subjects            |

## AnalysisRun orchestration

Product-facing runs orchestrate the same engines as `hss_scientific.api` (QC → DE → pathway → MSP → recommendations). Mode is explicit:

- `REAL_ANALYSIS` — engines execute on a validated `DatasetVersion`; never reads fictional result fixtures.
- `FICTIONAL_DEMO` — packaging of synthetic section payloads only; watermarked; does not analyze uploads.

Stage list and failure semantics: [analysisrun-state-machine.md](analysisrun-state-machine.md). Playground-only endpoints remain under `/analyses/*`.

## Bulk RNA-seq QC and differential expression (`hss_scientific.bulk_rna`)

### Pipeline stages (ordered)

1. Artifact loading
2. Gene-identifier validation
3. Gene-identifier normalization
4. Sample metadata validation
5. Count-data validation
6. Library-size calculation
7. Missingness analysis
8. Duplicate detection
9. Outlier screening
10. Group and comparator validation
11. Design-matrix construction
12. Differential-expression method selection
13. Multiple-testing correction
14. Result serialization
15. Visualization artifact creation
16. Provenance recording
17. Limitation generation

### Analysis designs (observed vs generated)

Hard-coded choices — mixing is never silent:

| Design               | Behavior                                                                                                    |
| -------------------- | ----------------------------------------------------------------------------------------------------------- |
| `observed_only`      | Use observed samples only                                                                                   |
| `generated_only`     | Use generated samples only; never treat as independent human subjects                                       |
| `side_by_side`       | Run parallel analyses; keep labels; do not pool for a single DE contrast                                    |
| `approved_augmented` | **Unavailable by default.** Requires an explicit documented approved statistical method; otherwise rejected |

### Expression matrix kinds

| Kind              | Compatible DE approach                                              |
| ----------------- | ------------------------------------------------------------------- |
| `raw_counts`      | Library-size CPM → log2(CPM + 1) → Welch two-sample t-test per gene |
| `normalized`      | Use values as supplied → Welch t-test (no count-model assumed)      |
| `log_transformed` | Use values as supplied → Welch t-test                               |

Incompatible combinations fail closed (no silent method substitution).

### Differential expression baseline (config version `bulk-de-v1`)

For each gene \(g\) comparing treated group \(T\) vs control group \(C\):

\[
t_g = \frac{\bar{x}_{T,g} - \bar{x}_{C,g}}{\sqrt{s_{T,g}^2/n_T + s_{C,g}^2/n_C}}
\]

Welch degrees of freedom via the Welch–Satterthwaite approximation. Two-sided raw \(p_g\) from Student's \(t\) distribution.

Effect size (Cohen's \(d\)) with pooled SD:

\[
d_g = \frac{\bar{x}_{T,g} - \bar{x}_{C,g}}{s_{\mathrm{pooled},g}}
\]

Approximate 95% CI for the mean difference uses the Welch SE and critical \(t\).

Multiple testing: Benjamini–Hochberg FDR on raw \(p\)-values (`statsmodels`).

Outlier screening flags samples by library-size robust z-score (\( |z| >\) threshold from versioned config; default 3.0) but **does not remove** them unless the caller sets an explicit removal list — removal is recorded when used.

### Limitations (bulk)

- Welch on log-CPM is a transparent baseline, not a full count GLM (e.g. DESeq2).
- Low \(N\) and unbalanced designs inflate variance uncertainty.
- Batch structure is detected/warned, not automatically corrected in this phase.
- Generated replicates are model draws, not biological subjects.
- Approved-augmented pooling is unavailable until a documented method exists.

## Pathway analysis (`hss_scientific.pathway`)

### Provider contract

`PathwayProvider` returns versioned gene sets with source, pathway IDs/names, membership, license/usage metadata, and retrieval date. CI uses `LocalFixturePathwayProvider` only. `ReactomeCompatibleProvider` is a typed stub that never requires a live API in tests.

### Over-representation analysis (ORA, version `pathway-ora-v1`)

Given foreground gene set \(F\), universe \(U\), and pathway gene set \(P\):

\[
\begin{align*}
a &= |F \cap P| \\
b &= |F| - a \\
c &= |P \cap U| - a \\
d &= |U| - |F| - c
\end{align*}
\]

One-sided Fisher's exact test (enrichment) on the \(2\times2\) table. Score = odds ratio when defined. **Direction is not inferred from ORA** (undirected by construction).

### Ranked-list enrichment (version `pathway-rank-v1`)

Genes ranked by signed statistic \(r_g\) (e.g. \(t\) or \(\mathrm{sign}(\Delta)\cdot(-\log_{10}p)\)). For pathway \(P\), compare ranks of member genes vs non-members with a two-sided Mann–Whitney \(U\) test. Enrichment score = rank-biserial correlation. Direction = sign of the difference in mean ranks of members vs background **only** for this signed ranked method.

### Multiple testing

Benjamini–Hochberg FDR across pathways tested.

### Scientific restrictions

- Enrichment is **not** proof of toxicity.
- Pathway “activation” language is allowed only for methods that support direction (ranked-list above); ORA reports `direction=not_applicable`.
- Gene universe is always recorded; enrichment on filtered foregrounds must record the filter.
- Pathways with size outside configured bounds emit warnings (default \( [5, 500] \) genes in universe intersection).

## Molecular safety-prioritization score (`hss_scientific.prioritization`)

**Name:** molecular safety-prioritization score  
**Config version:** `msp-v1` (weights are **provisional**)

**Never call this score:** clinical toxicity probability; probability the drug is unsafe; safety verdict; validated toxicity prediction.

**Interpretation:** higher score ⇒ higher priority for **expert review and experiment selection**, not “more toxic.” Low score **must not** be described as safe. Missing evidence ≠ evidence of safety.

### Component definitions (each mapped to \([0,1]\))

| Symbol                  | Component                      | Meaning of high value                                |
| ----------------------- | ------------------------------ | ---------------------------------------------------- |
| \(c_{\mathrm{mag}}\)    | `perturbation_magnitude`       | Larger transcriptomic effect size                    |
| \(c_{\mathrm{rep}}\)    | `replicate_consistency`        | Greater replicate concordance                        |
| \(c_{\mathrm{meth}}\)   | `method_consistency`           | Greater concordance across DE/pathway methods        |
| \(c_{\mathrm{stress}}\) | `stress_pathway_evidence`      | Stronger stress-pathway signals (hypothesis support) |
| \(c_{\mathrm{tis}}\)    | `tissue_relevance`             | Greater tissue relevance to the question             |
| \(c_{\mathrm{tgt}}\)    | `target_expression`            | Stronger target-expression support in tissue         |
| \(c_{\mathrm{mech}}\)   | `known_mechanism`              | Stronger known mechanism linkage                     |
| \(c_{\mathrm{obs}}\)    | `observed_data_agreement`      | Greater agreement with observed data                 |
| \(c_{\mathrm{ext}}\)    | `external_evidence`            | Stronger external evidence support                   |
| \(p_{\mathrm{unc}}\)    | `uncertainty_penalty`          | Greater uncertainty (penalty)                        |
| \(p_{\mathrm{ood}}\)    | `ood_penalty`                  | Greater OOD severity (penalty)                       |
| \(p_{\mathrm{gen}}\)    | `generated_only_penalty`       | Evidence is generated-only (penalty)                 |
| \(p_{\mathrm{conf}}\)   | `conflicting_evidence_penalty` | Greater contradiction among sources (penalty)        |

Missing components are **omitted** from the weighted sum (not filled with zeros that would look like “safe”). Contradictions remain visible in the contribution record even when the penalty is applied.

### Exact formula (`msp-v1`)

Let positive components \(C_+\) and penalty components \(C_-\) with provisional weights \(w_k > 0\), \(\sum_{k \in C_+} w_k = 1\). Default provisional weights:

| Component                    | Weight |
| ---------------------------- | ------ |
| perturbation_magnitude       | 0.18   |
| replicate_consistency        | 0.10   |
| method_consistency           | 0.08   |
| stress_pathway_evidence      | 0.12   |
| tissue_relevance             | 0.10   |
| target_expression            | 0.08   |
| known_mechanism              | 0.08   |
| observed_data_agreement      | 0.10   |
| external_evidence            | 0.06   |
| uncertainty_penalty          | 0.15   |
| ood_penalty                  | 0.20   |
| generated_only_penalty       | 0.15   |
| conflicting_evidence_penalty | 0.15   |

Positive mass uses only **present** positive components, renormalizing their weights to sum to 1 among present positives. Penalties use their configured weights without renormalizing positives into penalties.

\[
S_{\mathrm{raw}} =
\sum_{k \in C_+^{\mathrm{present}}} \tilde{w}_k \, c_k
-

\sum_{j \in C_-^{\mathrm{present}}} w_j \, p_j
\]

\[
S = \mathrm{clip}(S_{\mathrm{raw}},\, 0,\, 1)
\]

### Abstention

No score is emitted when minimum evidence is unmet, including any of:

- no transcriptomic perturbation evidence at all; or
- out-of-distribution flag with severity ≥ configured abstention threshold (default `high`); or
- caller-declared insufficient evidence package.

Abstention status, OOD status, and observed/generated labels are always returned.

### Sensitivity

Sensitivity analysis re-scores under alternate weight vectors (leave-one-out weight shift and user-supplied vectors) and reports \(\Delta S\) per component weight change.

## Experiment recommendation (`hss_scientific.recommendations`)

**Config version:** `exp-rec-v1`  
Transparent **rule-based** ranking plus **expected-information-value (EIV) heuristics**. This is **not** formal Bayesian expected value of information.

### Categories (ordinal, not currency or calendar claims)

| Axis                      | Levels                                  |
| ------------------------- | --------------------------------------- |
| Expected information gain | `low`, `moderate`, `high`, `decisive`   |
| Cost                      | `low`, `moderate`, `high`               |
| Time                      | `short`, `medium`, `long`               |
| Feasibility               | `infeasible`, `low`, `moderate`, `high` |

Numeric maps for ranking only (documented heuristics, not measured utilities):

\[
\begin{align*}
I(\texttt{low})&=1,\; I(\texttt{moderate})=2,\; I(\texttt{high})=3,\; I(\texttt{decisive})=4 \\
C(\texttt{low})=1,\; C(\texttt{moderate})=2,\; C(\texttt{high})=3 \\
T(\texttt{short})=1,\; T(\texttt{medium})=2,\; T(\texttt{long})=3 \\
F(\texttt{infeasible})=0,\; F(\texttt{low})=1,\; F(\texttt{moderate})=2,\; F(\texttt{high})=3
\end{align*}
\]

### Exact priority formula (`exp-rec-v1`)

For each candidate recommendation \(r\) surviving constraint filters:

\[
\mathrm{EIV}(r) = I(r) \times F(r) \times \frac{1}{C(r)} \times \frac{1}{T(r)} \times (1 + 0.25 \cdot \mathbb{1}_{\mathrm{rule\_match}}(r))
\]

\[
\mathrm{priority}(r) = \mathrm{EIV}(r)
\]

Constraints remove options exceeding max cost/time, unavailable assays/tissues/systems, or with feasibility `infeasible`. Rule matches (e.g. dose-response uncertainty → additional dose) add the \(0.25\) boost for transparency.

**Tie-break:** higher \(I\), then higher \(F\), then lower \(C\), then stable recommendation-type name order.

**Missing-data behavior:** unknown constraint fields are treated as non-restrictive only when the user left them unset; recommendations that require a tissue/assay the user marked unavailable are deprioritized with an explicit reason (not silently kept).

**Abstention:** if no recommendation remains feasible under constraints, return abstention with rationale — do not invent options.

### Limitations (recommendations)

- Heuristic EIV is not calibrated utility or Bayesian EVPI.
- Cost/time categories are comparative placeholders, not quotes.
- Does not claim clinical benefit of running an experiment.

## Experiment prioritization (conceptual legacy note)

Score experiments by expected uncertainty reduction given current evidence gaps (target vs off-target, tissue relevance, species concordance). Scores are decision-support ranks with caveats — never clinical risk probabilities. See exact formulas above.

## Phase 3 — Candidate and experiment-definition metadata

Structured pathway-context capture only (no expression analysis in this phase):

- **Ontology mapping:** `original_user_text` is preserved; `canonical_value` is set only via provisional mapping + curated ontology source (never `user_text`/`free_text`). Free text must not silently become canonical.
- **Supported species (MVP):** human, mouse, rat, cynomolgus, dog (common + scientific names). Unsupported mapped species reject experiment create.
- **Dose units:** typed units with limited within-family conversion; invalid units reject create.
- **Target identifiers:** small curated/pattern fixture (not a live HGNC dump). Unrecognized IDs may be assigned but are flagged.
- **Assay combinations:** RNA-seq requires sequencing type; proteomics + HTS sequencing rejected.

Limitation: these gates check metadata consistency, not biological correctness of the design.

## AI scientific copilot (non-numerical)

Package: `hss_scientific.llm`. The LLM is an **orchestrator/writer**, not a scientific calculator. Numerical DE, pathway, prioritization, and recommendation results are computed only in deterministic code modules elsewhere.

Specialized agents (versioned prompts, structured Pydantic outputs):

1. Protocol parser — NL → typed draft + unresolved fields + non-finalized low-confidence ontology proposals
2. Evidence summarizer — claims tied only to supplied evidence IDs
3. Safety hypothesis generator — hypotheses from **aggregates** only (never raw matrices)
4. Scientific critic — reject/flag unsupported, overreaching, or unsafe claims (deterministic rules authoritative)
5. Decision report writer — **only** critic-approved claims

Privacy: raw matrix-like payloads are rejected; untrusted evidence text is sanitized for injection patterns; contributing artifact IDs are recorded. Governance details: [model-governance.md](model-governance.md).

### Limitations (copilot)

- Narratives are not statistical evidence.
- Mock LLM outputs are fixtures, not production AI.
- Critic rules are pattern/ID based; they do not replace human toxicologist review.

## New method checklist

Per permanent rules: method documentation, unit tests, deterministic fixture, golden test, stated limitations.

## Unresolved scientific questions

Record in [decision-log.md](decision-log.md) and [progress.md](progress.md). Do not invent answers.

Initial open questions (require expert review):

- Preferred DE method for bulk liver RNA-seq MVP contrasts (Welch-on-log-CPM used as interim baseline).
- Pathway universe and gene ID mapping authority (HGNC/Ensembl).
- Acceptable calibration targets for generated vs observed concordance.
- Minimum evidence package for “next liver experiment” recommendations.
- Documented statistical method for approved-augmented observed+generated pooling (currently unavailable).
