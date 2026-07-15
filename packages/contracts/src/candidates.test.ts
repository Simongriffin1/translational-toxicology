import assert from "node:assert/strict";
import { test } from "node:test";
import {
  candidateCreateSchema,
  experimentDefinitionCreateSchema,
  ontologyMappingCreateSchema,
} from "./candidates.js";

test("candidate create schema accepts modalities", () => {
  const parsed = candidateCreateSchema.parse({
    name: "Cand",
    modality: "gene_therapy",
  });
  assert.equal(parsed.modality, "gene_therapy");
});

test("ontology mapping create requires text", () => {
  assert.throws(() =>
    ontologyMappingCreateSchema.parse({ original_user_text: "" }),
  );
});

test("experiment definition schema parses dose", () => {
  const parsed = experimentDefinitionCreateSchema.parse({
    name: "E",
    assay: "bulk_rna_seq",
    sequencing_type: "illumina",
    comparator: "vehicle",
    dose: { amount: 1, unit: "uM" },
  });
  assert.equal(parsed.dose?.unit, "uM");
});
