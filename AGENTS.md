# AGENTS.md — Human Safety Simulator

Primary operating manual for AI agents and human contributors working in this repository.

## Product

**Human Safety Simulator** is a research-use decision-support platform for translational toxicology and experiment prioritization. It combines observed and generated transcriptomic data, Synthesize Bio models, statistical and pathway analysis, compound/target evidence, uncertainty assessment, experiment recommendation, and AI-assisted scientific reporting.

### Non-clinical claim boundary

The product **must not** claim to determine whether a drug is clinically safe. All outputs are molecular hypotheses, prioritization scores, or model-estimated responses that require experimental validation. Never declare a compound safe or unsafe; never replace toxicologists or clinical/nonclinical studies.

See: [docs/product-requirements.md](docs/product-requirements.md), [docs/scientific-methods.md](docs/scientific-methods.md).

## Permanent scientific integrity rules

1. **Never** present generated data as observed data.
2. **Never** present pathway enrichment as proof of toxicity.
3. **Never** describe a prioritization score as a clinical toxicity probability.
4. **Never** let an LLM calculate scientific statistics.
5. **Never** invent citations, datasets, biological claims, or API schemas.
6. Every scientific output must record **provenance**.
7. Every model result must record: model name, model version, prompt/request version, input hashes, timestamp, random seed (where relevant), processing steps, and uncertainty status.
8. Completed scientific results are **immutable**. Reruns create new versions.
9. All external services must be accessed through **typed adapters**.
10. Every external adapter requires: mock implementation, schema validation, timeout behavior, safe retry behavior, redacted logging, and contract tests.
11. Secrets must only come from environment variables or approved secret stores.
12. Uploaded data must **not** be sent to an LLM by default.
13. LLMs may receive only minimized, aggregated, and explicitly permitted information.
14. New scientific behavior requires: method documentation, unit tests, a deterministic fixture, a golden test, and stated limitations.
15. Every user-facing scientific result requires: source, method, caveat, observed/generated/inferred label, and a downloadable supporting table.
16. Use **strict TypeScript**.
17. Use **strict Python** type checking.
18. Avoid `any`, broad exception swallowing, and silent fallbacks.
19. Do **not** silently substitute mock data when a production integration fails.
20. Do **not** commit large biological datasets.
21. Use small synthetic fixtures in the repository.
22. Expensive analyses must run **asynchronously**.
23. No application feature is complete without: loading state, empty state, error state, authorization, tests, and documentation.
24. **Before editing:** inspect relevant files; inspect recent Git history; identify applicable rules; write or update the implementation plan.
25. **Before declaring completion:** format; lint; type-check; test; build; inspect the diff; update documentation.
26. Do **not** commit unless the user explicitly asks the agent to commit.
27. Do **not** change product scope to make implementation easier.
28. Record unresolved scientific questions rather than guessing.
29. Prefer simple, transparent statistical baselines over unnecessary neural models.
30. A complex model must outperform appropriate simple baselines before being used in a recommendation.

Details and enforcement contexts: [`.cursor/rules/`](.cursor/rules/). Documentation index: [docs/](docs/).

## Repository layout

| Path                 | Role                                  |
| -------------------- | ------------------------------------- |
| `apps/web`           | Next.js frontend                      |
| `services/api`       | FastAPI backend                       |
| `services/worker`    | Background job worker                 |
| `packages/contracts` | Shared API/schema contracts           |
| `packages/ui`        | Shared UI primitives                  |
| `packages/config`    | Shared configuration / env validation |
| `scientific`         | Scientific analysis package           |
| `infra`              | Infrastructure and deployment         |
| `docs`               | Architecture, methods, governance     |
| `tests`              | Cross-cutting / integration fixtures  |

See: [docs/architecture.md](docs/architecture.md), [docs/implementation-plan.md](docs/implementation-plan.md).

## Agent workflow

1. Read this file and applicable `.cursor/rules/*.mdc` files.
2. Read relevant docs under `docs/` before changing scientific or security behavior.
3. Inspect recent Git history for the area being changed.
4. Update `docs/implementation-plan.md` / `docs/progress.md` as work proceeds.
5. Prefer the smallest change that satisfies acceptance criteria.
6. Do not implement features outside the current phase scope.
7. Run the quality suite (`make format lint typecheck test build` or equivalents) before claiming done.
8. Commit only when the user explicitly requests it.

See: [`.cursor/rules/agent-workflow.mdc`](.cursor/rules/agent-workflow.mdc).

## Documentation map

| Document                                                     | Purpose                            |
| ------------------------------------------------------------ | ---------------------------------- |
| [docs/product-requirements.md](docs/product-requirements.md) | Product goals and claim boundaries |
| [docs/architecture.md](docs/architecture.md)                 | System architecture                |
| [docs/scientific-methods.md](docs/scientific-methods.md)     | Methods and limitations            |
| [docs/data-provenance.md](docs/data-provenance.md)           | Provenance and immutability        |
| [docs/model-governance.md](docs/model-governance.md)         | Model and LLM governance           |
| [docs/security.md](docs/security.md)                         | Security and privacy               |
| [docs/testing-strategy.md](docs/testing-strategy.md)         | Test expectations                  |
| [docs/validation-plan.md](docs/validation-plan.md)           | Scientific validation ladder       |
| [docs/deployment.md](docs/deployment.md)                     | Deployment strategy                |
| [docs/staging-architecture.md](docs/staging-architecture.md) | Staging topology                   |
| [docs/demo-walkthrough.md](docs/demo-walkthrough.md)         | Fictional liver demo               |
| [docs/adversarial-validation.md](docs/adversarial-validation.md) | Adversarial categories & harness |
| [docs/known-limitations.md](docs/known-limitations.md)       | Residual risks                     |
| [docs/threat-model.md](docs/threat-model.md)                 | Threat model                       |
| [docs/implementation-plan.md](docs/implementation-plan.md)   | Phased delivery plan               |
| [docs/decision-log.md](docs/decision-log.md)                 | Architecture decisions             |
| [docs/progress.md](docs/progress.md)                         | Current progress                   |

## When uncertain

- Record the open question in `docs/decision-log.md` or the relevant scientific doc.
- Do not invent biological facts, citations, datasets, or external API schemas.
- Prefer transparent baselines and explicit limitations over speculative complexity.
