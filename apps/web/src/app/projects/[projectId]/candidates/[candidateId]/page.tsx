"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import type { CandidateRead } from "@hss/contracts";
import { StatusPanel } from "@/components/StatusPanel";
import {
  assignOffTarget,
  assignTarget,
  getCandidate,
  updateCandidate,
  type LoadState,
} from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";

export default function CandidateDetailPage() {
  const params = useParams<{ projectId: string; candidateId: string }>();
  const { projectId, candidateId } = params;
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const [state, setState] = useState<LoadState<CandidateRead>>({
    kind: "loading",
  });
  const [notes, setNotes] = useState("");
  const [targetId, setTargetId] = useState("JAK1");
  const [offTargetId, setOffTargetId] = useState("CYP3A4");
  const [message, setMessage] = useState<string | null>(null);

  async function refresh(): Promise<void> {
    setState({ kind: "loading" });
    try {
      const candidate = await getCandidate(
        apiBase,
        projectId,
        candidateId,
        auth,
      );
      setState({ kind: "ok", data: candidate });
      setNotes(candidate.notes ?? "");
    } catch (error) {
      setState({
        kind: "error",
        message:
          error instanceof Error ? error.message : "Failed to load candidate",
      });
    }
  }

  useEffect(() => {
    void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId, candidateId]);

  async function onSaveNotes(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setMessage(null);
    try {
      await updateCandidate(apiBase, projectId, candidateId, auth, { notes });
      setMessage("Candidate updated.");
      await refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Update failed");
    }
  }

  async function onAssignTarget(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setMessage(null);
    try {
      const result = await assignTarget(apiBase, projectId, candidateId, auth, {
        identifier: targetId,
        identifier_source: "hgnc",
        mechanism: "inhibitor",
        observation_status: "inferred",
      });
      setMessage(
        result.unrecognized_identifier
          ? "Target assigned and flagged as unrecognized."
          : "Target assigned.",
      );
      await refresh();
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Target assignment failed",
      );
    }
  }

  async function onAssignOffTarget(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setMessage(null);
    try {
      const result = await assignOffTarget(
        apiBase,
        projectId,
        candidateId,
        auth,
        {
          identifier: offTargetId,
          identifier_source: "hgnc",
          mechanism: "inhibitor",
          relationship_type: "suspected",
        },
      );
      setMessage(
        result.unrecognized_identifier
          ? "Off-target assigned and flagged as unrecognized."
          : "Off-target assigned.",
      );
      await refresh();
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Off-target assignment failed",
      );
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
          <h1 className="text-3xl font-semibold">Candidate detail</h1>
        </header>

        <StatusPanel
          kind={state.kind === "ok" ? "ok" : state.kind}
          emptyMessage="Candidate not found."
          errorMessage={state.kind === "error" ? state.message : undefined}
        >
          {state.kind === "ok" && (
            <div className="space-y-6">
              <dl className="grid grid-cols-[10rem_1fr] gap-2 text-sm">
                <dt className="text-zinc-500">Name</dt>
                <dd data-testid="candidate-detail-name">{state.data.name}</dd>
                <dt className="text-zinc-500">Modality</dt>
                <dd>{state.data.modality}</dd>
                <dt className="text-zinc-500">Evidence</dt>
                <dd>{state.data.evidence_status}</dd>
                <dt className="text-zinc-500">Intended targets</dt>
                <dd>{state.data.intended_targets.length}</dd>
                <dt className="text-zinc-500">Off-targets</dt>
                <dd>{state.data.known_off_targets.length}</dd>
              </dl>

              {message && <p className="text-sm text-teal-200">{message}</p>}

              <form
                onSubmit={onSaveNotes}
                className="space-y-2"
                data-testid="candidate-edit-form"
              >
                <h2 className="text-lg font-medium">Edit notes</h2>
                <textarea
                  className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm"
                  rows={3}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
                <button
                  type="submit"
                  className="rounded bg-teal-700 px-4 py-2 text-sm"
                >
                  Save
                </button>
              </form>

              <form
                onSubmit={onAssignTarget}
                className="space-y-2"
                data-testid="target-assign-form"
              >
                <h2 className="text-lg font-medium">Assign intended target</h2>
                <input
                  className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm"
                  value={targetId}
                  onChange={(e) => setTargetId(e.target.value)}
                />
                <button
                  type="submit"
                  className="rounded bg-teal-700 px-4 py-2 text-sm"
                >
                  Assign target
                </button>
              </form>

              <form
                onSubmit={onAssignOffTarget}
                className="space-y-2"
                data-testid="offtarget-assign-form"
              >
                <h2 className="text-lg font-medium">Assign off-target</h2>
                <input
                  className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm"
                  value={offTargetId}
                  onChange={(e) => setOffTargetId(e.target.value)}
                />
                <button
                  type="submit"
                  className="rounded bg-teal-700 px-4 py-2 text-sm"
                >
                  Assign off-target
                </button>
              </form>
            </div>
          )}
        </StatusPanel>
      </div>
    </main>
  );
}
