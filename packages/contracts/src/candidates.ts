import { z } from "zod";

export const modalitySchema = z.enum([
  "small_molecule",
  "antibody",
  "protein",
  "peptide",
  "oligonucleotide",
  "cell_therapy",
  "gene_therapy",
  "other",
]);

export const developmentStageSchema = z.enum([
  "discovery",
  "preclinical",
  "clinical",
  "other",
]);

export const evidenceStatusSchema = z.enum([
  "draft",
  "partial",
  "curated",
  "needs_review",
]);

export const mappingStatusSchema = z.enum([
  "unresolved",
  "provisional",
  "mapped",
  "rejected",
]);

export const ontologyMappingCreateSchema = z.object({
  original_user_text: z.string().min(1),
  display_label: z.string().max(255).optional().nullable(),
  canonical_value: z.string().max(255).optional().nullable(),
  source_ontology: z.string().max(128).optional().nullable(),
  ontology_id: z.string().max(128).optional().nullable(),
  mapping_status: mappingStatusSchema.default("unresolved"),
  mapping_confidence: z.number().min(0).max(1).optional().nullable(),
  reviewer_approval_status: z
    .enum(["not_required", "pending", "approved", "rejected"])
    .default("pending"),
});

export const candidateCreateSchema = z.object({
  name: z.string().min(1).max(255),
  internal_identifier: z.string().max(128).optional().nullable(),
  modality: modalitySchema.default("other"),
  development_stage: developmentStageSchema.default("discovery"),
  description: z.string().optional().nullable(),
  intended_indication: ontologyMappingCreateSchema.optional().nullable(),
  mechanism_summary: z.string().optional().nullable(),
  route: z.string().max(128).optional().nullable(),
  dosing_frequency: z.string().max(128).optional().nullable(),
  expected_dose: z.string().max(255).optional().nullable(),
  expected_exposure: z.string().max(255).optional().nullable(),
  structure_or_sequence_reference: z.string().optional().nullable(),
  notes: z.string().optional().nullable(),
  evidence_status: evidenceStatusSchema.default("draft"),
});

export const candidateReadSchema = z.object({
  id: z.string().uuid(),
  project_id: z.string().uuid(),
  name: z.string(),
  internal_identifier: z.string().nullable(),
  modality: modalitySchema,
  development_stage: developmentStageSchema,
  description: z.string().nullable(),
  intended_indication_id: z.string().uuid().nullable(),
  mechanism_summary: z.string().nullable(),
  route: z.string().nullable(),
  dosing_frequency: z.string().nullable(),
  expected_dose: z.string().nullable(),
  expected_exposure: z.string().nullable(),
  structure_or_sequence_reference: z.string().nullable(),
  notes: z.string().nullable(),
  evidence_status: evidenceStatusSchema,
  created_by: z.string().uuid(),
  created_at: z.string(),
  updated_at: z.string(),
  intended_targets: z.array(z.unknown()).default([]),
  known_off_targets: z.array(z.unknown()).default([]),
  validation_flags: z.array(z.string()).default([]),
});

export const candidateListResponseSchema = z.object({
  items: z.array(candidateReadSchema),
});

export const experimentDefinitionCreateSchema = z.object({
  name: z.string().min(1).max(255),
  candidate_id: z.string().uuid().optional().nullable(),
  organism: z.string().optional().nullable(),
  species: ontologyMappingCreateSchema.optional().nullable(),
  tissue: ontologyMappingCreateSchema.optional().nullable(),
  cell_type: ontologyMappingCreateSchema.optional().nullable(),
  disease_state: z.string().optional().nullable(),
  genotype: z.string().optional().nullable(),
  comparator: z.string().optional().nullable(),
  assay: z.enum([
    "bulk_rna_seq",
    "single_cell_rna_seq",
    "microarray",
    "qpcr",
    "proteomics",
    "other",
  ]),
  sequencing_type: z.enum([
    "illumina",
    "oxford_nanopore",
    "pacbio",
    "other",
    "not_applicable",
  ]),
  duration_hours: z.number().nonnegative().optional().nullable(),
  time_point_hours: z.number().optional().nullable(),
  sample_count: z.number().int().positive().optional().nullable(),
  replicate_info: z.string().optional().nullable(),
  dose: z
    .object({
      amount: z.number().nonnegative(),
      unit: z.string().min(1),
      notes: z.string().optional().nullable(),
    })
    .optional()
    .nullable(),
  metadata_provenance: z.record(z.string(), z.unknown()).default({}),
});

export const unresolvedOntologyItemSchema = z.object({
  id: z.string().uuid(),
  organization_id: z.string().uuid(),
  entity_type: z.string(),
  original_user_text: z.string(),
  display_label: z.string(),
  mapping_status: mappingStatusSchema,
  canonical_value: z.string().nullable(),
  source_ontology: z.string().nullable(),
  ontology_id: z.string().nullable(),
  mapping_confidence: z.number().nullable(),
  reviewer_approval_status: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
});

export const unresolvedOntologyListSchema = z.object({
  items: z.array(unresolvedOntologyItemSchema),
});

export type CandidateCreate = z.infer<typeof candidateCreateSchema>;
export type CandidateRead = z.infer<typeof candidateReadSchema>;
export type ExperimentDefinitionCreate = z.infer<
  typeof experimentDefinitionCreateSchema
>;
