"use client";

import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { AuthenticatedCsvDownload } from "@/components/AuthenticatedCsvDownload";
import { ProjectShell } from "@/components/ProjectShell";
import { RunNav } from "@/components/RunNav";
import { ScientificTable } from "@/components/ScientificTable";
import { StatusPanel } from "@/components/StatusPanel";
import { getAnalysisSection, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth, useAuthLoadKey } from "@/components/AuthProvider";
import type { AnalysisSectionResponse } from "@hss/contracts";

export type RunSectionViewProps = {
  section: string;
  title: string;
  tableName?: string;
  rowPath?: string;
  rowHeaders?: string[];
  claimNatureKey?: string;
};

export function RunSectionView({
  section,
  title,
  tableName,
  rowPath,
  rowHeaders,
  claimNatureKey,
}: RunSectionViewProps) {
  const params = useParams<{ projectId: string; runId: string }>();
  const { projectId, runId } = params;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const authLoadKey = useAuthLoadKey();
  const [state, setState] = useState<LoadState<AnalysisSectionResponse>>({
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
        const payload = await getAnalysisSection(
          apiBase,
          projectId,
          runId,
          section,
          auth,
        );
        if (cancelled) return;
        if (payload.empty || payload.payload == null) {
          setState({ kind: "empty" });
        } else {
          setState({ kind: "ok", data: payload });
        }
      } catch (error) {
        if (!cancelled) {
          setState({
            kind: "error",
            message:
              error instanceof Error ? error.message : "Failed to load section",
          });
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [apiBase, authLoadKey, projectId, runId, section]);

  const rows = useMemo(() => {
    if (state.kind !== "ok" || !state.data.payload || !rowPath) {
      return [];
    }
    const value = state.data.payload[rowPath];
    if (!Array.isArray(value)) return [];
    return value as Array<Record<string, unknown>>;
  }, [state, rowPath]);

  return (
    <ProjectShell projectId={projectId} title={title}>
      <RunNav projectId={projectId} runId={runId} />
      <StatusPanel
        kind={state.kind === "ok" ? "ok" : state.kind}
        emptyMessage={`${title} not available for this run (empty, failed, or partial).`}
        errorMessage={state.kind === "error" ? state.message : undefined}
      >
        {state.kind === "ok" && state.data.payload ? (
          <div className="space-y-4" data-testid={`section-${section}`}>
            <p className="text-xs text-zinc-500">{state.data.claim_boundary}</p>
            {typeof state.data.payload.caveat === "string" ? (
              <p className="rounded border border-amber-900/50 bg-amber-950/30 px-3 py-2 text-sm text-amber-100">
                {state.data.payload.caveat}
              </p>
            ) : null}
            {typeof state.data.payload.result_id === "string" ? (
              <p className="text-xs text-zinc-400">
                Result ID:{" "}
                <code className="text-zinc-200">
                  {state.data.payload.result_id}
                </code>
              </p>
            ) : null}
            {rowHeaders && rows.length > 0 ? (
              <ScientificTable
                headers={rowHeaders}
                rows={rows}
                claimNatureKey={claimNatureKey}
                caption={`${title} table`}
              />
            ) : (
              <pre className="overflow-auto rounded border border-zinc-800 bg-zinc-900 p-3 text-xs">
                {JSON.stringify(state.data.payload, null, 2)}
              </pre>
            )}
            {tableName ? (
              <AuthenticatedCsvDownload
                projectId={projectId}
                runId={runId}
                tableName={tableName}
              />
            ) : null}
          </div>
        ) : null}
      </StatusPanel>
    </ProjectShell>
  );
}
