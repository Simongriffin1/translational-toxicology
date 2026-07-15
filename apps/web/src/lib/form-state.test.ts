import assert from "node:assert/strict";
import { test } from "node:test";
import { nextUiState } from "./form-state";

test("form state transitions", () => {
  assert.equal(nextUiState("idle", "submit"), "loading");
  assert.equal(nextUiState("loading", "success"), "ok");
  assert.equal(nextUiState("loading", "error"), "error");
  assert.equal(nextUiState("error", "reset"), "idle");
});
