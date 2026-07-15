"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ScientificTable } from "@/components/ScientificTable";
import { StatusPanel } from "@/components/StatusPanel";
import { listAdminModels, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth, useAuthLoadKey } from "@/components/AuthProvider";

type ModelRow = {
  provider_name: string;
  provider_mode: string;
  model_id: string;
  family: string;
  modality: string;
  is_enabled: string;
};

export default function AdminModelsPage() {
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const authLoadKey = useAuthLoadKey();
  const [state, setState] = useState<LoadState<ModelRow[]>>({ kind: "loading" });

  useEffect(() => {
    if (authLoadKey === "loading") {
      return;
    }
    let cancelled = false;
    async function load(): Promise<void> {
      setState({ kind: "loading" });
      try {
        const result = await listAdminModels(apiBase, auth);
        if (cancelled) return;
        if (result.items.length === 0) {
          setState({ kind: "empty" });
        } else {
          setState({
            kind: "ok",
            data: result.items.map((item) => ({
              provider_name: item.provider_name,
              provider_mode: item.provider_mode,
              model_id: item.model_id,
              family: item.family,
              modality: item.modality,
              is_enabled: item.is_enabled ? "yes" : "no",
            })),
          });
        }
      } catch (error) {
        if (!cancelled) {
          setState({
            kind: "error",
            message:
              error instanceof Error ? error.message : "Failed to load models",
          });
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [apiBase, authLoadKey]);

  return (
    <main className="min-h-screen bg-zinc-950 px-6 py-10 text-zinc-50">
      <div className="mx-auto max-w-5xl space-y-6">
        <header className="space-y-2">
          <p className="text-sm text-teal-300/80 space-x-3">
            <Link href="/projects" className="hover:underline">
              Projects
            </Link>
            <Link href="/admin/audit" className="hover:underline">
              Audit
            </Link>
          </p>
          <h1 className="text-3xl font-semibold">Model registry</h1>
          <p className="text-sm text-zinc-400">
            Registered transcriptomic generation models (provider mode and
            enablement). Research-use only.
          </p>
        </header>
        <StatusPanel
          kind={state.kind === "ok" ? "ok" : state.kind}
          emptyMessage="No model versions registered yet. Seed or enable mock providers."
          errorMessage={state.kind === "error" ? state.message : undefined}
        >
          {state.kind === "ok" ? (
            <ScientificTable
              headers={[
                "provider_name",
                "provider_mode",
                "model_id",
                "family",
                "modality",
                "is_enabled",
              ]}
              rows={state.data}
              caption="Models"
            />
          ) : null}
        </StatusPanel>
      </div>
    </main>
  );
}
