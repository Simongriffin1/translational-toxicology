# Product requirements — Human Safety Simulator

## Mission

Human Safety Simulator helps pharmaceutical and biotechnology teams:

- compare therapeutic candidates;
- identify plausible human tissue liabilities;
- interpret transcriptomic responses;
- distinguish target-mediated and possible off-target effects;
- identify candidate safety biomarkers;
- compare human, animal, and in-vitro evidence;
- prioritize the next experiment that would reduce uncertainty.

## Primary use case (MVP)

> Compare two therapeutic candidates targeting the same pathway and determine which human liver experiments should be run next.

## Product nature

Research-use **decision support**. Outputs are molecular hypotheses, prioritization scores, or model-estimated responses requiring experimental validation.

## Non-clinical claim boundary

The product must **not**:

- declare a compound safe or unsafe;
- replace toxicologists;
- replace clinical or nonclinical studies;
- represent generated profiles as real subjects;
- present unvalidated molecular signals as clinical outcomes;
- describe prioritization scores as clinical toxicity probabilities;
- present pathway enrichment as proof of toxicity;
- present generated data as observed data.

Every user-facing scientific result must include: source, method, caveat, observed/generated/inferred label, and a downloadable supporting table.

## Capability areas (full product)

| Area                       | Role                                                                 |
| -------------------------- | -------------------------------------------------------------------- |
| Observed transcriptomics   | User-uploaded or curated measured profiles                           |
| Generated transcriptomics  | Model-estimated profiles (e.g. Synthesize Bio), clearly labeled      |
| Statistical analysis       | Differential expression and baselines (deterministic code, not LLMs) |
| Pathway analysis           | Enrichment / activity — hypothesis support, not toxicity proof       |
| Compound & target evidence | Open Targets, ChEMBL, UniProt, etc. via typed adapters               |
| Uncertainty assessment     | Explicit uncertainty status on results                               |
| Experiment recommendation  | Prioritize experiments that reduce uncertainty                       |
| AI-assisted reporting      | Summarization and drafting from permitted aggregates only            |

## Users and roles

- `organization_admin` — org settings, membership
- `scientist` — create/edit projects and analyses
- `reviewer` — review results, limited write
- `read_only` — view within authorized projects

## Success criteria (product-level)

- Scientists can compare two candidates within an organization-isolated project.
- Observed vs generated evidence remains visually and programmatically distinct.
- Experiment recommendations cite evidence, method, caveats, and uncertainty.
- No output implies clinical safety determination.

## Out of scope (product-wide until phased in)

Clinical decision support, electronic submission dossiers, automated regulatory claims, training foundation models in-repo, and any presentation of mock data as production truth.
