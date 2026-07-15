"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import type {
  ModelListResponse,
  SimulationCreate,
  SimulationRun,
} from "@hss/contracts";
import { StatusPanel } from "@/components/StatusPanel";
import {
  createSimulation,
  getSimulation,
  getTranscriptomicIntegration,
  listSimulationModels,
  listSimulations,
  simulationArtifactDownloadUrl,
  type LoadState,
} from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth, useAuthLoadKey } from "@/components/AuthProvider";

type Kind = SimulationCreate["kind"];

const MOCK_GENE_ORDER = Array.from({ length: 8 }, (_, i) => `MOCK_G${i + 1}`);

function kindForModel(modelId: string): Kind {
  if (modelId.includes("predict-metadata")) {
    return "predict_metadata";
  }
  if (modelId.includes("reference-conditioning")) {
    return "reference_conditioned";
  }
  return "baseline";
}

function defaultQuery(kind: Kind): Record<string, unknown> {
  if (kind === "predict_metadata") {
    return {
      inputs: [{ counts: MOCK_GENE_ORDER.map((_, i) => (i + 1) * 5) }],
      seed: 11,
    };
  }
  if (kind === "reference_conditioned") {
    return {
      sampling_strategy: "mean estimation",
      conditioning: ["biological", "technical"],
      inputs: [
        {
          counts: MOCK_GENE_ORDER.map((_, i) => (i + 1) * 10),
          metadata: {
            perturbation_type: "compound",
            perturbation_dose: "10 um",
            perturbation_time: "24 hours",
          },
          num_samples: 1,
        },
      ],
      fixed_total_count: false,
      deterministic_latents: true,
      seed: 7,
    };
  }
  return {
    sampling_strategy: "mean estimation",
    inputs: [
      {
        metadata: {
          sex: "female",
          sample_type: "primary tissue",
          tissue_ontology_id: "UBERON:0002107",
        },
        num_samples: 1,
      },
    ],
    deterministic_latents: true,
    seed: 42,
  };
}

