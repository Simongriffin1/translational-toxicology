"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ProjectShell } from "@/components/ProjectShell";
import { StatusPanel } from "@/components/StatusPanel";
import {
  getProject,
  listAnalysisRuns,
  listCandidates,
  listExperimentDefinitions,
  type LoadState,
} from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth, useAuthLoadKey } from "@/components/AuthProvider";
import type { AnalysisRunSummary } from "@hss/contracts";

type Overview = {
  name: string;
  description: string | null;
  candidateCount: number;
  experimentCount: number;
  runs: AnalysisRunSummary[];
};

export default function ProjectOverviewPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const authLoadKey = useAuthLoadKey();
  const [state, setState] = useState<LoadState<Overview>>({ kind: "loading" });

  useEffect(() => {
    if (authLoadKey === "loading") {
      return;
    }
    let cancelled = false;
    async function load(): Promise<void> {
      setState({ kind: "loading" });
      try {
        const [project, candidates, experiments, runs] = await Promise.all([
          getProject(apiBase, projectId, auth),
          listCandidates(apiBase, projectId, auth),
          listExperimentDefinitions(apiBase, projectId, auth),
          listAnalysisRuns(apiBase, projectId, auth),
        ]);
        if (cancelled) return;
        setState({
          kind: "ok",
          data: {
            name: project.name,
            description: project.description,
            candidateCount: candidates.items.length,
            experimentCount: experiments.items.length,
            runs: runs.items,
          },
        });
      } catch (error) {
        if (cancelled) return;
        setState({
          kind: "error",
          message: error instanceof Error ? error.message : "Failed to load project",
        });
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [apiBase, authLoadKey, projectId]);

  return (
    <ProjectShell
      projectId={projectId}
      title={state.kind === "ok" ? state.data.name : "Project"}
      subtitle="Scientist workflow hub — candidates, evidence, experiments, simulations, and result runs."
    >
      <StatusPanel
        kind={state.kind === "ok" ? "ok" : state.kind}
        emptyMessage="Project not found."
        errorMessage={state.kind === "error" ? state.message : undefined}
      >
        {state.kind === "ok" ? (
          <div className="space-y-8">
            <section className="space-y-2" aria-labelledby="workflow-links">
              <h2 id="workflow-links" className="text-lg font-medium">
                Workflow
              </h2>
              <ul className="grid gap-2 sm:grid-cols-2">
                {[
                  ["Candidates", `/projects/${projectId}/candidates`, `${state.data.candidateCount} registered`],
                  ["Evidence", `/projects/${projectId}/evidence`, "Observed / generated assets"],
                  ["Experiments", `/projects/${projectId}/experiments`, `${state.data.experimentCount} definitions`],
                  ["New simulation", `/projects/${projectId}/simulations/new`, "Generated transcriptomics"],
                  ["Analyses console", `/projects/${projectId}/analyses`, "Ad-hoc DE / pathway / score"],
                ].map(([label, href, meta]) => (
                  <li key={href}>
                    <Link
                      href={href}
                      className="block rounded border border-zinc-800 px-4 py-3 hover:border-teal-700"
                    >
                      <span className="font-medium">{label}</span>
                      <span className="mt-1 block text-xs text-zinc-500">{meta}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>

            <section className="space-y-3" aria-labelledby="runs-heading">
              <div className="flex items-center justify-between gap-3">
                <h2 id="runs-heading" className="text-lg font-medium">
                  Analysis runs
                </h2>
                <Link
                  href={`/projects/${projectId}/simulations/new`}
                  className="text-sm text-teal-300 hover:underline"
                >
                  Start from simulation
                </Link>
              </div>
              {state.data.runs.length === 0 ? (
                <p className="text-sm text-zinc-500" data-testid="status-empty">
                  No result runs yet. Create a demo run from the new-simulation page or analyses flow.
                </p>
              ) : (
                <ul className="space-y-2">
                  {state.data.runs.map((run) => (
                    <li key={run.id}>
                      <Link
                        href={`/projects/${projectId}/runs/${run.id}`}
                        className="block rounded border border-zinc-800 px-4 py-3 hover:border-teal-700"
                        data-testid="run-link"
                      >
                        <span className="font-medium">
                          v{run.version} · {run.status}
                        </span>
                        <span className="ml-2 text-xs text-zinc-500">
                          {run.model_name ?? "no model"} · uncertainty{" "}
                          {run.uncertainty_status}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        ) : null}
      </StatusPanel>
    </ProjectShell>
  );
}
