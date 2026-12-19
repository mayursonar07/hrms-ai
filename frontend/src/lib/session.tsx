import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { ApiError, api, clearToken, getToken, setToken } from "./api/client";

export type Capability = { area: string; action: string; scope: string };
export type Session = {
  user_id: string;
  job_roles: string[];
  department_id: string | null;
  capabilities: Capability[];
  must_change_password?: boolean;
};

/** Who is signed in and what they may do, as the server says. */
export const fetchSession = async () => (await api("get", "/auth-rbac/me")) as unknown as Session;

type State = {
  session: Session | null;
  loading: boolean;
  error: string | null;
  signIn: (username: string, password: string) => Promise<boolean>;
  signOut: () => void;
  reload: () => Promise<boolean>;
};

const Ctx = createContext<State | null>(null);
const WIDTH = ["self", "direct_reports", "subtree", "all"];

export function SessionProvider({
  children,
  load = fetchSession,
}: {
  children: ReactNode;
  load?: () => Promise<Session>;
}) {
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(!!getToken());
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setSession(await load());
      return true;
    } catch (e) {
      setSession(null);
      if (e instanceof ApiError && e.status === 401) clearToken();
      else setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
      return false;
    } finally {
      setLoading(false);
    }
  }, [load]);

  useEffect(() => {
    if (getToken()) void refresh();
    else setLoading(false);
  }, [refresh]);

  useEffect(() => {
    const expire = () => setSession(null);
    window.addEventListener("session-expired", expire);
    return () => window.removeEventListener("session-expired", expire);
  }, []);

  const signIn = async (username: string, password: string) => {
    setError(null);
    try {
      const res = (await api("post", "/auth-rbac/login", { body: { username, password } })) as unknown as {
        access_token: string;
      };
      setToken(res.access_token);
    } catch (e) {
      // A wrong password is a normal outcome; the sign-in page words it. Show other problems.
      if (!(e instanceof ApiError) || e.status !== 401) {
        setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
      }
      return false;
    }
    return refresh();
  };
  const signOut = () => {
    // Ends the server session and clears the refresh cookie; the page does not wait for it.
    void api("post", "/auth-rbac/logout").catch(() => {});
    clearToken();
    setSession(null);
  };

  return <Ctx.Provider value={{ session, loading, error, signIn, signOut, reload: refresh }}>{children}</Ctx.Provider>;
}

export function useSession() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useSession must be used inside SessionProvider");
  return ctx;
}

/** Widest server-granted capability for an area and action, or undefined. */
export function useCan(area: string, action: string): Capability | undefined {
  const { session } = useSession();
  return session?.capabilities
    .filter((c) => c.area === area && c.action === action)
    .sort((a, b) => WIDTH.indexOf(b.scope) - WIDTH.indexOf(a.scope))[0];
}
