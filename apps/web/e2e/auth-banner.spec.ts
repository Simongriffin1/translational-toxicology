import { test, expect } from "@playwright/test";

test("development auth banner visible on login and home", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByTestId("dev-auth-banner").first()).toBeVisible();
  await page.goto("/");
  await expect(page.getByTestId("dev-auth-banner").first()).toBeVisible();
});
