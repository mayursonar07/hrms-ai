import type { ReactElement } from "react";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { SessionProvider } from "@/lib/session";
import { DrawerProvider } from "@/lib/drawer";
import type { Session } from "@/lib/session";

export const session = (over: Partial<Session> = {}): Session => ({
  user_id: "u1",
  job_roles: ["software_developer"],
  department_id: null,
  capabilities: [{ area: "attendance", action: "read", scope: "self" }],
  ...over,
});

export function renderAt(ui: ReactElement, path = "/", load = async () => session()) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider load={load}>
        <DrawerProvider>{ui}</DrawerProvider>
      </SessionProvider>
    </MemoryRouter>,
  );
}

export const mockFetch = (status: number, body: unknown = {}) => {
  const fn = vi.fn(async () => new Response(JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fn);
  return fn;
};
