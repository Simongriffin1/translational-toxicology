import assert from "node:assert/strict";
import { test } from "node:test";
import { claimNatureLabel, claimNatureTone } from "./claim-nature";

test("claimNatureLabel distinguishes observed vs generated", () => {
  assert.equal(claimNatureLabel("observed"), "Observed");
  assert.equal(claimNatureLabel("generated"), "Generated");
  assert.equal(claimNatureLabel("user_supplied_claim"), "User-supplied claim");
});

test("claimNatureTone returns distinct classes", () => {
  assert.notEqual(claimNatureTone("observed"), claimNatureTone("generated"));
});
