import { expect, test, type Page } from "@playwright/test";

/**
 * Live staging OIDC smoke tests.
 *
 * Required env:
 *   ALLOW_STAGING_E2E=true
 *   STAGING_BASE_URL=https://...
 *   STAGING_API_BASE_URL=https://...
 *   STAGING_TEST_USER=...
 *   STAGING_TEST_PASSWORD=...  (from secret manager; never commit)
 *
 * Optional:
 *   STAGING_INVITATION_URL=...  (pre-created invitation accept deep link)
 *   STAGING_E2E_FIREFOX=true
 */

const apiBase = (process.env.STAGING_API_BASE_URL ?? "").replace(/\/$/, "");
const testUser = process.env.STAGING_TEST_USER ?? "";
const testPassword = process.env.STAGING_TEST_PASSWORD ?? "";

test.beforeAll(() => {
  if (!apiBase || !testUser || !testPassword) {
    throw new Error(
      "STAGING_API_BASE_URL, STAGING_TEST_USER, and STAGING_TEST_PASSWORD are required",
    );
  }
});

async function loginViaOidc(page: Page): Promise<void> {
  await page.goto("/login");
  await expect(page.getByTestId("oidc-login")).toBeVisible();
  await page.getByTestId("oidc-login").click();

  // Auth0 Universal Login (generic selectors — adjust if tenant UI differs)
  await page.waitForURL(/auth0\.com|login/, { timeout: 60_000 });
  const email = page.locator(
    'input[name="username"], input[name="email"], input#username',
  );
  await email.first().fill(testUser);
  const password = page.locator('input[name="password"], input#password');
  if (await password.first().isVisible().catch(() => false)) {
    await password.first().fill(testPassword);
  } else {
    // Auth0 identifier-first: continue then password
    await page.getByRole("button", { name: /continue|next/i }).click();
    await password.first().fill(testPassword);
  }
  await page.getByRole("button", { name: /continue|log ?in|sign in/i }).click();

  // Return to staging web origin
  await page.waitForURL((url) => !url.hostname.includes("auth0.com"), {
    timeout: 90_000,
  });
}

test.describe("staging OIDC", () => {
  test("FLOW B: login establishes opaque session cookies over HTTPS", async ({
    page,
    context,
  }) => {
    await loginViaOidc(page);

    const cookies = await context.cookies(apiBase);
    const session = cookies.find((c) => c.name === "hss_session");
    const csrf = cookies.find((c) => c.name === "hss_csrf");
    expect(session, "hss_session cookie").toBeTruthy();
    expect(session?.httpOnly).toBe(true);
    expect(session?.secure).toBe(true);
    expect(csrf, "hss_csrf cookie").toBeTruthy();
    expect(csrf?.httpOnly).toBe(false);
    expect(csrf?.secure).toBe(true);

    // No provider tokens in web storage
    const storage = await page.evaluate(() => ({
      local: { ...localStorage },
      session: { ...sessionStorage },
    }));
    const blob = JSON.stringify(storage);
    expect(blob).not.toMatch(/eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+/);
    expect(blob.toLowerCase()).not.toContain("id_token");
    expect(blob.toLowerCase()).not.toContain("access_token");

    const sessionProbe = await page.request.get(`${apiBase}/auth/session`, {
      failOnStatusCode: false,
    });
    // Cookie jar may not auto-attach cross-origin from page.request — use page.evaluate
    const sessionJson = await page.evaluate(async (base) => {
      const r = await fetch(`${base}/auth/session`, { credentials: "include" });
      return r.json();
    }, apiBase);
    expect(sessionJson.authenticated).toBe(true);
    expect(sessionJson.session_id).toBeTruthy();

    await page.goto("/projects");
    await page.reload();
    await expect(page.getByText(/Signed in as|projects/i).first()).toBeVisible({
      timeout: 30_000,
    });
    void sessionProbe;
  });

  test("FLOW E: logout revokes local session", async ({ page, context }) => {
    await loginViaOidc(page);
    await page.goto("/login");
    await expect(page.getByTestId("logout-button")).toBeVisible();
    await page.getByTestId("logout-button").click();
    await page.waitForTimeout(2000);

    const sessionJson = await page.evaluate(async (base) => {
      const r = await fetch(`${base}/auth/session`, { credentials: "include" });
      return r.json();
    }, apiBase);
    expect(sessionJson.authenticated).toBe(false);

    const cookies = await context.cookies(apiBase);
    const session = cookies.find((c) => c.name === "hss_session");
    expect(!session || !session.value).toBeTruthy();
  });

  test("FLOW A: invitation accept path (optional URL)", async ({ page }) => {
    const inviteUrl = process.env.STAGING_INVITATION_URL;
    test.skip(!inviteUrl, "STAGING_INVITATION_URL not set");
    await page.goto(inviteUrl!);
    await loginViaOidc(page);
    // After auth, acceptance UI or auto-accept should land in org context
    await expect(page.getByText(/Signed in as|project|invitation/i).first()).toBeVisible({
      timeout: 60_000,
    });
  });
});
