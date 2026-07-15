import assert from "node:assert/strict";
import { test } from "node:test";

import { parsePublicEnv } from "./env.js";

test("parsePublicEnv accepts defaults", () => {
  const env = parsePublicEnv({});
  assert.equal(env.APP_ENV, "development");
  assert.equal(env.NEXT_PUBLIC_API_BASE_URL, "http://localhost:8000");
});

test("parsePublicEnv rejects invalid URL", () => {
  assert.throws(
    () => parsePublicEnv({ NEXT_PUBLIC_API_BASE_URL: "not-a-url" }),
    /Invalid public environment/,
  );
});
