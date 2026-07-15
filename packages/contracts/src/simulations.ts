import { z } from "zod";

export const transcriptomicModeSchema = z.enum(["disabled", "mock", "live"]);

export const simulationKindSchema = z.enum([
  "baseline",
  "reference_conditioned",
  "predict_metadata",
]);

export const modelCapabilitiesSchema = z.object({
  model_id: z.string(),
  family: z.string(),
  modality: z.string(),
  supported_sampling_strategies: z.array(z.string()),
  supports_seed: z.boolean(),
  supports_deterministic_latents: z.boolean(),
  supports_total_count: z.boolean(),
  supports_fixed_total_count: z.boolean(),
  supports_conditioning: z.boolean(),
  requires_reference_counts: z.boolean(),
  documented_query_fields: z.array(z.string()),
  notes: z.array(z.string()).default([]),
});

export const modelInfoSchema = z.object({
  model_id: z.string(),
  display_name: z.string(),
  modality: z.string(),
  family: z.string(),
  capabilities: modelCapabilitiesSchema.nullable().optional(),
});

export const modelListResponseSchema = z.object({
  items: z.array(modelInfoSchema),
  active_mode: transcriptomicModeSchema,
  integration_enabled: z.boolean(),
  warning: z.string(),
});

export const simulationCreateSchema = z.object({
  model_id: z.string().min(1),
  kind: simulationKindSchema,
  query: z.record(z.string(), z.unknown()),
  request_metadata: z.record(z.string(), z.unknown()).default({}),
  expected_gene_order: z.array(z.string()).nullable().optional(),
});

export const provenanceSchema = z.object({
  model_id: z.string(),
  package_version: z.string().nullable(),
  request_hash: z.string(),
  provider_mode: z.string(),
  mode_label: z.string().nullable(),
  evidence_kind: z.string(),
  sampling_strategy: z.string().nullable().optional(),
  seed: z.number().nullable().optional(),
  deterministic_latents: z.boolean().nullable().optional(),
  conditioning: z.array(z.string()).nullable().optional(),
  warning: z.string().nullable().optional(),
  extras: z.record(z.string(), z.unknown()).default({}),
});

export const simulationRunSchema = z.object({
  id: z.string().uuid(),
  simulation_request_id: z.string().uuid(),
  project_id: z.string().uuid(),
  organization_id: z.string().uuid(),
  status: z.string(),
  provider_mode: z.string(),
  model_id: z.string(),
  kind: z.string(),
  package_version: z.string().nullable(),
  mode_label: z.string().nullable(),
  evidence_kind: z.string(),
  warning: z.string().nullable(),
  error_message: z.string().nullable(),
  request_hash: z.string(),
  started_at: z.string().nullable(),
  finished_at: z.string().nullable(),
  latency_ms: z.number().nullable(),
  provenance: provenanceSchema,
  provider_jobs: z.array(
    z.object({
      id: z.string().uuid(),
      status: z.string(),
      attempts: z.number(),
      progress: z.number().nullable(),
      last_error: z.string().nullable(),
      created_at: z.string(),
      updated_at: z.string(),
    }),
  ),
  expression_artifacts: z.array(z.record(z.string(), z.unknown())),
  input_artifacts: z.array(z.record(z.string(), z.unknown())),
  output_artifacts: z.array(
    z.object({
      id: z.string().uuid(),
      content_hash: z.string(),
      storage_key: z.string(),
      media_type: z.string().nullable().optional(),
      is_raw_provider_response: z.boolean().nullable().optional(),
    }),
  ),
  active_mode: z.string(),
  generated_data_warning: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
});

export const simulationRunListSchema = z.object({
  items: z.array(simulationRunSchema),
  active_mode: z.string(),
  integration_enabled: z.boolean(),
});

export const integrationStatusSchema = z.object({
  integration_enabled: z.boolean(),
  active_mode: transcriptomicModeSchema,
  credentials_configured: z.boolean(),
  official_api_key_env: z.string(),
  api_key_alias_env: z.string(),
  warning: z.string(),
});

export type SimulationCreate = z.infer<typeof simulationCreateSchema>;
export type SimulationRun = z.infer<typeof simulationRunSchema>;
export type ModelListResponse = z.infer<typeof modelListResponseSchema>;
