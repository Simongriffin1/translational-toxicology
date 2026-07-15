import { expect, test } from "@playwright/test";

test("complete result workflow: create run → summary → sections → report", async ({
  page,
}) => {
  await page.goto("/projects");
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();

  const projectName = `ResultFlow ${Date.now()}`;
  await page.getByPlaceholder("Liver panel").fill(projectName);
  await page.getByRole("button", { name: "Create" }).click();
  await expect(
    page.getByTestId("project-link").filter({ hasText: projectName }),
  ).toBeVisible({ timeout: 15_000 });
  await page
    .getByTestId("project-link")
    .filter({ hasText: projectName })
    .click();
  await page.waitForURL(/\/projects\/[0-9a-f-]+$/i, { timeout: 15_000 });

  await expect(page.getByRole("heading", { name: projectName })).toBeVisible({
    timeout: 15_000,
  });

  await page.getByRole("link", { name: "New simulation" }).first().click();
  await expect(page.getByTestId("new-run-form")).toBeVisible({ timeout: 15_000 });
  await page.getByTestId("run-mode").selectOption("FICTIONAL_DEMO");
  await page.getByTestId("create-run").click();

  await expect(page.getByTestId("run-summary")).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText("succeeded")).toBeVisible();
  await expect(page.getByTestId("claim-nature-badge").first()).toBeVisible();

  await page.getByRole("link", { name: "Expression" }).click();
  await expect(page.getByTestId("section-expression")).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.getByRole("cell", { name: "GENE_A", exact: true })).toBeVisible();

  await page.getByRole("link", { name: "Report" }).click();
  await expect(page.getByTestId("report-view").or(page.getByTestId("status-error"))).toBeVisible({
    timeout: 30_000,
  });
  // Prefer successful report; if generation failed, surface in assertion message.
  await expect(page.getByTestId("report-view")).toBeVisible();
  await expect(page.getByText(/Sections: 15/)).toBeVisible();
});
