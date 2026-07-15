"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { StatusPanel } from "@/components/StatusPanel";
import { runAnalysis, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";

type AnalysisKind =
  | "bulk-rna"
  | "pathways/ora"
  | "prioritization"
  | "recommendations";

export default function AnalysesPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const [kind, setKind] = useState<AnalysisKind>("recommendations");
  const [state, setState] = useState<LoadState<Record<string, unknown>>>({
    kind: "empty",
  });

  async function onRun(): Promise<void> {
    setState({ kind: "loading" });
    try {
      let payload: Record<string, unknown>;
      if (kind === "bulk-rna") {
        payload = {
          design: "observed_only",
          matrix_kind: "raw_counts",
          gene_ids: ["G1", "G2", "G3"],
          samples: [
            { sample_id: "c1", group: "control", evidence_kind: "observed" },
            { sample_id: "c2", group: "control", evidence_kind: "observed" },
            { sample_id: "t1", group: "treated", evidence_kind: "observed" },
            { sample_id: "t2", group: "treated", evidence_kind: "observed" },
          ],
          counts: [
            [100, 110, 400, 420],
            [200, 190, 210, 205],
            [50, 55, 60, 58],
          ],
        };
      } else if (kind === "pathways/ora") {
        payload = {
          foreground: ["GENE_A", "GENE_B"],
          universe: ["GENE_A", "GENE_B", "GENE_C", "GENE_D"],
          filter_description: "demo gene list",
        };
      } else if (kind === "prioritization") {
        payload = {
          tissue_id: "liver",
          pathway_id: "demo",
          components: {
            perturbation_magnitude: 0.7,
            replicate_consistency: 0.6,
            uncertainty_penalty: 0.3,
          },
          evidence_kinds: ["observed"],
          ood_status: "none",
          minimum_evidence_met: true,
        };
      } else {
        payload = {
          context: {
            dose_response_uncertain: true,
            transcriptomic_only: true,
            generated_only_evidence: false,
          },
        };
      }
      const result = await runAnalysis(apiBase, projectId, auth, kind, payload);
      setState({ kind: "ok", data: result });
    } catch (error) {
      setState({
        kind: "error",
        message: error instanceof Error ? error.message : "Analysis failed",
      });
    }
  }

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-8">
      <Link href={`/projects/${projectId}`} className="text-sm underline">
        Back to project
      </Link>
      <h1 className="text-2xl font-semibold">Analyses</h1>
      <p className="text-sm text-neutral-700">
        Research-use molecular hypotheses and prioritization only. Not a clinical
        toxicity probability or safety verdict. Pathway enrichment is not proof of
        toxicity.
      </p>
      <label className="block text-sm">
        Analysis
        <select
          className="mt-1 block w-full border p-2"
          value={kind}
          onChange={(event) => setKind(event.target.value as AnalysisKind)}
        >
          <option value="recommendations">Experiment recommendations</option>
          <option value="prioritization">Molecular safety-prioritization</option>
          <option value="bulk-rna">Bulk RNA demo DE</option>
          <option value="pathways/ora">Pathway ORA</option>
        </select>
      </label>
      <button
        type="button"
        className="rounded bg-neutral-900 px-4 py-2 text-white"
        onClick={() => void onRun()}
      >
        Run analysis
      </button>
      <StatusPanel
        kind={state.kind}
        emptyMessage="Select an analysis and run. Demo payloads use small synthetic fixtures."
        errorMessage={state.kind === "error" ? state.message : undefined}
      >
        {state.kind === "ok" ? (
          <pre className="overflow-auto rounded border bg-neutral-50 p-3 text-xs">
            {JSON.stringify(state.data, null, 2)}
          </pre>
        ) : null}
      </StatusPanel>
    </main>
  );
}
