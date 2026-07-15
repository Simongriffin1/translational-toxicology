"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ProjectShell } from "@/components/ProjectShell";
import { StatusPanel } from "@/components/StatusPanel";
import { listExperimentDefinitions, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth, useAuthLoadKey } from "@/components/AuthProvider";

type ExperimentItem = { id: string; comparator: string | null };

export default function ExperimentsListPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const authLoadKey = useAuthLoadKey();
  const [state, setState] = useState<LoadState<ExperimentItem[]>>({
    kind: "loading",
  });

  useEffect(() => {
    if (authLoadKey === "loading") {
      return;
    }
    let cancelled = false;
    async function load(): Promise<void> {
      setState({ kind: "loading" });
      try {
        const result = await listExperimentDefinitions(apiBase, projectId, auth);
        if (cancelled) return;
        if (result.items.length === 0) {
          setState({ kind: "empty" });
        } else {
          setState({ kind: "ok", data: result.items });
        }
      } catch (error) {
        if (cancelled) return;
        setState({
          kind: "error",
          message:
            error instanceof Error ? error.message : "Failed to load experiments",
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
      title="Experiments"
      subtitle="Experiment definitions for this project. Create new definitions via the guided form."
    >
      <p className="text-sm">
        <Link
          href={`/projects/${projectId}/experiment-definitions/new`}
          className="text-teal-300 hover:underline"
        >
          New experiment definition
        </Link>
      </p>
      <StatusPanel
        kind={state.kind === "ok" ? "ok" : state.kind}
        emptyMessage="No experiment definitions yet."
        errorMessage={state.kind === "error" ? state.message : undefined}
      >
        {state.kind === "ok" ? (
          <ul className="space-y-2">
            {state.data.map((item) => (
              <li
                key={item.id}
                className="rounded border border-zinc-800 px-4 py-3 text-sm"
              >
                <span className="font-mono text-xs text-zinc-500">{item.id}</span>
                <span className="ml-3">
                  Comparator: {item.comparator ?? "—"}
                </span>
              </li>
            ))}
          </ul>
        ) : null}
      </StatusPanel>
    </ProjectShell>
  );
}
