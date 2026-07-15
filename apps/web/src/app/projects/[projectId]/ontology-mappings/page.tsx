"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { StatusPanel } from "@/components/StatusPanel";
import { listUnresolvedOntologyMappings, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";

type Item = {
  id: string;
  entity_type: string;
  original_user_text: string;
  mapping_status: string;
  display_label: string;
};

export default function UnresolvedOntologyPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const [state, setState] = useState<LoadState<Item[]>>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    async function load(): Promise<void> {
      setState({ kind: "loading" });
      try {
        const result = await listUnresolvedOntologyMappings(
          apiBase,
          projectId,
          auth,
        );
        if (cancelled) return;
        if (result.items.length === 0) {
          setState({ kind: "empty" });
        } else {
          setState({ kind: "ok", data: result.items });
        }
      } catch (error) {
        if (!cancelled) {
          setState({
            kind: "error",
            message:
              error instanceof Error
                ? error.message
                : "Failed to load mappings",
          });
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
    // auth is a stable module constant for development UI
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [apiBase, projectId]);

  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-50 px-6 py-12">
      <div className="mx-auto max-w-3xl space-y-8">
        <header className="space-y-2">
          <p className="text-sm text-teal-300/80">
            <Link
              href={`/projects/${projectId}/candidates`}
              className="hover:underline"
            >
              Back to candidates
            </Link>
          </p>
          <h1 className="text-3xl font-semibold">
            Unresolved ontology mappings
          </h1>
          <p className="text-zinc-400 text-sm">
            Free text is never silently treated as a canonical ontology value.
          </p>
        </header>

        <section aria-live="polite">
          <StatusPanel
            kind={state.kind === "ok" ? "ok" : state.kind}
            emptyMessage="No unresolved mappings for this organization."
            errorMessage={state.kind === "error" ? state.message : undefined}
          >
            {state.kind === "ok" && (
              <ul className="space-y-2" data-testid="unresolved-list">
                {state.data.map((item) => (
                  <li
                    key={`${item.entity_type}-${item.id}`}
                    className="rounded border border-zinc-800 px-4 py-3 text-sm"
                  >
                    <p className="font-medium">
                      {item.entity_type}: {item.display_label}
                    </p>
                    <p className="text-zinc-500">
                      original: {item.original_user_text} · status:{" "}
                      {item.mapping_status}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </StatusPanel>
        </section>
      </div>
    </main>
  );
}
