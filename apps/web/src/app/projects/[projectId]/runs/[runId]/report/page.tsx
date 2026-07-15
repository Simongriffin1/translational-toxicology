"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ProjectShell } from "@/components/ProjectShell";
import { RunNav } from "@/components/RunNav";
import { StatusPanel } from "@/components/StatusPanel";
import {
  getAnalysisReport,
  getAnalysisRun,
  type LoadState,
} from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth, useAuthLoadKey } from "@/components/AuthProvider";
import type { ReportHtmlResponse } from "@hss/contracts";

export default function ReportPage() {
  const params = useParams<{ projectId: string; runId: string }>();
  const { projectId, runId } = params;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const authLoadKey = useAuthLoadKey();
  const [state, setState] = useState<LoadState<ReportHtmlResponse>>({
    kind: "loading",
  });
  const [runMode, setRunMode] = useState<string | undefined>(undefined);

  useEffect(() => {
    if (authLoadKey === "loading") {
      return;
    }
    let cancelled = false;
    async function load(): Promise<void> {
      setState({ kind: "loading" });
      try {
        const [report, run] = await Promise.all([
          getAnalysisReport(apiBase, projectId, runId, auth),
          getAnalysisRun(apiBase, projectId, runId, auth),
        ]);
        if (!cancelled) {
          setRunMode(run.run_mode);
          setState({ kind: "ok", data: report });
        }
      } catch (error) {
        if (!cancelled) {
          setState({
            kind: "error",
            message:
              error instanceof Error ? error.message : "Failed to load report",
          });
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [apiBase, authLoadKey, projectId, runId]);

  return (
    <ProjectShell
      projectId={projectId}
      title="Research report"
      subtitle="HTML sections 1–15. Every claim cites evidence or result IDs. PDF is optional and not required."
    >
      <RunNav projectId={projectId} runId={runId} runMode={runMode} />
      <StatusPanel
        kind={state.kind === "ok" ? "ok" : state.kind}
        emptyMessage="No report for this run."
        errorMessage={state.kind === "error" ? state.message : undefined}
      >
        {state.kind === "ok" ? (
          <div className="space-y-3" data-testid="report-view">
            <p className="text-xs text-zinc-500">
              Sections: {state.data.section_count}. PDF available:{" "}
              {state.data.pdf_available ? "yes" : "no (skipped by design)"}.
            </p>
            <iframe
              title="Analysis research report"
              className="h-[70vh] w-full rounded border border-zinc-700 bg-white"
              srcDoc={state.data.html}
            />
          </div>
        ) : null}
      </StatusPanel>
    </ProjectShell>
  );
}
