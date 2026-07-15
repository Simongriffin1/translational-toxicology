import {
  adminModelListSchema,
  analysisRunCreateSchema,
  analysisRunListResponseSchema,
  analysisRunReadSchema,
  analysisSectionResponseSchema,
  auditEventListSchema,
  candidateListResponseSchema,
  candidateReadSchema,
  datasetListResponseSchema,
  datasetWizardCreateResponseSchema,
  evidenceListResponseSchema,
  evidenceReadSchema,
  integrationStatusSchema,
  modelListResponseSchema,
  previewResponseSchema,
  problemsResponseSchema,
  provenanceResponseSchema,
  reportHtmlResponseSchema,
  simulationCreateSchema,
  simulationRunListSchema,
  simulationRunSchema,
  validationStatusResponseSchema,
  type AnalysisRunCreate,
  type CandidateCreate,
  type DatasetCreate,
  type EvidenceCreate,
  type ExperimentDefinitionCreate,
  type SimulationCreate,
  unresolvedOntologyListSchema,
} from "@hss/contracts";

/** @deprecated Use AppAuth — retained for Playwright helpers. */
export type DevAuth = {
  email: string;
  organizationId: string;
};

export type AppAuth =
  | {
      mode: "development";
      email: string;
      organizationId: string;
    }
  | {
      mode: "oidc";
      organizationId: string;
      csrfToken?: string;
    };

export type LoadState<T> =
  | { kind: "loading" }
  | { kind: "empty" }
  | { kind: "error"; message: string }
  | { kind: "ok"; data: T };

function authHeaders(auth: AppAuth, json = true): HeadersInit {
  const headers: Record<string, string> = {
    "X-Organization-Id": auth.organizationId,
  };
  if (json) {
    headers["Content-Type"] = "application/json";
  }
  if (auth.mode === "development") {
    headers.Authorization = `Bearer dev:${auth.email}`;
    return headers;
  }
  if (auth.csrfToken) {
    headers["X-CSRF-Token"] = auth.csrfToken;
  }
  return headers;
}

function fetchCredentials(auth: AppAuth): RequestCredentials | undefined {
  return auth.mode === "oidc" ? "include" : undefined;
}

async function parseError(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (typeof body === "object" && body !== null && "detail" in body) {
      return JSON.stringify((body as { detail: unknown }).detail);
    }
  } catch {
    /* ignore */
  }
  return `HTTP ${response.status}`;
}

