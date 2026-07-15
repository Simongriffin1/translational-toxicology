"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { ProjectShell } from "@/components/ProjectShell";
import { StatusPanel } from "@/components/StatusPanel";
import { createAnalysisRun, startAnalysisRun, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";
import type { AnalysisRunRead } from "@hss/contracts";

/**
 * Creates an AnalysisRun. Mode selector: fictional demo packaging vs real pipeline.
 */
export default function NewSimulationPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const router = useRouter();
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const [runMode, setRunMode] = useState<"FICTIONAL_DEMO" | "REAL_ANALYSIS">(
    "FICTIONAL_DEMO",
  );
  const [includeGenerated, setIncludeGenerated] = useState(true);
  const [outcome, setOutcome] = useState<
    "succeeded" | "partial" | "failed" | "empty"
  >("succeeded");
  const [datasetVersionId, setDatasetVersionId] = useState("");
  const [treatmentGroup, setTreatmentGroup] = useState("treated");
  const [comparatorGroup, setComparatorGroup] = useState("control");
  const [confirmed, setConfirmed] = useState(false);
  const [state, setState] = useState<LoadState<AnalysisRunRead>>({
    kind: "empty",
  });
  const [saving, setSaving] = useState(false);

  async function onCreate(): Promise<void> {
    setSaving(true);
    setState({ kind: "loading" });
    try {
      const isReal = runMode === "REAL_ANALYSIS";
      const run = await createAnalysisRun(apiBase, projectId, auth, {
        run_mode: runMode,
        outcome: isReal ? "pending" : outcome,
        include_generated: includeGenerated,
        model_name: isReal ? "hss-real-analysis" : "hss-demo-analysis",
        model_version: isReal ? "pipeline-v1" : "demo-v1",
        pipeline_version: "hss-pipeline-v1",
        candidate_ids: [],
        dataset_version_ids: isReal && datasetVersionId ? [datasetVersionId] : [],
        analysis_configuration: isReal
          ? {
              treatment_group: treatmentGroup,
              comparator_group: comparatorGroup,
              group_column: "group",
              sample_id_column: "sample_id",
              design: "observed_only" as const,
              matrix_kind: "raw_counts" as const,
              pathway_method: "ora" as const,
              pathway_adj_p_threshold: 0.1,
              include_ai: false,
              sample_include: [],
              sample_exclude: [],
              recommendation_context: {},
              confirmed,
              tissue_id: "unspecified",
            }
          : undefined,
      });
      const finalRun =
        isReal && run.status === "pending"
          ? await startAnalysisRun(apiBase, projectId, run.id, auth)
          : run;
      setState({ kind: "ok", data: finalRun });
      router.push(`/projects/${projectId}/runs/${finalRun.id}`);
    } catch (error) {
      setState({
        kind: "error",
        message: error instanceof Error ? error.message : "Create failed",
      });
    } finally {
      setSaving(false);
    }
  }

  const realMode = runMode === "REAL_ANALYSIS";

  return (
    <ProjectShell
      projectId={projectId}
      title="New simulation / analysis run"
      subtitle="Choose FICTIONAL_DEMO packaging or REAL_ANALYSIS against a validated dataset version."
    >
      {runMode === "FICTIONAL_DEMO" ? (
        <div
          className="rounded border border-amber-700/60 bg-amber-950/40 p-3 text-sm text-amber-100"
          role="status"
          data-testid="demo-fixture-banner"
        >
          <strong>FICTIONAL DEMO</strong> — Gene-level results are synthetic
          packaging only. They are <em>not</em> differential expression of linked
          datasets.
        </div>
      ) : (
        <div
          className="rounded border border-teal-800 bg-teal-950/40 p-3 text-sm text-teal-100"
          role="status"
          data-testid="real-analysis-banner"
        >
          <strong>REAL ANALYSIS</strong> — Requires a validated dataset version
          ID and confirmed design. Engines run via the analysis pipeline (inline
          in dev/test).
        </div>
      )}
      <p className="text-sm text-zinc-400">
        For interactive mock generation, use{" "}
        <Link
          href={`/projects/${projectId}/simulations`}
          className="text-teal-300 hover:underline"
        >
          Simulations
        </Link>
        .
      </p>
      <form
        className="max-w-lg space-y-4 rounded border border-zinc-800 p-4"
        onSubmit={(event) => {
          event.preventDefault();
          void onCreate();
        }}
        data-testid="new-run-form"
      >
        <label className="block space-y-1 text-sm">
          <span className="text-zinc-400">Run mode</span>
          <select
            className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
            value={runMode}
            onChange={(e) =>
              setRunMode(e.target.value as "FICTIONAL_DEMO" | "REAL_ANALYSIS")
            }
            data-testid="run-mode"
          >
            <option value="FICTIONAL_DEMO">FICTIONAL_DEMO</option>
            <option value="REAL_ANALYSIS">REAL_ANALYSIS</option>
          </select>
        </label>
        {!realMode ? (
          <>
            <label className="block space-y-1 text-sm">
              <span className="text-zinc-400">Outcome</span>
              <select
                className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                value={outcome}
                onChange={(e) =>
                  setOutcome(
                    e.target.value as
                      | "succeeded"
                      | "partial"
                      | "failed"
                      | "empty",
                  )
                }
                data-testid="run-outcome"
              >
                <option value="succeeded">Succeeded (complete)</option>
                <option value="partial">Partial</option>
                <option value="failed">Failed</option>
                <option value="empty">Empty sections</option>
              </select>
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={includeGenerated}
                onChange={(e) => setIncludeGenerated(e.target.checked)}
                data-testid="include-generated"
              />
              Include generated samples (clearly labeled)
            </label>
          </>
        ) : (
          <>
            <label className="block space-y-1 text-sm">
              <span className="text-zinc-400">Dataset version ID</span>
              <input
                className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2 font-mono text-xs"
                value={datasetVersionId}
                onChange={(e) => setDatasetVersionId(e.target.value)}
                placeholder="Paste DatasetVersion UUID"
                required
                data-testid="dataset-version-id"
              />
            </label>
            <label className="block space-y-1 text-sm">
              <span className="text-zinc-400">Treatment group label</span>
              <input
                className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                value={treatmentGroup}
                onChange={(e) => setTreatmentGroup(e.target.value)}
                data-testid="treatment-group"
              />
            </label>
            <label className="block space-y-1 text-sm">
              <span className="text-zinc-400">Comparator group label</span>
              <input
                className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                value={comparatorGroup}
                onChange={(e) => setComparatorGroup(e.target.value)}
                data-testid="comparator-group"
              />
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => setConfirmed(e.target.checked)}
                data-testid="confirm-design"
              />
              I confirm treatment/comparator design for this dataset
            </label>
          </>
        )}
        <button
          type="submit"
          disabled={saving || (realMode && (!datasetVersionId || !confirmed))}
          className="rounded bg-teal-700 px-4 py-2 text-sm font-medium disabled:opacity-50"
          data-testid="create-run"
        >
          {saving ? "Creating…" : "Create analysis run"}
        </button>
      </form>
      <StatusPanel
        kind={state.kind === "ok" ? "ok" : state.kind}
        emptyMessage="Choose options and create a run."
        errorMessage={state.kind === "error" ? state.message : undefined}
      />
    </ProjectShell>
  );
}
