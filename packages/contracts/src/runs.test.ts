import assert from "node:assert/strict";
import { test } from "node:test";
import {
  analysisRunCreateSchema,
  analysisRunReadSchema,
  reportHtmlResponseSchema,
} from "./runs.js";

test("analysis run create requires mode or demo alias", () => {
  assert.throws(() => analysisRunCreateSchema.parse({}));
  const demo = analysisRunCreateSchema.parse({ use_demo_fixture: true });
  assert.equal(demo.run_mode, "FICTIONAL_DEMO");
  const real = analysisRunCreateSchema.parse({
    run_mode: "REAL_ANALYSIS",
    dataset_version_ids: ["11111111-1111-4111-8111-111111111111"],
  });
  assert.equal(real.run_mode, "REAL_ANALYSIS");
  assert.equal(real.outcome, "pending");
});

test("parses analysis run read with generated composition", () => {
  const parsed = analysisRunReadSchema.parse({
    id: "11111111-1111-4111-8111-111111111111",
    project_id: "22222222-2222-4222-8222-222222222222",
    organization_id: "33333333-3333-4333-8333-333333333333",
    status: "succeeded",
    run_mode: "FICTIONAL_DEMO",
    version: 1,
    version_group_id: "44444444-4444-4444-8444-444444444444",
    parent_run_id: null,
    immutable: true,
    candidate_ids: [],
    experiment_definition_id: null,
    dataset_version_ids: [],
    simulation_run_id: null,
    model_name: "demo",
    model_version: "1",
    pipeline_version: "hss-pipeline-v1",
    analysis_configuration: {},
    evidence_composition: { observed_n: 2, generated_n: 2, labels: ["observed", "generated"] },
    uncertainty_status: "moderate",
    warnings: ["Generated samples are model-estimated"],
    error_message: null,
    has_report: true,
    audit_path: "/admin/audit",
    reproducibility: {},
    input_hashes: ["abc"],
    output_hashes: ["def"],
    processing_steps: ["qc"],
    seed: 42,
    created_at: "2026-07-14T00:00:00Z",
    completed_at: "2026-07-14T00:00:01Z",
    claim_boundary: "Research-use only",
    available_tables: ["expression"],
    available_sections: ["expression"],
  });
  assert.equal(parsed.evidence_composition.generated_n, 2);
  assert.equal(parsed.run_mode, "FICTIONAL_DEMO");
});

test("report response marks PDF optional", () => {
  const parsed = reportHtmlResponseSchema.parse({
    run_id: "11111111-1111-4111-8111-111111111111",
    html: "<html></html>",
    generated_at: null,
    section_count: 15,
    pdf_available: false,
  });
  assert.equal(parsed.pdf_available, false);
  assert.equal(parsed.section_count, 15);
});