export async function listCandidates(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof candidateListResponseSchema.parse>> {
  const response = await fetch(`${apiBase}/projects/${projectId}/candidates`, {
    credentials: fetchCredentials(auth),
    headers: authHeaders(auth),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return candidateListResponseSchema.parse(await response.json());
}

export async function createCandidate(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
  payload: CandidateCreate,
): Promise<ReturnType<typeof candidateReadSchema.parse>> {
  const response = await fetch(`${apiBase}/projects/${projectId}/candidates`, {
    method: "POST",
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return candidateReadSchema.parse(await response.json());
}

export async function getCandidate(
  apiBase: string,
  projectId: string,
  candidateId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof candidateReadSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/candidates/${candidateId}`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return candidateReadSchema.parse(await response.json());
}

export async function updateCandidate(
  apiBase: string,
  projectId: string,
  candidateId: string,
  auth: AppAuth,
  payload: Record<string, unknown>,
): Promise<ReturnType<typeof candidateReadSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/candidates/${candidateId}`,
    {
      method: "PATCH",
      credentials: fetchCredentials(auth), headers: authHeaders(auth),
      body: JSON.stringify(payload),
    },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return candidateReadSchema.parse(await response.json());
}

export async function assignTarget(
  apiBase: string,
  projectId: string,
  candidateId: string,
  auth: AppAuth,
  payload: Record<string, unknown>,
): Promise<{ unrecognized_identifier: boolean }> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/candidates/${candidateId}/targets`,
    {
      method: "POST",
      credentials: fetchCredentials(auth), headers: authHeaders(auth),
      body: JSON.stringify(payload),
    },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as { unrecognized_identifier: boolean };
}

export async function assignOffTarget(
  apiBase: string,
  projectId: string,
  candidateId: string,
  auth: AppAuth,
  payload: Record<string, unknown>,
): Promise<{ unrecognized_identifier: boolean }> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/candidates/${candidateId}/off-targets`,
    {
      method: "POST",
      credentials: fetchCredentials(auth), headers: authHeaders(auth),
      body: JSON.stringify(payload),
    },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as { unrecognized_identifier: boolean };
}

export async function createExperimentDefinition(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
  payload: ExperimentDefinitionCreate,
): Promise<unknown> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/experiment-definitions`,
    {
      method: "POST",
      credentials: fetchCredentials(auth), headers: authHeaders(auth),
      body: JSON.stringify(payload),
    },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function listUnresolvedOntologyMappings(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof unresolvedOntologyListSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/ontology-mappings/unresolved`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return unresolvedOntologyListSchema.parse(await response.json());
}

export async function createProject(
  apiBase: string,
  auth: AppAuth,
  name: string,
): Promise<{ id: string; name: string }> {
  const response = await fetch(`${apiBase}/projects`, {
    method: "POST",
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
    body: JSON.stringify({ name, development_stage: "discovery" }),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as { id: string; name: string };
}

export async function listProjects(
  apiBase: string,
  auth: AppAuth,
): Promise<{ items: Array<{ id: string; name: string }> }> {
  const response = await fetch(`${apiBase}/projects`, {
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as {
    items: Array<{ id: string; name: string }>;
  };
}

export async function getTranscriptomicIntegration(
  apiBase: string,
  auth: AppAuth,
): Promise<ReturnType<typeof integrationStatusSchema.parse>> {
  const response = await fetch(`${apiBase}/integrations/transcriptomic`, {
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return integrationStatusSchema.parse(await response.json());
}

export async function listSimulationModels(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof modelListResponseSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/simulations/models`,
    {
      credentials: fetchCredentials(auth), headers: authHeaders(auth),
    },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return modelListResponseSchema.parse(await response.json());
}

export async function listSimulations(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof simulationRunListSchema.parse>> {
  const response = await fetch(`${apiBase}/projects/${projectId}/simulations`, {
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return simulationRunListSchema.parse(await response.json());
}

export async function createSimulation(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
  payload: SimulationCreate,
): Promise<ReturnType<typeof simulationRunSchema.parse>> {
  const body = simulationCreateSchema.parse(payload);
  const response = await fetch(`${apiBase}/projects/${projectId}/simulations`, {
    method: "POST",
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return simulationRunSchema.parse(await response.json());
}

export async function getSimulation(
  apiBase: string,
  projectId: string,
  runId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof simulationRunSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/simulations/${runId}`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return simulationRunSchema.parse(await response.json());
}

export function simulationArtifactDownloadUrl(
  apiBase: string,
  projectId: string,
  runId: string,
  artifactId: string,
): string {
  return `${apiBase}/projects/${projectId}/simulations/${runId}/artifacts/${artifactId}/download`;
}

export async function listEvidence(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof evidenceListResponseSchema.parse>> {
  const response = await fetch(`${apiBase}/projects/${projectId}/evidence`, {
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return evidenceListResponseSchema.parse(await response.json());
}

export async function createEvidence(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
  payload: EvidenceCreate,
): Promise<ReturnType<typeof evidenceReadSchema.parse>> {
  const response = await fetch(`${apiBase}/projects/${projectId}/evidence`, {
    method: "POST",
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return evidenceReadSchema.parse(await response.json());
}

export async function listDatasets(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof datasetListResponseSchema.parse>> {
  const response = await fetch(`${apiBase}/projects/${projectId}/datasets`, {
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return datasetListResponseSchema.parse(await response.json());
}

export async function createDatasetWizard(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
  payload: DatasetCreate,
): Promise<ReturnType<typeof datasetWizardCreateResponseSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/datasets/wizard`,
    {
      method: "POST",
      credentials: fetchCredentials(auth), headers: authHeaders(auth),
      body: JSON.stringify(payload),
    },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return datasetWizardCreateResponseSchema.parse(await response.json());
}

export async function uploadDatasetFiles(
  apiBase: string,
  projectId: string,
  datasetId: string,
  versionId: string,
  auth: AppAuth,
  expressionFile: File,
  metadataFile: File | null,
): Promise<unknown> {
  const form = new FormData();
  form.append("file_kind", "bulk_expression");
  form.append("file", expressionFile);
  if (metadataFile) {
    form.append("metadata_file", metadataFile);
  }
  const response = await fetch(
    `${apiBase}/projects/${projectId}/datasets/${datasetId}/versions/${versionId}/files`,
    {
      method: "POST",
      credentials: fetchCredentials(auth),
      headers: authHeaders(auth, false),
      body: form,
    },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function getDatasetValidation(
  apiBase: string,
  projectId: string,
  datasetId: string,
  versionId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof validationStatusResponseSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/datasets/${datasetId}/versions/${versionId}/validation`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return validationStatusResponseSchema.parse(await response.json());
}

export async function getDatasetProblems(
  apiBase: string,
  projectId: string,
  datasetId: string,
  versionId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof problemsResponseSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/datasets/${datasetId}/versions/${versionId}/problems`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return problemsResponseSchema.parse(await response.json());
}

export async function getSamplePreview(
  apiBase: string,
  projectId: string,
  datasetId: string,
  versionId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof previewResponseSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/datasets/${datasetId}/versions/${versionId}/preview/samples`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return previewResponseSchema.parse(await response.json());
}

export async function getGenePreview(
  apiBase: string,
  projectId: string,
  datasetId: string,
  versionId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof previewResponseSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/datasets/${datasetId}/versions/${versionId}/preview/genes`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return previewResponseSchema.parse(await response.json());
}

export async function getDatasetProvenance(
  apiBase: string,
  projectId: string,
  datasetId: string,
  versionId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof provenanceResponseSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/datasets/${datasetId}/versions/${versionId}/provenance`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return provenanceResponseSchema.parse(await response.json());
}

export async function runAnalysis(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
  kind: "bulk-rna" | "pathways/ora" | "prioritization" | "recommendations",
  payload: Record<string, unknown>,
): Promise<Record<string, unknown>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/analyses/${kind}`,
    {
      method: "POST",
      credentials: fetchCredentials(auth), headers: authHeaders(auth),
      body: JSON.stringify(payload),
    },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as Record<string, unknown>;
}

export async function getProject(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
): Promise<{ id: string; name: string; description: string | null }> {
  const response = await fetch(`${apiBase}/projects/${projectId}`, {
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as {
    id: string;
    name: string;
    description: string | null;
  };
}

export async function listExperimentDefinitions(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
): Promise<{ items: Array<{ id: string; comparator: string | null }> }> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/experiment-definitions`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as {
    items: Array<{ id: string; comparator: string | null }>;
  };
}

export async function listAnalysisRuns(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof analysisRunListResponseSchema.parse>> {
  const response = await fetch(`${apiBase}/projects/${projectId}/runs`, {
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return analysisRunListResponseSchema.parse(await response.json());
}

export async function startAnalysisRun(
  apiBase: string,
  projectId: string,
  runId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof analysisRunReadSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/runs/${runId}/start`,
    {
      method: "POST",
      credentials: fetchCredentials(auth), headers: authHeaders(auth),
    },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return analysisRunReadSchema.parse(await response.json());
}

export async function getAnalysisStages(
  apiBase: string,
  projectId: string,
  runId: string,
  auth: AppAuth,
): Promise<{ items: Array<{ stage_name: string; status: string }> }> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/runs/${runId}/stages`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as {
    items: Array<{ stage_name: string; status: string }>;
  };
}

export async function createAnalysisRun(
  apiBase: string,
  projectId: string,
  auth: AppAuth,
  payload: AnalysisRunCreate,
): Promise<ReturnType<typeof analysisRunReadSchema.parse>> {
  const body = analysisRunCreateSchema.parse(payload);
  const response = await fetch(`${apiBase}/projects/${projectId}/runs`, {
    method: "POST",
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return analysisRunReadSchema.parse(await response.json());
}

export async function getAnalysisRun(
  apiBase: string,
  projectId: string,
  runId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof analysisRunReadSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/runs/${runId}`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return analysisRunReadSchema.parse(await response.json());
}

export async function getAnalysisSection(
  apiBase: string,
  projectId: string,
  runId: string,
  section: string,
  auth: AppAuth,
): Promise<ReturnType<typeof analysisSectionResponseSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/runs/${runId}/sections/${section}`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return analysisSectionResponseSchema.parse(await response.json());
}

export async function getAnalysisReport(
  apiBase: string,
  projectId: string,
  runId: string,
  auth: AppAuth,
): Promise<ReturnType<typeof reportHtmlResponseSchema.parse>> {
  const response = await fetch(
    `${apiBase}/projects/${projectId}/runs/${runId}/report`,
    { credentials: fetchCredentials(auth), headers: authHeaders(auth) },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return reportHtmlResponseSchema.parse(await response.json());
}

export function analysisTableDownloadUrl(
  apiBase: string,
  projectId: string,
  runId: string,
  tableName: string,
): string {
  return `${apiBase}/projects/${projectId}/runs/${runId}/tables/${tableName}`;
}

export async function listAdminModels(
  apiBase: string,
  auth: AppAuth,
): Promise<ReturnType<typeof adminModelListSchema.parse>> {
  const response = await fetch(`${apiBase}/admin/models`, {
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return adminModelListSchema.parse(await response.json());
}

export async function listAdminAudit(
  apiBase: string,
  auth: AppAuth,
  params?: { targetType?: string; targetId?: string },
): Promise<ReturnType<typeof auditEventListSchema.parse>> {
  const qs = new URLSearchParams();
  if (params?.targetType) qs.set("target_type", params.targetType);
  if (params?.targetId) qs.set("target_id", params.targetId);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  const response = await fetch(`${apiBase}/admin/audit${suffix}`, {
    credentials: fetchCredentials(auth), headers: authHeaders(auth),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return auditEventListSchema.parse(await response.json());
}
