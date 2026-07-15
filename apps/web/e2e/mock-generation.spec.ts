import { expect, test } from "@playwright/test";

/**
 * Phase 5 mock transcriptomic generation flow.
 * Requires TRANSCRIPTOMIC_GENERATION_ENABLED=true and MODE=mock on the API
 * (configured in playwright.config.ts webServer env).
 */

test("mock transcriptomic generation guided flow", async ({
  page,
  request,
}) => {
  const live = await request.get("http://127.0.0.1:8000/health/live");
  expect(live.ok()).toBeTruthy();

  const integration = await request.get(
    "http://127.0.0.1:8000/integrations/transcriptomic",
    {
      headers: {
        Authorization: "Bearer dev:scientist@example.com",
        "X-Organization-Id": "11111111-1111-4111-8111-111111111111",
      },
    },
  );
  expect(integration.ok()).toBeTruthy();
  const status = (await integration.json()) as {
    active_mode: string;
    integration_enabled: boolean;
  };
  expect(status.integration_enabled).toBeTruthy();
  expect(status.active_mode).toBe("mock");

  await page.goto("/projects");
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();

  const projectName = `Sim PW ${Date.now()}`;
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

  await page.getByRole("link", { name: "Simulations" }).click();
  await expect(
    page.getByRole("heading", { name: "Transcriptomic generation" }),
  ).toBeVisible();
  await expect(page.getByTestId("generated-data-warning")).toBeVisible();
  await expect(page.getByTestId("active-mode")).toContainText("mock");

  await expect(page.getByTestId("model-selector")).toBeVisible();
  await page.getByTestId("model-selector").selectOption("gem-1-bulk");
  await expect(page.getByTestId("model-capabilities")).toBeVisible();

  await page.getByTestId("kind-selector").selectOption("baseline");
  await page.getByTestId("simulation-seed").fill("42");
  await page.getByTestId("simulation-submit").click();

  await expect(page.getByTestId("simulation-detail")).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByTestId("run-status")).toContainText("succeeded");
  await expect(page.getByTestId("run-status")).toContainText("MOCK");
  await expect(page.getByTestId("provenance-panel")).toContainText(
    "request hash",
    {
      ignoreCase: true,
    },
  );
  await expect(page.getByTestId("artifact-download").first()).toBeVisible();
  await expect(page.getByTestId("run-warning")).toContainText(
    "NOT a Synthesize Bio",
  );
});
