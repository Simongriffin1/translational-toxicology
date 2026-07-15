import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

const webPort = process.env.WEB_PORT ?? "3000";
const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const dbPath = path.resolve(__dirname, "../../.data/playwright-api.db");
const databaseUrl = `sqlite+pysqlite:///${dbPath}`;

export default defineConfig({
  testDir: "./e2e",
  globalSetup: "./e2e/global-setup.ts",
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    trace: "on-first-retry",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `uv run uvicorn hss_api.main:app --host 127.0.0.1 --port 8000`,
      cwd: path.resolve(__dirname, "../../services/api"),
      url: `${apiBase}/health/live`,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: {
        PATH: `${process.env.HOME}/.local/bin:${process.env.PATH ?? ""}`,
        APP_ENV: "development",
        DEV_AUTH_ENABLED: "true",
        DEV_AUTH_DEFAULT_USER_EMAIL: "scientist@example.com",
        DATABASE_URL: databaseUrl,
        WEB_ORIGIN: `http://127.0.0.1:${webPort}`,
        LOG_LEVEL: "WARNING",
        APP_VERSION: "0.1.0-pw",
        GIT_SHA: "playwright",
        TRANSCRIPTOMIC_GENERATION_ENABLED: "true",
        TRANSCRIPTOMIC_GENERATION_MODE: "mock",
        TRANSCRIPTOMIC_INLINE_EXECUTE: "true",
        ANALYSIS_PIPELINE_INLINE_EXECUTE: "true",
        STORAGE_LOCAL_PATH: path.resolve(
          __dirname,
          "../../.data/playwright-storage",
        ),
      },
    },
    {
      command: `npx next dev --hostname 127.0.0.1 --port ${webPort}`,
      cwd: path.resolve(__dirname),
      url: `http://127.0.0.1:${webPort}`,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: {
        NEXT_PUBLIC_API_BASE_URL: apiBase,
        NEXT_PUBLIC_APP_ENV: "development",
      },
    },
  ],
});
