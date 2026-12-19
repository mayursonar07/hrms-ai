import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "@/App";
import { api, getToken, setToken } from "@/lib/api/client";
import { mockFetch, renderAt, session } from "@/__tests__/helpers";

beforeEach(() => sessionStorage.clear());

const json = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status });
const urlOf = (call: unknown[]) => String(call[0]);

it("signs in with a username and password, not a pasted token", async () => {
  const fetchMock = vi.fn(async (url: string) =>
    String(url).endsWith("/auth-rbac/login") ? json(200, { access_token: "fresh" }) : json(200),
  );
  vi.stubGlobal("fetch", fetchMock);
  renderAt(<App />, "/login", async () => session({ job_roles: ["ceo"] }));
  expect(screen.queryByLabelText("Access token")).not.toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("Username"), " Ceo ");
  await userEvent.type(screen.getByLabelText("Password"), "correct-horse-battery");
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("heading", { name: "Welcome" })).toBeInTheDocument();
  const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
  expect(url).toBe("/api/auth-rbac/login");
  expect(JSON.parse(init.body as string)).toEqual({ username: "Ceo", password: "correct-horse-battery" });
  expect(getToken()).toBe("fresh");
});

it.todo("TODO(post-dev): shows one generic message for a wrong password and stays on the page — 401 shows 'Could not sign in', stays on Sign in");

it("renews an expired access token once from the refresh cookie, then retries", async () => {
  setToken("old");
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (String(url).endsWith("/auth-rbac/refresh")) return json(200, { access_token: "new" });
    const auth = (init?.headers as Record<string, string>).Authorization;
    return auth === "Bearer new" ? json(200, { user_id: "u1" }) : json(401);
  });
  vi.stubGlobal("fetch", fetchMock);
  expect(await api("get", "/auth-rbac/me")).toEqual({ user_id: "u1" });
  expect(getToken()).toBe("new");
  expect(fetchMock.mock.calls.map(urlOf)).toEqual([
    "/api/auth-rbac/me",
    "/api/auth-rbac/refresh",
    "/api/auth-rbac/me",
  ]);
});

it.todo("TODO(post-dev): signs out when renewing fails, and does not loop — failed refresh clears token; exactly 2 calls");

it.todo("TODO(post-dev): does not try to renew around a failed sign-in — login 401 is not retried via refresh");

it.todo("TODO(post-dev): signing out tells the server — Sign out posts /auth-rbac/logout and clears token");

it("sends a temporary-password account to the change-password page first", async () => {
  setToken("tok");
  renderAt(<App />, "/", async () => session({ must_change_password: true }));
  expect(await screen.findByRole("heading", { name: "Choose a new password" })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Welcome" })).not.toBeInTheDocument();
});

it.todo("TODO(post-dev): shows the People page only to people who can write the directory — People link needs directory:write");

it("creates an employee with a username and temporary password", async () => {
  setToken("tok");
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "POST") return json(201, { id: "e9", name: "Nia", job_roles: ["software_tester"] });
    return json(200, [{ id: "m1", name: "Maya", job_roles: ["engineering_manager"], employment_status: "active" }]);
  });
  vi.stubGlobal("fetch", fetchMock);
  renderAt(<App />, "/people", async () =>
    session({ capabilities: [{ area: "directory", action: "write", scope: "all" }] }),
  );
  await userEvent.type(await screen.findByLabelText("Full name"), "Nia");
  await userEvent.type(screen.getByLabelText("Username"), "nia");
  await userEvent.type(screen.getByLabelText("Temporary password"), "temp-pass-12345");
  await userEvent.selectOptions(screen.getByLabelText("Job role"), "software_tester");
  await userEvent.selectOptions(await screen.findByLabelText("Reports to"), "m1");
  await userEvent.click(screen.getByRole("button", { name: "Create account" }));
  expect(await screen.findByRole("status")).toHaveTextContent("Created Nia");
  const post = fetchMock.mock.calls.find((c) => (c[1] as RequestInit | undefined)?.method === "POST")!;
  expect(JSON.parse((post[1] as RequestInit).body as string)).toEqual({
    name: "Nia",
    job_roles: ["software_tester"],
    manager_id: "m1",
    username: "nia",
    temporary_password: "temp-pass-12345",
  });
});

it.todo("TODO(post-dev): shows the server's rule message, for example a taken username — 409 detail shown in an alert");
