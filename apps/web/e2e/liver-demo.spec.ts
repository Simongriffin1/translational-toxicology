import { expect, test } from "@playwright/test";
import { execSync } from "node:child_process";
import path from "node:path";

const DEMO_NAME = "[FICTIONAL DEMO] Liver Candidate A vs B";

test("liver candidate fictional demo walkthrough", async ({ page, request }) => {
  const live = await request.get("http://127.0.0.1:8000/health/live");
  expect(live.ok()).toBeTruthy();

  const repoRoot = path.resolve(__dirname, "../../..");
  const databaseUrl =
    process.env.PLAYWRIGHT_DATABASE_URL ??
    `sqlite+pysqlite://${path.join(repoRoot, ".data", "playwright-api.db")}`;
  execSync("uv run python -m hss_api.cli_demo_seed", {
    cwd: path.join(repoRoot, "services/api"),
    env: {
      ...process.env,
      PATH: `${process.env.HOME}/.local/bin:${process.env.PATH ?? ""}`,
      DATABASE_URL: databaseUrl,
      APP_ENV: "development",
      DEMO_SEED_ENABLED: "true",
      DEV_AUTH_ENABLED: "true",
      LOG_LEVEL: "WARNING",
    },
    stdio: "inherit",
  });

  await page.goto("/projects");
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();
  await expect(
    page.getByTestId("project-link").filter({ hasText: DEMO_NAME }),
  ).toBeVisible({ timeout: 20_000 });
  await page.getByTestId("project-link").filter({ hasText: DEMO_NAME }).click();

  // Project hub → Candidates
  await page.getByRole("link", { name: /^Candidates$/i }).first().click();
  await expect(page.getByRole("heading", { name: "Candidates" })).toBeVisible();
  await expect(
    page.getByTestId("candidate-link").filter({ hasText: "Candidate A (FICTIONAL)" }),
  ).toBeVisible();
  await expect(
    page.getByTestId("candidate-link").filter({ hasText: "Candidate B (FICTIONAL)" }),
  ).toBeVisible();

  await page.getByRole("link", { name: /^Evidence$/i }).first().click();
  await expect(page.getByRole("heading", { name: "Evidence" })).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.getByText(/FICTIONAL/i).first()).toBeVisible({ timeout: 15_000 });
});
