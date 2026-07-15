import assert from "node:assert/strict";
import { test } from "node:test";
import {
  claimNatureSchema,
  evidenceCreateSchema,
  evidenceReadSchema,
} from "./evidence.js";

test("requires claim_nature on create", () => {
  const parsed = evidenceCreateSchema.parse({
    evidence_type: "publication",
    claim_nature: "observed",
    title: "A paper",
  });
  assert.equal(parsed.claim_nature, "observed");
  assert.throws(() =>
    evidenceCreateSchema.parse({
      evidence_type: "publication",
      title: "Missing claim",
    }),
  );
});

test("accepts all claim natures", () => {
  for (const value of [
    "observed",
    "generated",
    "inferred",
    "external_assertion",
    "user_supplied_claim",
  ] as const) {
    assert.equal(claimNatureSchema.parse(value), value);
  }
});

test("parses evidence read payload", () => {
  const parsed = evidenceReadSchema.parse({
    id: "11111111-1111-4111-8111-111111111111",
    project_id: "22222222-2222-4222-8222-222222222222",
    organization_id: "33333333-3333-4333-8333-333333333333",
    evidence_type: "generated_dataset",
    claim_nature: "generated",
    title: "Model output",
    summary: null,
    source_uri: null,
    citation: null,
    dataset_id: null,
    file_artifact_id: null,
    provenance: { claim_nature: "generated" },
    created_at: "2026-07-14T00:00:00Z",
  });
  assert.equal(parsed.claim_nature, "generated");
});
