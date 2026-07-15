import { expect, test } from "@playwright/test";
import * as fs from "node:fs";
import * as path from "node:path";

const API = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
const ORG =
  process.env.E2E_ORG_ID ?? "11111111-1111-4111-8111-111111111111";
const EMAIL = process.env.E2E_USER_EMAIL ?? "scientist@example.com";

function authHeaders(): Record<string, string> {
  return {
    Authorization: `Bearer dev:${EMAIL}`,
    "X-Organization-Id": ORG,
  };
}

test("real AnalysisRun: upload → configure → start → inspect sections", async ({
  page,
  request,
}) => {
  const fixtureRoot = path.resolve(
    __dirname,
    "../../../tests/fixtures/adversarial",
  );
  const expr = fs.readFileSync(path.join(fixtureRoot, "valid_expression.csv"));
  const meta = fs.readFileSync(path.join(fixtureRoot, "valid_metadata.csv"));

  const project = await request.post(`${API}/projects`, {
    headers: { ...authHeaders(), "Content-Type": "application/json" },
    data: {
      name: `RealRun ${Date.now()}`,
      development_stage: "discovery",
    },
  });
  expect(project.ok()).toBeTruthy();
  const projectId = (await project.json()).id as string;

  const wizard = await request.post(
    `${API}/projects/${projectId}/datasets/wizard`,
    {
      headers: { ...authHeaders(), "Content-Type": "application/json" },
      data: {
        name: "E2E bulk",
        claim_nature: "observed",
        evidence_type: "public_dataset",
      },
    },
  );
  expect(wizard.ok()).toBeTruthy();
  const wizardBody = await wizard.json();
  const datasetId = wizardBody.dataset.id as string;
  const versionId = wizardBody.version.id as string;

  const upload = await request.post(
    `${API}/projects/${projectId}/datasets/${datasetId}/versions/${versionId}/files`,
    {
      headers: authHeaders(),
      multipart: {
        file_kind: "bulk_expression",
        file: {
          name: "valid_expression.csv",
          mimeType: "text/csv",
          buffer: expr,
        },
        metadata_file: {
          name: "valid_metadata.csv",
          mimeType: "text/csv",
          buffer: meta,
        },
      },
    },
  );
  expect(upload.ok()).toBeTruthy();

  await page.goto(`/projects/${projectId}/simulations/new`);
  await page.getByTestId("run-mode").selectOption("REAL_ANALYSIS");
  await expect(page.getByTestId("real-analysis-banner")).toBeVisible();
  await page.getByTestId("dataset-version-id").fill(versionId);
  await page.getByTestId("treatment-group").fill("treated");
  await page.getByTestId("comparator-group").fill("control");
  await page.getByTestId("confirm-design").check();
  await page.getByTestId("create-run").click();

  await expect(page.getByTestId("run-summary")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByTestId("run-mode-badge")).toHaveText("REAL_ANALYSIS");
  await expect(page.getByTestId("run-summary")).toContainText(/succeeded|partial/);

  await page.getByRole("link", { name: "Expression" }).click();
  await expect(page.getByTestId("section-expression")).toBeVisible({
    timeout: 15_000,
  });
  // Real fixture genes, not demo GENE_A
  await expect(page.getByRole("cell", { name: "G1", exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: "GENE_A", exact: true })).toHaveCount(
    0,
  );

  await page.getByRole("link", { name: "Report" }).click();
  await expect(page.getByTestId("report-view")).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByTestId("run-mode-badge")).toHaveText("REAL_ANALYSIS");
});

test("fictional demo remains clearly labeled", async ({ page }) => {
  await page.goto("/projects");
  const projectName = `Fiction ${Date.now()}`;
  await page.getByPlaceholder("Liver panel").fill(projectName);
  await page.getByRole("button", { name: "Create" }).click();
  await page
    .getByTestId("project-link")
    .filter({ hasText: projectName })
    .click();
  await page.getByRole("link", { name: "New simulation" }).first().click();
  await expect(page.getByTestId("new-run-form")).toBeVisible({ timeout: 15_000 });
  await page.getByTestId("run-mode").selectOption("FICTIONAL_DEMO");
  await expect(page.getByTestId("demo-fixture-banner")).toBeVisible();
  await page.getByTestId("create-run").click();
  await expect(page.getByTestId("run-summary")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("run-mode-badge")).toHaveText("FICTIONAL_DEMO");
  await page.getByRole("link", { name: "Expression" }).click();
  await expect(page.getByRole("cell", { name: "GENE_A", exact: true })).toBeVisible();
});
