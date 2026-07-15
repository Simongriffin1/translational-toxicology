/**
 * Staging Playwright config — manually triggered only.
 * Never runs against production. Credentials must come from the environment.
 */
import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

function assertStagingAllowed(): string {
  if (process.env.ALLOW_STAGING_E2E !== "true") {
    throw new Error(
      "Refusing to run staging e2e: set ALLOW_STAGING_E2E=true explicitly.",
    );
  }
  const base = process.env.STAGING_BASE_URL?.replace(/\/$/, "");
  if (!base) {
    throw new Error("STAGING_BASE_URL is required for staging e2e.");
  }
  if (!base.startsWith("https://")) {
    throw new Error("STAGING_BASE_URL must be https:// (no localhost final acceptance).");
  }
  const lower = base.toLowerCase();
  const blocked = ["prod.", "production.", "www.hss", "app.hss"];
  if (
    blocked.some((b) => lower.includes(b)) ||
    process.env.STAGING_BASE_URL_IS_PRODUCTION === "true"
  ) {
    throw new Error(
      "STAGING_BASE_URL looks like production — refusal. Use a dedicated staging host.",
    );
  }
  return base;
}

const baseURL = assertStagingAllowed();

export default defineConfig({
  testDir: path.join(__dirname, "e2e-staging"),
  timeout: 180_000,
  fullyParallel: false,
  retries: 0,
  workers: 1,
  reporter: [["list"], ["html", { open: "never", outputFolder: "playwright-report-staging" }]],
  use: {
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "off",
    // Avoid leaking credentials into traces where possible — mask passwords in tests.
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    ...(process.env.STAGING_E2E_FIREFOX === "true"
      ? [{ name: "firefox", use: { ...devices["Desktop Firefox"] } }]
      : []),
  ],
});
