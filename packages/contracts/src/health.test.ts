import assert from "node:assert/strict";
import { test } from "node:test";

import {
  liveResponseSchema,
  readyResponseSchema,
  versionResponseSchema,
} from "./health.js";

test("liveResponseSchema", () => {
  assert.deepEqual(liveResponseSchema.parse({ status: "ok" }), {
    status: "ok",
  });
});

test("readyResponseSchema", () => {
  assert.deepEqual(
    readyResponseSchema.parse({ status: "ok", database: "up" }),
    {
      status: "ok",
      database: "up",
    },
  );
});

test("versionResponseSchema", () => {
  const parsed = versionResponseSchema.parse({
    name: "hss-api",
    version: "0.1.0",
    git_sha: "abc",
    app_env: "development",
  });
  assert.equal(parsed.name, "hss-api");
});
