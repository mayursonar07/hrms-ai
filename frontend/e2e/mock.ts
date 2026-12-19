import type { Page } from "@playwright/test";

/** Mocks the whole API. `/auth-rbac/me` answers 200 with an identity or the given status. */
export async function mockApi(page: Page, meStatus = 200) {
  await page.route((url) => url.pathname.startsWith("/api/"), (route) => {
    if (route.request().url().endsWith("/api/auth-rbac/login"))
      return route.fulfill({ json: { access_token: "tok", token_type: "bearer", expires_in: 900 } });
    return route.fulfill({
      status: meStatus,
      json:
        meStatus === 200
          ? {
              user_id: "u1",
              job_roles: ["software_developer"],
              department_id: null,
              capabilities: [{ area: "attendance", action: "read", scope: "self" }],
            }
          : {},
    });
  });
}

export const signIn = (page: Page) => page.addInitScript(() => sessionStorage.setItem("hrms.token", "tok"));
