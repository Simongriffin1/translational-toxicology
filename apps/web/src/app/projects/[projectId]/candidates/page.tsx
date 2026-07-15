"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { candidateCreateSchema, type CandidateRead } from "@hss/contracts";
import { StatusPanel } from "@/components/StatusPanel";
import { createCandidate, listCandidates, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";

const MODALITIES = [
  "small_molecule",
  "antibody",
  "protein",
  "peptide",
  "oligonucleotide",
  "cell_therapy",
  "gene_therapy",
  "other",
] as const;

export default function CandidatesPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const [state, setState] = useState<LoadState<CandidateRead[]>>({
    kind: "loading",
  });
  const [name, setName] = useState("");
  const [modality, setModality] =
    useState<(typeof MODALITIES)[number]>("small_molecule");
  const [indicationText, setIndicationText] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  async function refresh(): Promise<void> {
    setState({ kind: "loading" });
    try {
      const result = await listCandidates(apiBase, projectId, auth);
      if (result.items.length === 0) {
        setState({ kind: "empty" });
      } else {
        setState({ kind: "ok", data: result.items });
      }
    } catch (error) {
      setState({
        kind: "error",
        message:
          error instanceof Error ? error.message : "Failed to load candidates",
      });
    }
  }

  useEffect(() => {
    void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  async function onCreate(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      const payload = candidateCreateSchema.parse({
        name,
        modality,
        intended_indication: indicationText.trim()
          ? {
              original_user_text: indicationText.trim(),
              mapping_status: "unresolved",
            }
          : undefined,
      });
      await createCandidate(apiBase, projectId, auth, payload);
      setName("");
      setIndicationText("");
      await refresh();
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Create failed");
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-50 px-6 py-12">
      <div className="mx-auto max-w-3xl space-y-8">
        <header className="space-y-2">
          <p className="text-sm text-teal-300/80 space-x-3">
            <Link href="/projects" className="hover:underline">
              Projects
            </Link>
            <Link
              href={`/projects/${projectId}`}
              className="hover:underline"
            >
              Overview
            </Link>
            <Link
              href={`/projects/${projectId}/experiments`}
              className="hover:underline"
            >
              Experiments
            </Link>
            <Link
              href={`/projects/${projectId}/simulations/new`}
              className="hover:underline"
            >
              New run
            </Link>
            <Link
              href={`/projects/${projectId}/ontology-mappings`}
              className="hover:underline"
            >
              Unresolved ontology
            </Link>
            <Link
              href={`/projects/${projectId}/experiment-definitions/new`}
              className="hover:underline"
            >
              New experiment
            </Link>
            <Link
              href={`/projects/${projectId}/simulations`}
              className="hover:underline"
            >
              Simulations
            </Link>
            <Link
              href={`/projects/${projectId}/evidence`}
              className="hover:underline"
            >
              Evidence
            </Link>
            <Link
              href={`/projects/${projectId}/datasets`}
              className="hover:underline"
            >
              Datasets
            </Link>
          </p>
          <h1 className="text-3xl font-semibold">Candidates</h1>
          <p className="text-zinc-400 text-sm">
            Guided entry — no LLM parser. Free text indications stay unresolved
            until mapped.
          </p>
        </header>

        <form
          onSubmit={onCreate}
          className="space-y-3 rounded border border-zinc-800 p-4"
          data-testid="candidate-create-form"
        >
          <h2 className="text-lg font-medium">Create candidate</h2>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Name</span>
            <input
              required
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={name}
              onChange={(e) => setName(e.target.value)}
              data-testid="candidate-name"
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Modality</span>
            <select
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={modality}
              onChange={(e) =>
                setModality(e.target.value as (typeof MODALITIES)[number])
              }
              data-testid="candidate-modality"
            >
              {MODALITIES.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">
              Intended indication (user text → unresolved mapping)
            </span>
            <input
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={indicationText}
              onChange={(e) => setIndicationText(e.target.value)}
              placeholder="e.g. autoimmune disease"
            />
          </label>
          {formError && <p className="text-sm text-red-300">{formError}</p>}
          <button
            type="submit"
            disabled={saving}
            className="rounded bg-teal-700 px-4 py-2 text-sm font-medium disabled:opacity-50"
          >
            {saving ? "Saving…" : "Create candidate"}
          </button>
        </form>

        <section className="space-y-3" aria-live="polite">
          <StatusPanel
            kind={state.kind === "ok" ? "ok" : state.kind}
            emptyMessage="No candidates in this project yet."
            errorMessage={state.kind === "error" ? state.message : undefined}
          >
            {state.kind === "ok" && (
              <ul className="space-y-2">
                {state.data.map((candidate) => (
                  <li key={candidate.id}>
                    <Link
                      href={`/projects/${projectId}/candidates/${candidate.id}`}
                      className="block rounded border border-zinc-800 px-4 py-3 hover:border-teal-700"
                      data-testid="candidate-link"
                    >
                      <span className="font-medium">{candidate.name}</span>
                      <span className="ml-2 text-sm text-zinc-500">
                        {candidate.modality}
                      </span>
                    </Link>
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
