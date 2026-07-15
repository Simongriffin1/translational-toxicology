import { expect, test } from "@playwright/test";

/**
 * Minimal Phase 3 flow. Requires prior migrate/seed against the Playwright SQLite DB
 * or create_all on API startup tables via first requests after import.
 *
 * Tables are created when the API process uses metadata.create_all only in tests;
 * for this e2e we bootstrap schema via Alembic upgrade in globalSetup.
 */

test("candidate create and experiment definition guided flow", async ({
  page,
  request,
}) => {
  // Ensure schema + seed users exist (dev auth) via API health and seed endpoints if present.
  const live = await request.get("http://127.0.0.1:8000/health/live");
  expect(live.ok()).toBeTruthy();

  // Create project via API with seeded org if seed ran; otherwise create users is not available.
  // Prefer UI: projects page create → candidates → experiment.
  await page.goto("/projects");
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();

  const projectName = `PW ${Date.now()}`;
  await page.getByPlaceholder("Liver panel").fill(projectName);
  await page.getByRole("button", { name: "Create" }).click();
  await expect(
    page.getByTestId("project-link").filter({ hasText: projectName }),
  ).toBeVisible({
    timeout: 15_000,
  });
  await page
    .getByTestId("project-link")
    .filter({ hasText: projectName })
    .click();

  await expect(page.getByRole("heading", { name: projectName })).toBeVisible({
    timeout: 15_000,
  });
  await page.getByRole("link", { name: "Candidates" }).first().click();

  await expect(page.getByRole("heading", { name: "Candidates" })).toBeVisible();
  await page.getByTestId("candidate-name").fill("PW Candidate");
  await page
    .getByTestId("candidate-create-form")
    .getByRole("button", { name: "Create candidate" })
    .click();
  await expect(
    page.getByTestId("candidate-link").filter({ hasText: "PW Candidate" }),
  ).toBeVisible({
    timeout: 15_000,
  });

  await page.getByRole("link", { name: "New experiment" }).click();
  await expect(
    page.getByRole("heading", { name: "Create experiment definition" }),
  ).toBeVisible();
  await page.getByTestId("experiment-comparator").fill("vehicle");
  await page
    .getByTestId("experiment-create-form")
    .getByRole("button", { name: /Create experiment/ })
    .click();
  await expect(page.getByTestId("experiment-create-ok")).toBeVisible({
    timeout: 15_000,
  });
});
