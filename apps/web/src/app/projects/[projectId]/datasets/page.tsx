"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  datasetCreateSchema,
  type ClaimNature,
  type DatasetRead,
  type EvidenceType,
  type ProvenanceResponse,
  type ValidationStatusResponse,
} from "@hss/contracts";
import { ClaimNatureBadge } from "@/components/ClaimNatureBadge";
import { StatusPanel } from "@/components/StatusPanel";
import {
  createDatasetWizard,
  getDatasetProblems,
  getDatasetProvenance,
  getDatasetValidation,
  getGenePreview,
  getSamplePreview,
  listDatasets,
  uploadDatasetFiles,
  type LoadState,
} from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";

const CLAIM_NATURES: ClaimNature[] = [
  "observed",
  "generated",
  "inferred",
  "external_assertion",
  "user_supplied_claim",
];

const DATASET_EVIDENCE_TYPES: EvidenceType[] = [
  "public_dataset",
  "internal_experiment",
  "generated_dataset",
  "model_output",
];

type WizardStep = "list" | "create" | "upload" | "results";

export default function DatasetsPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const apiBase = getApiBase();
  const auth = useAppAuth();

  const [listState, setListState] = useState<LoadState<DatasetRead[]>>({ kind: "loading" });
  const [step, setStep] = useState<WizardStep>("list");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [claimNature, setClaimNature] = useState<ClaimNature>("observed");
  const [evidenceType, setEvidenceType] = useState<EvidenceType>("public_dataset");
  const [datasetId, setDatasetId] = useState<string | null>(null);
  const [versionId, setVersionId] = useState<string | null>(null);
  const [expressionFile, setExpressionFile] = useState<File | null>(null);
  const [metadataFile, setMetadataFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [validation, setValidation] = useState<ValidationStatusResponse | null>(null);
  const [problems, setProblems] = useState<
    Array<{ code: string; severity: string; message: string }>
  >([]);
  const [samples, setSamples] = useState<string[]>([]);
  const [genes, setGenes] = useState<string[]>([]);
  const [provenance, setProvenance] = useState<ProvenanceResponse | null>(null);
  const [resultsState, setResultsState] = useState<LoadState<null>>({ kind: "ok", data: null });

  async function refreshList(): Promise<void> {
    setListState({ kind: "loading" });
    try {
      const result = await listDatasets(apiBase, projectId, auth);
      if (result.items.length === 0) {
        setListState({ kind: "empty" });
      } else {
        setListState({ kind: "ok", data: result.items });
      }
    } catch (error) {
      setListState({
        kind: "error",
        message: error instanceof Error ? error.message : "Failed to load datasets",
      });
    }
  }

  useEffect(() => {
    void refreshList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  async function onCreateWizard(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      const payload = datasetCreateSchema.parse({
        name,
        description: description.trim() || null,
        claim_nature: claimNature,
        evidence_type: evidenceType,
      });
      const created = await createDatasetWizard(apiBase, projectId, auth, payload);
      setDatasetId(created.dataset.id);
      setVersionId(created.version.id);
      setStep("upload");
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Wizard create failed");
    } finally {
      setBusy(false);
    }
  }

  async function onUpload(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    if (!datasetId || !versionId || !expressionFile) {
      setFormError("Expression file is required");
      return;
    }
    setBusy(true);
    setFormError(null);
    setResultsState({ kind: "loading" });
    try {
      await uploadDatasetFiles(
        apiBase,
        projectId,
        datasetId,
        versionId,
        auth,
        expressionFile,
        metadataFile,
      );
      const [val, probs, samplePreview, genePreview, prov] = await Promise.all([
        getDatasetValidation(apiBase, projectId, datasetId, versionId, auth),
        getDatasetProblems(apiBase, projectId, datasetId, versionId, auth),
        getSamplePreview(apiBase, projectId, datasetId, versionId, auth),
        getGenePreview(apiBase, projectId, datasetId, versionId, auth),
        getDatasetProvenance(apiBase, projectId, datasetId, versionId, auth),
      ]);
      setValidation(val);
      setProblems(probs.items);
      setSamples(samplePreview.items);
      setGenes(genePreview.items);
      setProvenance(prov);
      setResultsState({ kind: "ok", data: null });
      setStep("results");
      await refreshList();
    } catch (error) {
      const message = error instanceof Error ? error.message : "Upload failed";
      setFormError(message);
      setResultsState({ kind: "error", message });
    } finally {
      setBusy(false);
    }
  }

  function openExisting(dataset: DatasetRead): void {
    if (!dataset.latest_version) {
      return;
    }
    setDatasetId(dataset.id);
    setVersionId(dataset.latest_version.id);
    setStep("results");
    setResultsState({ kind: "loading" });
    void (async () => {
      try {
        const [val, probs, samplePreview, genePreview, prov] = await Promise.all([
          getDatasetValidation(
            apiBase,
            projectId,
            dataset.id,
            dataset.latest_version!.id,
            auth,
          ),
          getDatasetProblems(apiBase, projectId, dataset.id, dataset.latest_version!.id, auth),
          getSamplePreview(apiBase, projectId, dataset.id, dataset.latest_version!.id, auth),
          getGenePreview(apiBase, projectId, dataset.id, dataset.latest_version!.id, auth),
          getDatasetProvenance(
            apiBase,
            projectId,
            dataset.id,
            dataset.latest_version!.id,
            auth,
          ),
        ]);
        setValidation(val);
        setProblems(probs.items);
        setSamples(samplePreview.items);
        setGenes(genePreview.items);
        setProvenance(prov);
        setResultsState({ kind: "ok", data: null });
      } catch (error) {
        setResultsState({
          kind: "error",
          message: error instanceof Error ? error.message : "Failed to load validation",
        });
      }
    })();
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
            <Link href={`/projects/${projectId}/evidence`} className="hover:underline">
              Evidence
            </Link>
          </p>
          <h1 className="text-3xl font-semibold">Datasets</h1>
          <p className="text-zinc-400 text-sm">
            Upload wizard validates expression matrices. Orientation is inferred with confidence —
            never silently guessed. No DE in this phase.
          </p>
        </header>

        <div className="flex gap-2">
          <button
            type="button"
            className="rounded border border-zinc-700 px-3 py-1.5 text-sm"
            onClick={() => {
              setStep("list");
              void refreshList();
            }}
          >
            List
          </button>
          <button
            type="button"
            className="rounded bg-teal-700 px-3 py-1.5 text-sm font-medium"
            onClick={() => setStep("create")}
            data-testid="dataset-wizard-start"
          >
            New upload wizard
          </button>
        </div>

        {step === "list" && (
          <section className="space-y-3" aria-live="polite">
            <StatusPanel
              kind={listState.kind === "ok" ? "ok" : listState.kind}
              emptyMessage="No datasets yet. Start the upload wizard."
              errorMessage={listState.kind === "error" ? listState.message : undefined}
            >
              {listState.kind === "ok" && (
                <ul className="space-y-2" data-testid="dataset-list">
                  {listState.data.map((dataset) => (
                    <li key={dataset.id}>
                      <button
                        type="button"
                        className="w-full text-left rounded border border-zinc-800 px-4 py-3 hover:border-teal-700 space-y-1"
                        onClick={() => openExisting(dataset)}
                        data-testid="dataset-item"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-medium">{dataset.name}</span>
                          <ClaimNatureBadge claimNature={dataset.claim_nature} />
                        </div>
                        <p className="text-sm text-zinc-500">
                          {dataset.latest_version?.validation_status ?? "no version"} ·{" "}
                          {dataset.evidence_type}
                        </p>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </StatusPanel>
          </section>
        )}

        {step === "create" && (
          <form
            onSubmit={onCreateWizard}
            className="space-y-3 rounded border border-zinc-800 p-4"
            data-testid="dataset-wizard-form"
          >
            <h2 className="text-lg font-medium">Step 1 — Dataset metadata</h2>
            <label className="block space-y-1 text-sm">
              <span className="text-zinc-400">Name</span>
              <input
                required
                className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                value={name}
                onChange={(e) => setName(e.target.value)}
                data-testid="dataset-name"
              />
            </label>
            <label className="block space-y-1 text-sm">
              <span className="text-zinc-400">Claim nature</span>
              <select
                className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                value={claimNature}
                onChange={(e) => setClaimNature(e.target.value as ClaimNature)}
                data-testid="dataset-claim-nature"
              >
                {CLAIM_NATURES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-1 text-sm">
              <span className="text-zinc-400">Evidence type</span>
              <select
                className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                value={evidenceType}
                onChange={(e) => setEvidenceType(e.target.value as EvidenceType)}
              >
                {DATASET_EVIDENCE_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-1 text-sm">
              <span className="text-zinc-400">Description</span>
              <textarea
                className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </label>
            {formError && <p className="text-sm text-red-300">{formError}</p>}
            <button
              type="submit"
              disabled={busy}
              className="rounded bg-teal-700 px-4 py-2 text-sm font-medium disabled:opacity-50"
            >
              {busy ? "Creating…" : "Continue to upload"}
            </button>
          </form>
        )}

        {step === "upload" && (
          <form
            onSubmit={onUpload}
            className="space-y-3 rounded border border-zinc-800 p-4"
            data-testid="dataset-upload-form"
          >
            <h2 className="text-lg font-medium">Step 2 — Upload files</h2>
            <p className="text-sm text-zinc-500">
              MVP: bulk expression CSV/TSV + optional sample metadata CSV/TSV. JSON experiment
              metadata and h5ad stub interfaces are API-only in this release.
            </p>
            <label className="block space-y-1 text-sm">
              <span className="text-zinc-400">Expression matrix (CSV/TSV)</span>
              <input
                required
                type="file"
                accept=".csv,.tsv,text/csv,text/tab-separated-values"
                className="w-full text-sm"
                onChange={(e) => setExpressionFile(e.target.files?.[0] ?? null)}
                data-testid="dataset-expression-file"
              />
            </label>
            <label className="block space-y-1 text-sm">
              <span className="text-zinc-400">Sample metadata (optional)</span>
              <input
                type="file"
                accept=".csv,.tsv,text/csv,text/tab-separated-values"
                className="w-full text-sm"
                onChange={(e) => setMetadataFile(e.target.files?.[0] ?? null)}
                data-testid="dataset-metadata-file"
              />
            </label>
            {formError && <p className="text-sm text-red-300">{formError}</p>}
            <button
              type="submit"
              disabled={busy}
              className="rounded bg-teal-700 px-4 py-2 text-sm font-medium disabled:opacity-50"
              data-testid="dataset-upload-submit"
            >
              {busy ? "Validating…" : "Upload and validate"}
            </button>
          </form>
        )}

        {step === "results" && (
          <section className="space-y-6" data-testid="dataset-validation-results">
            <StatusPanel
              kind={resultsState.kind === "ok" ? "ok" : resultsState.kind}
              emptyMessage="No validation results."
              errorMessage={resultsState.kind === "error" ? resultsState.message : undefined}
            >
              {resultsState.kind === "ok" && validation && (
                <div className="space-y-6">
                  <div className="rounded border border-zinc-800 p-4 space-y-2">
                    <h2 className="text-lg font-medium">Validation status</h2>
                    {provenance && (
                      <ClaimNatureBadge claimNature={provenance.claim_nature} />
                    )}
                    <p className="text-sm" data-testid="validation-status">
                      Status: <span className="font-medium">{validation.validation_status}</span>
                    </p>
                    <p className="text-sm text-zinc-400">
                      Samples: {validation.n_samples ?? "—"} · Genes: {validation.n_genes ?? "—"}
                    </p>
                    <div
                      className="rounded border border-zinc-700 bg-zinc-900/60 p-3 text-sm space-y-1"
                      data-testid="orientation-inference"
                    >
                      <p className="font-medium text-zinc-200">Matrix orientation inference</p>
                      <p>Inferred: {validation.orientation_inferred ?? "unknown"}</p>
                      <p>
                        Confidence:{" "}
                        {validation.orientation_confidence != null
                          ? validation.orientation_confidence.toFixed(2)
                          : "—"}
                      </p>
                      <p className="text-zinc-400">
                        {validation.orientation_rationale ?? "No rationale recorded."}
                      </p>
                      <p className="text-xs text-amber-200/80">
                        Orientation is not applied automatically; review before analysis.
                      </p>
                    </div>
                  </div>

                  <div className="rounded border border-zinc-800 p-4 space-y-2">
                    <h2 className="text-lg font-medium">Detected problems</h2>
                    {problems.length === 0 ? (
                      <p className="text-sm text-zinc-500" data-testid="problems-empty">
                        No problems recorded.
                      </p>
                    ) : (
                      <ul className="space-y-2 text-sm" data-testid="problems-list">
                        {problems.map((p) => (
                          <li
                            key={`${p.code}-${p.message}`}
                            className="rounded border border-zinc-800 px-3 py-2"
                          >
                            <span className="font-mono text-xs text-teal-300">{p.code}</span>
                            <span className="ml-2 text-zinc-500">{p.severity}</span>
                            <p className="text-zinc-300">{p.message}</p>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="rounded border border-zinc-800 p-4 space-y-2">
                      <h2 className="text-lg font-medium">Sample preview</h2>
                      {samples.length === 0 ? (
                        <p className="text-sm text-zinc-500">No samples.</p>
                      ) : (
                        <ul className="text-sm font-mono text-zinc-300" data-testid="sample-preview">
                          {samples.map((s) => (
                            <li key={s}>{s}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                    <div className="rounded border border-zinc-800 p-4 space-y-2">
                      <h2 className="text-lg font-medium">Gene preview</h2>
                      {genes.length === 0 ? (
                        <p className="text-sm text-zinc-500">No genes.</p>
                      ) : (
                        <ul className="text-sm font-mono text-zinc-300" data-testid="gene-preview">
                          {genes.map((g) => (
                            <li key={g}>{g}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>

                  <div className="rounded border border-zinc-800 p-4 space-y-2" data-testid="provenance-view">
                    <h2 className="text-lg font-medium">Provenance</h2>
                    {provenance ? (
                      <>
                        <p className="text-sm text-zinc-400">
                          Evidence type: {provenance.evidence_type}
                        </p>
                        <p className="text-sm text-zinc-400">
                          File hashes: {provenance.file_hashes.join(", ") || "none"}
                        </p>
                        <pre className="overflow-auto rounded bg-zinc-900 p-3 text-xs text-zinc-400">
                          {JSON.stringify(provenance.provenance, null, 2)}
                        </pre>
                      </>
                    ) : (
                      <p className="text-sm text-zinc-500">No provenance.</p>
                    )}
                  </div>
                </div>
              )}
            </StatusPanel>
          </section>
        )}
      </div>
    </main>
  );
}
