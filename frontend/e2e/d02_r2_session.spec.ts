import { expect, test } from "@playwright/test";
import { mockApi, signIn } from "./mock";

test("signed-out visitors are sent to login", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
});

test.fixme("TODO(post-dev): a 401 sends the user back to login", async () => {});

test("signing in with a username and password opens the portal", async ({ page }) => {
  await mockApi(page);
  await page.goto("/login");
  await page.getByLabel("Username").fill("dev1");
  await page.getByLabel("Password").fill("correct-horse-battery");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Welcome" })).toBeVisible();
});
