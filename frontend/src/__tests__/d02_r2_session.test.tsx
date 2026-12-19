import { screen } from "@testing-library/react";
import App from "@/App";
import { RequireCapability } from "@/components/guards";
import { Sidebar } from "@/components/Sidebar";
import { ApiError, getToken, setToken } from "@/lib/api/client";
import { renderAt, session } from "./helpers";

beforeEach(() => sessionStorage.clear());

it("redirects to login when signed out", async () => {
  renderAt(<App />);
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
});

it("sends a 401 back to login and clears the token", async () => {
  setToken("old");
  renderAt(<App />, "/", async () => {
    throw new ApiError(401, "expired");
  });
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  expect(getToken()).toBeNull();
});

it.todo("TODO(post-dev): shows a not-permitted message on 403 — 403 shows the server's access message");

const items = [
  { to: "/", label: "Home" },
  { to: "/pay", label: "Pay", capability: { area: "salary", action: "read" } },
  { to: "/audit", label: "Audit", capability: { area: "audit", action: "read" } },
];

it.todo("TODO(post-dev): filters navigation by server capabilities, unioning multiple roles — multi-role capabilities are unioned in the sidebar");

it("hides items without capability, whatever the persona label says", async () => {
  setToken("tok");
  renderAt(
    <>
      <Sidebar items={items} />
      <RequireCapability area="audit" action="read">
        <p>hr admin console</p>
      </RequireCapability>
    </>,
    "/",
    async () => session({ job_roles: ["hr_head"], capabilities: [] }),
  );
  expect(await screen.findByRole("link", { name: "Home" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Audit" })).not.toBeInTheDocument();
  expect(screen.queryByText("hr admin console")).not.toBeInTheDocument();
});

it.todo("TODO(post-dev): shows only the scope the server returned — drawer shows only server-returned scope");
