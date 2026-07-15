"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  evidenceCreateSchema,
  type ClaimNature,
  type EvidenceRead,
  type EvidenceType,
} from "@hss/contracts";
import { ClaimNatureBadge } from "@/components/ClaimNatureBadge";
import { StatusPanel } from "@/components/StatusPanel";
import { createEvidence, listEvidence, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";

const EVIDENCE_TYPES: EvidenceType[] = [
  "publication",
  "regulatory_document",
  "public_dataset",
  "internal_experiment",
  "animal_finding",
  "in_vitro_finding",
  "clinical_observation",
  "user_note",
  "model_output",
  "generated_dataset",
];

const CLAIM_NATURES: ClaimNature[] = [
  "observed",
  "generated",
  "inferred",
  "external_assertion",
  "user_supplied_claim",
];

export default function EvidencePage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const [state, setState] = useState<LoadState<EvidenceRead[]>>({ kind: "loading" });
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [citation, setCitation] = useState("");
  const [evidenceType, setEvidenceType] = useState<EvidenceType>("user_note");
  const [claimNature, setClaimNature] = useState<ClaimNature>("user_supplied_claim");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  async function refresh(): Promise<void> {
    setState({ kind: "loading" });
    try {
      const result = await listEvidence(apiBase, projectId, auth);
      if (result.items.length === 0) {
        setState({ kind: "empty" });
      } else {
        setState({ kind: "ok", data: result.items });
      }
    } catch (error) {
      setState({
        kind: "error",
        message: error instanceof Error ? error.message : "Failed to load evidence",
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
      const payload = evidenceCreateSchema.parse({
        title,
        summary: summary.trim() || null,
        citation: citation.trim() || null,
        evidence_type: evidenceType,
        claim_nature: claimNature,
      });
      await createEvidence(apiBase, projectId, auth, payload);
      setTitle("");
      setSummary("");
      setCitation("");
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
            <Link href={`/projects/${projectId}/candidates`} className="hover:underline">
              Candidates
            </Link>
            <Link href={`/projects/${projectId}/datasets`} className="hover:underline">
              Datasets
            </Link>
          </p>
          <h1 className="text-3xl font-semibold">Evidence</h1>
          <p className="text-zinc-400 text-sm">
            Every record requires a claim nature. Research use only — not clinical safety.
          </p>
        </header>

        <form
          onSubmit={onCreate}
          className="space-y-3 rounded border border-zinc-800 p-4"
          data-testid="evidence-create-form"
        >
          <h2 className="text-lg font-medium">Register evidence</h2>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Title</span>
            <input
              required
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              data-testid="evidence-title"
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Evidence type</span>
            <select
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={evidenceType}
              onChange={(e) => setEvidenceType(e.target.value as EvidenceType)}
              data-testid="evidence-type"
            >
              {EVIDENCE_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Claim nature (required)</span>
            <select
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={claimNature}
              onChange={(e) => setClaimNature(e.target.value as ClaimNature)}
              data-testid="evidence-claim-nature"
            >
              {CLAIM_NATURES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Summary</span>
            <textarea
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              rows={3}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span className="text-zinc-400">Citation</span>
            <input
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={citation}
              onChange={(e) => setCitation(e.target.value)}
            />
          </label>
          {formError && <p className="text-sm text-red-300">{formError}</p>}
          <button
            type="submit"
            disabled={saving}
            className="rounded bg-teal-700 px-4 py-2 text-sm font-medium disabled:opacity-50"
            data-testid="evidence-create-submit"
          >
            {saving ? "Saving…" : "Create evidence"}
          </button>
        </form>

        <section className="space-y-3" aria-live="polite">
          <StatusPanel
            kind={state.kind === "ok" ? "ok" : state.kind}
            emptyMessage="No evidence recorded in this project yet."
            errorMessage={state.kind === "error" ? state.message : undefined}
          >
            {state.kind === "ok" && (
              <ul className="space-y-2" data-testid="evidence-list">
                {state.data.map((item) => (
                  <li
                    key={item.id}
                    className="rounded border border-zinc-800 px-4 py-3 space-y-1"
                    data-testid="evidence-item"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{item.title}</span>
                      <ClaimNatureBadge claimNature={item.claim_nature} />
                    </div>
                    <p className="text-sm text-zinc-500">{item.evidence_type}</p>
                    {item.summary && <p className="text-sm text-zinc-400">{item.summary}</p>}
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
