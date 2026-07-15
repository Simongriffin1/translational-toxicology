"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { experimentDefinitionCreateSchema } from "@hss/contracts";
import { createExperimentDefinition } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";

export default function NewExperimentDefinitionPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const [name, setName] = useState("Liver bulk RNA-seq");
  const [comparator, setComparator] = useState("vehicle");
  const [speciesText, setSpeciesText] = useState("human");
  const [tissueText, setTissueText] = useState("liver");
  const [timePoint, setTimePoint] = useState("24");
  const [doseAmount, setDoseAmount] = useState("10");
  const [status, setStatus] = useState<"idle" | "loading" | "ok" | "error">(
    "idle",
  );
  const [detail, setDetail] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setStatus("loading");
    setDetail(null);
    try {
      const payload = experimentDefinitionCreateSchema.parse({
        name,
        comparator: comparator.trim() || null,
        assay: "bulk_rna_seq",
        sequencing_type: "illumina",
        time_point_hours: Number(timePoint),
        duration_hours: Number(timePoint),
        sample_count: 6,
        organism: speciesText,
        species: {
          original_user_text: speciesText,
          mapping_status: "unresolved",
        },
        tissue: {
          original_user_text: tissueText,
          mapping_status: "unresolved",
        },
        dose: { amount: Number(doseAmount), unit: "uM" },
        metadata_provenance: { source: "guided_ui" },
      });
      const result = await createExperimentDefinition(
        apiBase,
        projectId,
        auth,
        payload,
      );
      setStatus("ok");
      setDetail(JSON.stringify(result));
    } catch (error) {
      setStatus("error");
      setDetail(error instanceof Error ? error.message : "Create failed");
    }
  }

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
            Create experiment definition
          </h1>
          <p className="text-zinc-400 text-sm">
            Species/tissue free text is stored as unresolved ontology mappings
            (not silently canonicalized). Comparator is required.
          </p>
        </header>

        <form
          onSubmit={onSubmit}
          className="space-y-3 rounded border border-zinc-800 p-4"
          data-testid="experiment-create-form"
        >
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Name</span>
            <input
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Comparator</span>
            <input
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={comparator}
              onChange={(e) => setComparator(e.target.value)}
              data-testid="experiment-comparator"
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Species (user text)</span>
            <input
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={speciesText}
              onChange={(e) => setSpeciesText(e.target.value)}
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Tissue (user text)</span>
            <input
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={tissueText}
              onChange={(e) => setTissueText(e.target.value)}
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Time point (hours)</span>
            <input
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={timePoint}
              onChange={(e) => setTimePoint(e.target.value)}
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Dose (µM)</span>
            <input
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={doseAmount}
              onChange={(e) => setDoseAmount(e.target.value)}
            />
          </label>
          <button
            type="submit"
            disabled={status === "loading"}
            className="rounded bg-teal-700 px-4 py-2 text-sm font-medium disabled:opacity-50"
          >
            {status === "loading" ? "Saving…" : "Create experiment definition"}
          </button>
        </form>

        <section aria-live="polite">
          {status === "ok" && (
            <p
              className="text-teal-200 text-sm"
              data-testid="experiment-create-ok"
            >
              Experiment definition created (may include soft validation flags).
            </p>
          )}
          {status === "error" && (
            <p
              className="text-red-300 text-sm"
              data-testid="experiment-create-error"
            >
              {detail}
            </p>
          )}
        </section>
      </div>
    </main>
  );
}
