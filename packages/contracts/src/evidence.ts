import { z } from "zod";

export const claimNatureSchema = z.enum([
  "observed",
  "generated",
  "inferred",
  "external_assertion",
  "user_supplied_claim",
]);

export const evidenceTypeSchema = z.enum([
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
]);

export const datasetValidationStatusSchema = z.enum([
  "pending",
  "validating",
  "passed",
  "passed_with_flags",
  "failed",
]);

export const evidenceCreateSchema = z.object({
  evidence_type: evidenceTypeSchema,
  claim_nature: claimNatureSchema,
  title: z.string().min(1).max(512),
  summary: z.string().optional().nullable(),
  source_uri: z.string().optional().nullable(),
  citation: z.string().optional().nullable(),
  dataset_id: z.string().uuid().optional().nullable(),
});

export const evidenceReadSchema = z.object({
  id: z.string().uuid(),
  project_id: z.string().uuid(),
  organization_id: z.string().uuid(),
  evidence_type: evidenceTypeSchema,
  claim_nature: claimNatureSchema,
  title: z.string(),
  summary: z.string().nullable(),
  source_uri: z.string().nullable(),
  citation: z.string().nullable(),
  dataset_id: z.string().uuid().nullable(),
  file_artifact_id: z.string().uuid().nullable(),
  provenance: z.record(z.string(), z.unknown()),
  created_at: z.string(),
});

export const evidenceListResponseSchema = z.object({
  items: z.array(evidenceReadSchema),
});

export const datasetCreateSchema = z.object({
  name: z.string().min(1).max(255),
  description: z.string().optional().nullable(),
  claim_nature: claimNatureSchema.default("observed"),
  evidence_type: evidenceTypeSchema.default("public_dataset"),
});

export const datasetVersionReadSchema = z.object({
  id: z.string().uuid(),
  dataset_id: z.string().uuid(),
  version_number: z.number().int(),
  status: z.enum(["draft", "validated", "rejected", "archived"]),
  validation_status: datasetValidationStatusSchema,
  orientation_inferred: z.string().nullable(),
  orientation_confidence: z.number().nullable(),
  orientation_rationale: z.string().nullable(),
  n_samples: z.number().int().nullable(),
  n_genes: z.number().int().nullable(),
  provenance: z.record(z.string(), z.unknown()),
  created_at: z.string(),
});

export const datasetReadSchema = z.object({
  id: z.string().uuid(),
  project_id: z.string().uuid(),
  organization_id: z.string().uuid(),
  name: z.string(),
  description: z.string().nullable(),
  claim_nature: claimNatureSchema,
  evidence_type: evidenceTypeSchema,
  latest_version: datasetVersionReadSchema.nullable(),
  created_at: z.string(),
});

export const datasetListResponseSchema = z.object({
  items: z.array(datasetReadSchema),
});

export const datasetWizardCreateResponseSchema = z.object({
  dataset: datasetReadSchema,
  version: datasetVersionReadSchema,
});

export const qualityIssueSchema = z.object({
  id: z.string().uuid(),
  code: z.string(),
  severity: z.enum(["reject", "flag", "info"]),
  message: z.string(),
  details: z.record(z.string(), z.unknown()),
});

export const validationStatusResponseSchema = z.object({
  dataset_id: z.string().uuid(),
  version_id: z.string().uuid(),
  validation_status: datasetValidationStatusSchema,
  status: z.enum(["draft", "validated", "rejected", "archived"]),
  orientation_inferred: z.string().nullable(),
  orientation_confidence: z.number().nullable(),
  orientation_rationale: z.string().nullable(),
  n_samples: z.number().int().nullable(),
  n_genes: z.number().int().nullable(),
  issues: z.array(qualityIssueSchema),
});

export const problemsResponseSchema = z.object({
  items: z.array(qualityIssueSchema),
});

export const previewResponseSchema = z.object({
  items: z.array(z.string()),
  total: z.number().int().nullable().optional(),
});

export const provenanceResponseSchema = z.object({
  dataset_id: z.string().uuid(),
  version_id: z.string().uuid(),
  claim_nature: claimNatureSchema,
  evidence_type: evidenceTypeSchema,
  provenance: z.record(z.string(), z.unknown()),
  transformations: z.array(z.record(z.string(), z.unknown())),
  file_hashes: z.array(z.string()),
});

export type ClaimNature = z.infer<typeof claimNatureSchema>;
export type EvidenceType = z.infer<typeof evidenceTypeSchema>;
export type EvidenceCreate = z.infer<typeof evidenceCreateSchema>;
export type EvidenceRead = z.infer<typeof evidenceReadSchema>;
export type DatasetCreate = z.infer<typeof datasetCreateSchema>;
export type DatasetRead = z.infer<typeof datasetReadSchema>;
export type ValidationStatusResponse = z.infer<
  typeof validationStatusResponseSchema
>;
export type ProvenanceResponse = z.infer<typeof provenanceResponseSchema>;