export default function SimulationsPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const authLoadKey = useAuthLoadKey();

  const [integration, setIntegration] = useState<
    LoadState<{
      active_mode: string;
      integration_enabled: boolean;
      warning: string;
      official_api_key_env: string;
    }>
  >({ kind: "loading" });
  const [models, setModels] = useState<LoadState<ModelListResponse>>({
    kind: "loading",
  });
  const [runs, setRuns] = useState<LoadState<SimulationRun[]>>({
    kind: "loading",
  });
  const [selectedModelId, setSelectedModelId] = useState("gem-1-bulk");
  const [kind, setKind] = useState<Kind>("baseline");
  const [seed, setSeed] = useState(42);
  const [samplingStrategy, setSamplingStrategy] = useState("mean estimation");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [selectedRun, setSelectedRun] = useState<SimulationRun | null>(null);

  const selectedCaps = useMemo(() => {
    if (models.kind !== "ok") {
      return null;
    }
    return (
      models.data.items.find((m) => m.model_id === selectedModelId)
        ?.capabilities ?? null
    );
  }, [models, selectedModelId]);

  const refreshRuns = useCallback(async (): Promise<void> => {
    setRuns({ kind: "loading" });
    try {
      const result = await listSimulations(apiBase, projectId, auth);
      if (result.items.length === 0) {
        setRuns({ kind: "empty" });
      } else {
        setRuns({ kind: "ok", data: result.items });
      }
    } catch (error) {
      setRuns({
        kind: "error",
        message:
          error instanceof Error ? error.message : "Failed to load simulations",
      });
    }
  }, [apiBase, authLoadKey, projectId]);

  useEffect(() => {
    if (authLoadKey === "loading") {
      return;
    }
    async function bootstrap(): Promise<void> {
      try {
        const status = await getTranscriptomicIntegration(apiBase, auth);
        setIntegration({
          kind: "ok",
          data: {
            active_mode: status.active_mode,
            integration_enabled: status.integration_enabled,
            warning: status.warning,
            official_api_key_env: status.official_api_key_env,
          },
        });
      } catch (error) {
        setIntegration({
          kind: "error",
          message:
            error instanceof Error
              ? error.message
              : "Integration status failed",
        });
      }

      try {
        const modelList = await listSimulationModels(apiBase, projectId, auth);
        setModels({ kind: "ok", data: modelList });
        if (modelList.items[0]) {
          const first = modelList.items[0].model_id;
          setSelectedModelId(first);
          setKind(kindForModel(first));
        }
      } catch (error) {
        setModels({
          kind: "error",
          message:
            error instanceof Error ? error.message : "Failed to load models",
        });
      }

      await refreshRuns();
    }
    void bootstrap();
  }, [apiBase, authLoadKey, projectId, refreshRuns, auth]);

  useEffect(() => {
    if (authLoadKey === "loading") {
      return;
    }
    if (!selectedRunId) {
      setSelectedRun(null);
      return;
    }
    const runId = selectedRunId;
    let cancelled = false;
    async function load(): Promise<void> {
      try {
        const run = await getSimulation(
          apiBase,
          projectId,
          runId,
          auth,
        );
        if (!cancelled) {
          setSelectedRun(run);
        }
        if (
          !cancelled &&
          (run.status === "queued" || run.status === "running")
        ) {
          window.setTimeout(() => {
            void load();
          }, 1000);
        }
      } catch {
        if (!cancelled) {
          setSelectedRun(null);
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [apiBase, authLoadKey, projectId, selectedRunId]);

  async function onSubmit(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setSubmitting(true);
    setFormError(null);
    try {
      const query = defaultQuery(kind);
      if ("seed" in query) {
        query.seed = seed;
      }
      if ("sampling_strategy" in query) {
        query.sampling_strategy = samplingStrategy;
      }
      const payload: SimulationCreate = {
        model_id: selectedModelId,
        kind,
        query,
        request_metadata: { source: "guided_ui" },
        expected_gene_order:
          kind === "reference_conditioned" || kind === "predict_metadata"
            ? MOCK_GENE_ORDER
            : null,
      };
      const run = await createSimulation(apiBase, projectId, auth, payload);
      setSelectedRunId(run.id);
      setSelectedRun(run);
      await refreshRuns();
    } catch (error) {
      setFormError(
        error instanceof Error ? error.message : "Simulation failed",
      );
    } finally {
      setSubmitting(false);
    }
  }

  const modeLabel =
    integration.kind === "ok" ? integration.data.active_mode : "unknown";

  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-50 px-6 py-12">
      <div className="mx-auto max-w-3xl space-y-8">
        <header className="space-y-2">
          <p className="text-sm text-teal-300/80 space-x-3">
            <Link href="/projects" className="hover:underline">
              Projects
            </Link>
            <Link
              href={`/projects/${projectId}/candidates`}
              className="hover:underline"
            >
              Candidates
            </Link>
          </p>
          <h1 className="text-3xl font-semibold">Transcriptomic generation</h1>
          <p className="text-zinc-400 text-sm">
            Configure Synthesize Bio / mock transcriptomic generation. Outputs
            are always labeled generated — never observed measurements.
            Differential expression is not run here.
          </p>
        </header>

        <section
          className="rounded border border-amber-800/60 bg-amber-950/30 p-4 space-y-2"
          data-testid="generated-data-warning"
        >
          <p className="text-amber-200 font-medium">Generated-data warning</p>
          <p className="text-sm text-amber-100/80">
            {integration.kind === "ok"
              ? integration.data.warning
              : "Generated transcriptomic data is model-estimated, not observed experimental measurements."}
          </p>
          <p className="text-xs text-zinc-400" data-testid="active-mode">
            Active mode: <span className="text-zinc-200">{modeLabel}</span>
            {integration.kind === "ok" && (
              <>
                {" "}
                · credentials env:{" "}
                <code className="text-zinc-300">
                  {integration.data.official_api_key_env}
                </code>
              </>
            )}
          </p>
        </section>

        <StatusPanel
          kind={
            integration.kind === "loading" || models.kind === "loading"
              ? "loading"
              : integration.kind === "error"
                ? "error"
                : models.kind === "error"
                  ? "error"
                  : "ok"
          }
          errorMessage={
            integration.kind === "error"
              ? integration.message
              : models.kind === "error"
                ? models.message
                : undefined
          }
        >
          {modeLabel === "disabled" ? (
            <p className="text-zinc-400" data-testid="integration-disabled">
              Integration is disabled. Set{" "}
              <code>TRANSCRIPTOMIC_GENERATION_ENABLED=true</code> and{" "}
              <code>TRANSCRIPTOMIC_GENERATION_MODE=mock</code> (or{" "}
              <code>live</code> with <code>SYNTHESIZE_API_KEY</code>) to enable.
            </p>
          ) : (
            <form
              onSubmit={onSubmit}
              className="space-y-3 rounded border border-zinc-800 p-4"
              data-testid="simulation-create-form"
            >
              <h2 className="text-lg font-medium">Simulation configuration</h2>
              <label className="block space-y-1 text-sm">
                <span className="text-zinc-400">Model</span>
                <select
                  className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                  value={selectedModelId}
                  data-testid="model-selector"
                  onChange={(e) => {
                    const next = e.target.value;
                    setSelectedModelId(next);
                    const nextKind = kindForModel(next);
                    setKind(nextKind);
                    if (next.includes("sc") && !next.includes("bulk")) {
                      setSamplingStrategy("mean estimation");
                    }
                  }}
                >
                  {models.kind === "ok" &&
                    models.data.items.map((model) => (
                      <option key={model.model_id} value={model.model_id}>
                        {model.display_name} ({model.model_id})
                      </option>
                    ))}
                </select>
              </label>

              {selectedCaps && (
                <div
                  className="rounded border border-zinc-800 bg-zinc-900/50 p-3 text-xs text-zinc-400 space-y-1"
                  data-testid="model-capabilities"
                >
                  <p>
                    Modality: {selectedCaps.modality} · Family:{" "}
                    {selectedCaps.family}
                  </p>
                  <p>
                    Sampling:{" "}
                    {selectedCaps.supported_sampling_strategies.join(", ")}
                  </p>
                  <p>
                    Reference counts required:{" "}
                    {selectedCaps.requires_reference_counts ? "yes" : "no"} ·
                    Conditioning:{" "}
                    {selectedCaps.supports_conditioning ? "yes" : "no"}
                  </p>
                </div>
              )}

              <label className="block space-y-1 text-sm">
                <span className="text-zinc-400">Request kind</span>
                <select
                  className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                  value={kind}
                  data-testid="kind-selector"
                  onChange={(e) => setKind(e.target.value as Kind)}
                >
                  <option value="baseline">
                    Baseline (metadata → expression)
                  </option>
                  <option value="reference_conditioned">
                    Reference-conditioned (counts + metadata → expression)
                  </option>
                  <option value="predict_metadata">Predict metadata</option>
                </select>
              </label>

              {(kind === "baseline" || kind === "reference_conditioned") && (
                <label className="block space-y-1 text-sm">
                  <span className="text-zinc-400">Sampling strategy</span>
                  <select
                    className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                    value={samplingStrategy}
                    data-testid="sampling-strategy"
                    onChange={(e) => setSamplingStrategy(e.target.value)}
                  >
                    {(
                      selectedCaps?.supported_sampling_strategies ?? [
                        "mean estimation",
                        "sample generation",
                      ]
                    ).map((strategy) => (
                      <option key={strategy} value={strategy}>
                        {strategy}
                      </option>
                    ))}
                  </select>
                </label>
              )}

              <label className="block space-y-1 text-sm">
                <span className="text-zinc-400">Seed</span>
                <input
                  type="number"
                  className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                  value={seed}
                  onChange={(e) => setSeed(Number(e.target.value))}
                  data-testid="simulation-seed"
                />
              </label>

              {formError && (
                <p
                  className="text-sm text-red-300"
                  data-testid="simulation-form-error"
                >
                  {formError}
                </p>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="rounded bg-teal-700 px-4 py-2 text-sm font-medium hover:bg-teal-600 disabled:opacity-50"
                data-testid="simulation-submit"
              >
                {submitting ? "Submitting…" : "Run generation"}
              </button>
            </form>
          )}
        </StatusPanel>

        <section className="space-y-3">
          <h2 className="text-lg font-medium">Runs</h2>
          <StatusPanel
            kind={runs.kind === "ok" ? "ok" : runs.kind}
            emptyMessage="No simulation runs yet."
            errorMessage={runs.kind === "error" ? runs.message : undefined}
          >
            {runs.kind === "ok" && (
              <ul className="space-y-2" data-testid="simulation-run-list">
                {runs.data.map((run) => (
                  <li key={run.id}>
                    <button
                      type="button"
                      className="w-full rounded border border-zinc-800 px-3 py-2 text-left text-sm hover:border-zinc-600"
                      data-testid="simulation-run-item"
                      onClick={() => setSelectedRunId(run.id)}
                    >
                      <span className="text-zinc-200">{run.model_id}</span>{" "}
                      <span className="text-zinc-500">· {run.kind}</span>{" "}
                      <span className="text-teal-300/90">{run.status}</span>{" "}
                      {run.mode_label && (
                        <span className="text-amber-300/90">
                          · {run.mode_label}
                        </span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </StatusPanel>
        </section>

        {selectedRun && (
          <section
            className="space-y-3 rounded border border-zinc-800 p-4"
            data-testid="simulation-detail"
          >
            <h2 className="text-lg font-medium">Job progress & provenance</h2>
            <p className="text-sm" data-testid="run-status">
              Status:{" "}
              <span className="text-teal-300">{selectedRun.status}</span>
              {selectedRun.mode_label && (
                <>
                  {" "}
                  · Label:{" "}
                  <span className="text-amber-300">
                    {selectedRun.mode_label}
                  </span>
                </>
              )}
            </p>
            {selectedRun.error_message && (
              <p className="text-sm text-red-300" data-testid="run-failure">
                Failure: {selectedRun.error_message}
              </p>
            )}
            {selectedRun.warning && (
              <p
                className="text-sm text-amber-200/90"
                data-testid="run-warning"
              >
                {selectedRun.warning}
              </p>
            )}
            <dl
              className="grid grid-cols-1 gap-2 text-sm text-zinc-400 sm:grid-cols-2"
              data-testid="provenance-panel"
            >
              <div>
                <dt className="text-zinc-500">Model ID</dt>
                <dd className="text-zinc-200">
                  {selectedRun.provenance.model_id}
                </dd>
              </div>
              <div>
                <dt className="text-zinc-500">Package version</dt>
                <dd className="text-zinc-200">
                  {selectedRun.provenance.package_version ?? "—"}
                </dd>
              </div>
              <div>
                <dt className="text-zinc-500">Request hash</dt>
                <dd className="break-all font-mono text-xs text-zinc-300">
                  {selectedRun.provenance.request_hash}
                </dd>
              </div>
              <div>
                <dt className="text-zinc-500">Provider mode</dt>
                <dd className="text-zinc-200">
                  {selectedRun.provenance.provider_mode}
                </dd>
              </div>
              <div>
                <dt className="text-zinc-500">Evidence kind</dt>
                <dd className="text-zinc-200">
                  {selectedRun.provenance.evidence_kind}
                </dd>
              </div>
              <div>
                <dt className="text-zinc-500">Seed</dt>
                <dd className="text-zinc-200">
                  {selectedRun.provenance.seed ?? "—"}
                </dd>
              </div>
            </dl>
            <div className="space-y-1">
              <p className="text-sm text-zinc-400">
                Download raw / normalized outputs
              </p>
              <ul className="space-y-1 text-sm">
                {selectedRun.output_artifacts.map((artifact) => (
                  <li key={artifact.id}>
                    <button
                      type="button"
                      className="text-teal-300 hover:underline"
                      data-testid="artifact-download"
                      onClick={() => {
                        void (async () => {
                          const url = simulationArtifactDownloadUrl(
                            apiBase,
                            projectId,
                            selectedRun.id,
                            artifact.id,
                          );
                          const headers: Record<string, string> = {
                            "X-Organization-Id": auth.organizationId,
                          };
                          if (auth.mode === "development") {
                            headers.Authorization = `Bearer dev:${auth.email}`;
                          } else if (auth.csrfToken) {
                            headers["X-CSRF-Token"] = auth.csrfToken;
                          }
                          const response = await fetch(url, {
                            credentials:
                              auth.mode === "oidc" ? "include" : undefined,
                            headers,
                          });
                          if (!response.ok) {
                            setFormError(`Download failed: HTTP ${response.status}`);
                            return;
                          }
                          const blob = await response.blob();
                          const objectUrl = URL.createObjectURL(blob);
                          const anchor = document.createElement("a");
                          anchor.href = objectUrl;
                          anchor.download = `${artifact.is_raw_provider_response ? "raw" : "normalized"}-${artifact.id}.json`;
                          anchor.click();
                          URL.revokeObjectURL(objectUrl);
                        })();
                      }}
                    >
                      {artifact.is_raw_provider_response
                        ? "Raw provider response"
                        : "Normalized output"}{" "}
                      ({artifact.content_hash.slice(0, 12)}…)
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
