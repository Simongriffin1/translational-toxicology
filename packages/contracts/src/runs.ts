import { z } from "zod";

export const analysisRunStatusSchema = z.enum([
  "pending",
  "queued",
  "running",
  "succeeded",
  "failed",
  "partial",
  "canceled",
]);

export const analysisRunModeSchema = z.enum([
  "REAL_ANALYSIS",
  "FICTIONAL_DEMO",
  "LEGACY_UNCLASSIFIED",
]);

export const analysisConfigurationSchema = z.object({
  treatment_group: z.string().default("treated"),
  comparator_group: z.string().default("control"),
  group_column: z.string().default("group"),
  sample_id_column: z.string().default("sample_id"),
  batch_column: z.string().nullable().optional(),
  evidence_kind_column: z.string().nullable().optional(),
  design: z
    .enum(["observed_only", "generated_only", "side_by_side", "approved_augmented"])
    .default("observed_only"),
  matrix_kind: z
    .enum(["raw_counts", "normalized", "log_transformed"])
    .default("raw_counts"),
  pathway_method: z.enum(["ora", "ranked"]).default("ora"),
  pathway_adj_p_threshold: z.number().default(0.1),
  msp_components: z.record(z.string(), z.number().nullable()).nullable().optional(),
  tissue_id: z.string().default("unspecified"),
  include_ai: z.boolean().default(false),
  sample_include: z.array(z.string()).default([]),
  sample_exclude: z.array(z.string()).default([]),
  recommendation_context: z.record(z.string(), z.boolean()).default({}),
  confirmed: z.boolean().default(false),
});

export const analysisRunSummarySchema = z.object({
  id: z.string().uuid(),
  project_id: z.string().uuid(),
  organization_id: z.string().uuid(),
  status: z.string(),
  run_mode: z.string(),
  version: z.number().int(),
  version_group_id: z.string().uuid(),
  parent_run_id: z.string().uuid().nullable(),
  immutable: z.boolean(),
  candidate_ids: z.array(z.string()),
  experiment_definition_id: z.string().uuid().nullable(),
  dataset_version_ids: z.array(z.string()),
  simulation_run_id: z.string().uuid().nullable(),
  model_name: z.string().nullable(),
  model_version: z.string().nullable(),
  pipeline_version: z.string(),
  analysis_configuration: z.record(z.string(), z.unknown()).default({}),
  evidence_composition: z.record(z.string(), z.unknown()),
  uncertainty_status: z.string(),
  warnings: z.array(z.unknown()),
  error_message: z.string().nullable(),
  has_report: z.boolean(),
  audit_path: z.string(),
  reproducibility: z.record(z.string(), z.unknown()),
  input_hashes: z.array(z.unknown()),
  output_hashes: z.array(z.unknown()),
  processing_steps: z.array(z.unknown()),
  seed: z.number().nullable(),
  cancel_requested: z.boolean().default(false),
  job_id: z.string().uuid().nullable().optional(),
  created_at: z.string(),
  completed_at: z.string().nullable(),
  claim_boundary: z.string(),
});

export const analysisRunReadSchema = analysisRunSummarySchema.extend({
  qc_payload: z.record(z.string(), z.unknown()).nullable().optional(),
  expression_payload: z.record(z.string(), z.unknown()).nullable().optional(),
  pathway_payload: z.record(z.string(), z.unknown()).nullable().optional(),
  safety_payload: z.record(z.string(), z.unknown()).nullable().optional(),
  recommendations_payload: z.record(z.string(), z.unknown()).nullable().optional(),
  critic_payload: z.record(z.string(), z.unknown()).nullable().optional(),
  available_tables: z.array(z.string()).default([]),
  available_sections: z.array(z.string()).default([]),
});

export const analysisRunListResponseSchema = z.object({
  items: z.array(analysisRunSummarySchema),
});

export const analysisRunCreateSchema = z
  .object({
    candidate_ids: z.array(z.string().uuid()).default([]),
    experiment_definition_id: z.string().uuid().nullable().optional(),
    dataset_version_ids: z.array(z.string().uuid()).default([]),
    simulation_run_id: z.string().uuid().nullable().optional(),
    model_name: z.string().nullable().optional(),
    model_version: z.string().nullable().optional(),
    pipeline_version: z.string().default("hss-pipeline-v1"),
    run_mode: z.enum(["REAL_ANALYSIS", "FICTIONAL_DEMO"]).optional(),
    analysis_configuration: analysisConfigurationSchema.optional(),
    use_demo_fixture: z.boolean().optional(),
    outcome: z
      .enum(["succeeded", "partial", "failed", "empty", "pending"])
      .default("pending"),
    include_generated: z.boolean().default(true),
    seed: z.number().int().nullable().optional(),
  })
  .superRefine((value, ctx) => {
    if (!value.run_mode && value.use_demo_fixture !== true) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message:
          "run_mode is required (REAL_ANALYSIS | FICTIONAL_DEMO), or set use_demo_fixture=true",
      });
    }
  })
  .transform((value) => {
    const run_mode =
      value.run_mode ??
      (value.use_demo_fixture === true ? ("FICTIONAL_DEMO" as const) : undefined);
    return { ...value, run_mode };
  });

export const analysisSectionResponseSchema = z.object({
  run_id: z.string().uuid(),
  section: z.string(),
  payload: z.record(z.string(), z.unknown()).nullable(),
  empty: z.boolean(),
  claim_boundary: z.string(),
  download_table: z.string().nullable().optional(),
});

export const reportHtmlResponseSchema = z.object({
  run_id: z.string().uuid(),
  html: z.string(),
  generated_at: z.string().nullable(),
  section_count: z.number().int(),
  pdf_available: z.boolean(),
});

export const auditEventSchema = z.object({
  id: z.string().uuid(),
  actor_user_id: z.string().uuid().nullable(),
  organization_id: z.string().uuid().nullable(),
  action: z.string(),
  target_type: z.string(),
  target_id: z.string(),
  request_id: z.string().nullable(),
  metadata: z.record(z.string(), z.unknown()).default({}),
  created_at: z.string(),
});

export const auditEventListSchema = z.object({
  items: z.array(auditEventSchema),
});

export const adminModelItemSchema = z.object({
  provider_name: z.string(),
  provider_mode: z.string(),
  model_id: z.string(),
  family: z.string(),
  modality: z.string(),
  is_enabled: z.boolean(),
});

export const adminModelListSchema = z.object({
  items: z.array(adminModelItemSchema),
});

export type AnalysisRunSummary = z.infer<typeof analysisRunSummarySchema>;
export type AnalysisRunRead = z.infer<typeof analysisRunReadSchema>;
export type AnalysisRunCreate = z.infer<typeof analysisRunCreateSchema>;
export type AnalysisSectionResponse = z.infer<typeof analysisSectionResponseSchema>;
export type ReportHtmlResponse = z.infer<typeof reportHtmlResponseSchema>;
export type AnalysisRunMode = z.infer<typeof analysisRunModeSchema>;
