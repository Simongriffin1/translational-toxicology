"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { ScientificTable } from "@/components/ScientificTable";
import { StatusPanel } from "@/components/StatusPanel";
import { listAdminAudit, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth, useAuthLoadKey } from "@/components/AuthProvider";

type AuditRow = {
  created_at: string;
  action: string;
  target_type: string;
  target_id: string;
  actor_user_id: string;
  request_id: string;
};

function AuditInner() {
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const authLoadKey = useAuthLoadKey();
  const search = useSearchParams();
  const targetType = search.get("target_type") ?? undefined;
  const targetId = search.get("target_id") ?? undefined;
  const [state, setState] = useState<LoadState<AuditRow[]>>({ kind: "loading" });

  useEffect(() => {
    if (authLoadKey === "loading") {
      return;
    }
    let cancelled = false;
    async function load(): Promise<void> {
      setState({ kind: "loading" });
      try {
        const result = await listAdminAudit(apiBase, auth, {
          targetType,
          targetId,
        });
        if (cancelled) return;
        if (result.items.length === 0) {
          setState({ kind: "empty" });
        } else {
          setState({
            kind: "ok",
            data: result.items.map((item) => ({
              created_at: item.created_at,
              action: item.action,
              target_type: item.target_type,
              target_id: item.target_id,
              actor_user_id: item.actor_user_id ?? "—",
              request_id: item.request_id ?? "—",
            })),
          });
        }
      } catch (error) {
        if (!cancelled) {
          setState({
            kind: "error",
            message:
              error instanceof Error ? error.message : "Failed to load audit",
          });
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [apiBase, authLoadKey, targetType, targetId]);

  return (
    <StatusPanel
      kind={state.kind === "ok" ? "ok" : state.kind}
      emptyMessage="No audit events for this organization (or filter)."
      errorMessage={state.kind === "error" ? state.message : undefined}
    >
      {state.kind === "ok" ? (
        <ScientificTable
          headers={[
            "created_at",
            "action",
            "target_type",
            "target_id",
            "actor_user_id",
            "request_id",
          ]}
          rows={state.data}
          caption="Org-scoped audit events"
        />
      ) : null}
    </StatusPanel>
  );
}

export default function AdminAuditPage() {
  return (
    <main className="min-h-screen bg-zinc-950 px-6 py-10 text-zinc-50">
      <div className="mx-auto max-w-5xl space-y-6">
        <header className="space-y-2">
          <p className="text-sm text-teal-300/80 space-x-3">
            <Link href="/projects" className="hover:underline">
              Projects
            </Link>
            <Link href="/admin/models" className="hover:underline">
              Models
            </Link>
          </p>
          <h1 className="text-3xl font-semibold">Audit log</h1>
          <p className="text-sm text-zinc-400">
            Organization-isolated audit events. No secrets or raw datasets.
          </p>
        </header>
        <Suspense
          fallback={
            <p className="text-zinc-400" data-testid="status-loading">
              Loading…
            </p>
          }
        >
          <AuditInner />
        </Suspense>
      </div>
    </main>
  );
}
