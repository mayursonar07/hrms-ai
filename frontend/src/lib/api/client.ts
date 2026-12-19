import type { paths } from "./schema";

type Method = "get" | "post" | "put" | "patch" | "delete";
type Json<T> = T extends { content: { "application/json": infer R } } ? R : never;
type Ok<T> = T extends { responses: infer R }
  ? Json<R[200 & keyof R]> | Json<R[201 & keyof R]>
  : never;

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public fieldErrors: Record<string, string> = {},
  ) {
    super(message);
  }
}

const TOKEN_KEY = "hrms.token";
export const getToken = () => sessionStorage.getItem(TOKEN_KEY);
export const setToken = (token: string) => sessionStorage.setItem(TOKEN_KEY, token);
export const clearToken = () => sessionStorage.removeItem(TOKEN_KEY);

const SAFE_MESSAGES: Record<number, string> = {
  401: "Your session has expired. Please sign in again.",
  403: "You do not have access to this.",
  404: "We could not find that.",
  409: "That conflicts with existing data.",
  429: "Too many attempts. Please try again later.",
};

const API_BASE = import.meta.env.VITE_API_URL ?? "/api";
// Sign-in calls handle their own 401s; never try to renew around them.
const NO_RENEW = new Set(["/auth-rbac/login", "/auth-rbac/refresh", "/auth-rbac/logout"]);

let renewing: Promise<boolean> | null = null;

/** Swaps the refresh cookie for a new access token. One call at a time. */
export function renewToken(): Promise<boolean> {
  renewing ??= (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth-rbac/refresh`, { method: "POST" });
      if (!res.ok) return false;
      setToken(((await res.json()) as { access_token: string }).access_token);
      return true;
    } catch {
      return false;
    } finally {
      renewing = null;
    }
  })();
  return renewing;
}

export async function api<P extends keyof paths, M extends Method & keyof paths[P]>(
  method: M,
  path: P,
  init: { body?: unknown; params?: Record<string, string> } = {},
): Promise<Ok<paths[P][M]>> {
  const url = Object.entries(init.params ?? {}).reduce(
    (u, [k, v]) => u.replace(`{${k}}`, encodeURIComponent(v)),
    path as string,
  );
  const send = () => {
    const token = getToken();
    return fetch(`${API_BASE}${url}`, {
      method: method.toUpperCase(),
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
        ...(init.body !== undefined && { "Content-Type": "application/json" }),
      },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
    });
  };
  let res = await send();
  // An expired access token is renewed once from the refresh cookie, then retried.
  if (res.status === 401 && getToken() && !NO_RENEW.has(path as string) && (await renewToken())) {
    res = await send();
  }
  if (res.ok) return (res.status === 204 ? undefined : await res.json()) as Ok<paths[P][M]>;
  if (res.status === 401) {
    clearToken();
    window.dispatchEvent(new Event("session-expired"));
  }
  const fieldErrors: Record<string, string> = {};
  let message = SAFE_MESSAGES[res.status] ?? "Something went wrong. Please try again.";
  if (res.status === 422 || res.status === 409) {
    const { detail } = await res.json().catch(() => ({ detail: [] }));
    if (typeof detail === "string") {
      // The API's own rule messages (for example "Password must be at least 12 characters").
      fieldErrors.form = detail;
      message = detail;
    } else {
      for (const d of Array.isArray(detail) ? detail : [])
        fieldErrors[String(d.loc?.at(-1) ?? "form")] = String(d.msg);
      if (res.status === 422) message = "Some fields are invalid.";
    }
  }
  throw new ApiError(res.status, message, fieldErrors);
}
