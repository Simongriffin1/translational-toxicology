"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AuthenticatedCsvDownload } from "@/components/AuthenticatedCsvDownload";
import { ClaimNatureBadge } from "@/components/ClaimNatureBadge";
import { ProjectShell } from "@/components/ProjectShell";
import { RunNav } from "@/components/RunNav";
import { StatusPanel } from "@/components/StatusPanel";
import { getAnalysisRun, startAnalysisRun, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";
import type { AnalysisRunRead } from "@hss/contracts";

export default function RunSummaryPage() {
  const params = useParams<{ projectId: string; runId: string }>();
  const { projectId, runId } = params;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const [state, setState] = useState<LoadState<AnalysisRunRead>>({
    kind: "loading",
  });
  const [starting, setStarting] = useState(false);

  async function refresh(): Promise<void> {
    setState({ kind: "loading" });
    try {
      const run = await getAnalysisRun(apiBase, projectId, runId, auth);
      setState({ kind: "ok", data: run });
    } catch (error) {
      setState({
        kind: "error",
        message: error instanceof Error ? error.message : "Failed to load run",
      });
    }
  }

  useEffect(() => {
    void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [apiBase, projectId, runId]);

  async function onStart(): Promise<void> {
    setStarting(true);
    try {
      const run = await startAnalysisRun(apiBase, projectId, runId, auth);
      setState({ kind: "ok", data: run });
    } catch (error) {
      setState({
        kind: "error",
        message: error instanceof Error ? error.message : "Start failed",
      });
    } finally {
      setStarting(false);
    }
  }

  return (
    <ProjectShell
      projectId={projectId}
      title="Analysis run"
      subtitle="Immutable completed results. Reruns create a new version."
    >
      <RunNav
        projectId={projectId}
        runId={runId}
        runMode={state.kind === "ok" ? state.data.run_mode : undefined}
      />
      <StatusPanel
        kind={state.kind === "ok" ? "ok" : state.kind}
        emptyMessage="Run not found."
        errorMessage={state.kind === "error" ? state.message : undefined}
      >
        {state.kind === "ok" ? (
          <dl
            className="grid gap-3 text-sm sm:grid-cols-2"
            data-testid="run-summary"
          >
            {[
              ["Status", state.data.status],
              ["Run mode", state.data.run_mode],
              ["Version", String(state.data.version)],
              ["Immutable", state.data.immutable ? "yes" : "no"],
              ["Candidates", state.data.candidate_ids.join(", ") || "—"],
              ["Experiment", state.data.experiment_definition_id ?? "—"],
              [
                "Datasets",
                state.data.dataset_version_ids.join(", ") || "—",
              ],
              ["Simulation", state.data.simulation_run_id ?? "—"],
              ["Model", `${state.data.model_name ?? "—"} @ ${state.data.model_version ?? "—"}`],
              ["Pipeline", state.data.pipeline_version],
              ["Uncertainty", state.data.uncertainty_status],
              [
                "Composition",
                `observed=${String(state.data.evidence_composition.observed_n ?? 0)}, generated=${String(state.data.evidence_composition.generated_n ?? 0)}`,
              ],
              ["Seed", state.data.seed == null ? "—" : String(state.data.seed)],
            ].map(([label, value]) => (
              <div key={label} className="border-b border-zinc-800 pb-2">
                <dt className="text-zinc-500">{label}</dt>
                <dd className="font-medium">{value}</dd>
              </div>
            ))}
            <div className="sm:col-span-2 border-b border-zinc-800 pb-2">
              <dt className="text-zinc-500">Claim natures in run</dt>
              <dd className="mt-1 flex flex-wrap gap-2">
                {(
                  (state.data.evidence_composition.labels as string[] | undefined) ??
                  []
                ).map((label) => (
                  <ClaimNatureBadge key={label} claimNature={label} />
                ))}
              </dd>
            </div>
            <div className="sm:col-span-2 border-b border-zinc-800 pb-2">
              <dt className="text-zinc-500">Warnings</dt>
              <dd>
                {state.data.warnings.length === 0
                  ? "None"
                  : state.data.warnings.map((w, i) => (
                      <p key={i} className="text-amber-200/90">
                        {String(w)}
                      </p>
                    ))}
              </dd>
            </div>
            <div className="sm:col-span-2 border-b border-zinc-800 pb-2">
              <dt className="text-zinc-500">Reproducibility</dt>
              <dd>
                <pre className="overflow-auto rounded bg-zinc-900 p-2 text-xs">
                  {JSON.stringify(
                    {
                      input_hashes: state.data.input_hashes,
                      output_hashes: state.data.output_hashes,
                      processing_steps: state.data.processing_steps,
                      reproducibility: state.data.reproducibility,
                    },
                    null,
                    2,
                  )}
                </pre>
              </dd>
            </div>
            <div className="sm:col-span-2 space-y-2">
              <p className="text-zinc-500">Downloads / audit</p>
              {state.data.status === "pending" &&
              state.data.run_mode === "REAL_ANALYSIS" ? (
                <button
                  type="button"
                  className="rounded bg-teal-700 px-3 py-1.5 text-sm disabled:opacity-50"
                  disabled={starting}
                  onClick={() => void onStart()}
                  data-testid="start-run"
                >
                  {starting ? "Starting…" : "Start real analysis pipeline"}
                </button>
              ) : null}
              <ul className="flex flex-wrap gap-3 text-teal-300">
                {state.data.available_tables.map((table) => (
                  <li key={table}>
                    <AuthenticatedCsvDownload
                      projectId={projectId}
                      runId={runId}
                      tableName={table}
                    />
                  </li>
                ))}
                <li>
                  <Link href="/admin/audit" className="hover:underline">
                    Audit trail
                  </Link>
                </li>
                <li>
                  <Link
                    href={`/projects/${projectId}/runs/${runId}/report`}
                    className="hover:underline"
                  >
                    Research report
                  </Link>
                </li>
              </ul>
              <p className="text-xs text-zinc-500">{state.data.claim_boundary}</p>
            </div>
          </dl>
        ) : null}
      </StatusPanel>
    </ProjectShell>
  );
}
