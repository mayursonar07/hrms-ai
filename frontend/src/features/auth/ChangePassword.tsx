import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { Loading } from "@/components/State";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api/client";
import { useSession } from "@/lib/session";

const inputClass = "w-full rounded-md border bg-background px-3 py-2";

/** Shown first when an account still has a temporary password. */
export function ChangePassword() {
  const { session, loading, reload, signOut } = useSession();
  const navigate = useNavigate();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  if (loading) return <Loading />;
  if (!session) return <Navigate to="/login" replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setMessage(null);
    try {
      await api("post", "/auth-rbac/change-password", {
        body: { current_password: current, new_password: next },
      });
      await reload();
      navigate("/", { replace: true });
    } catch (err) {
      setMessage(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
    }
  };

  return (
    <main className="grid min-h-screen place-items-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-xl border bg-card p-6 shadow-sm">
        <h1 className="text-xl font-semibold">Choose a new password</h1>
        <p className="text-sm text-muted-foreground">
          {session.must_change_password
            ? "Your password is temporary. Set your own to continue."
            : "Use at least 12 characters."}
        </p>
        <label className="block space-y-1 text-sm">
          Current password
          <input
            type="password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            className={inputClass}
            autoComplete="current-password"
            required
          />
        </label>
        <label className="block space-y-1 text-sm">
          New password
          <input
            type="password"
            value={next}
            onChange={(e) => setNext(e.target.value)}
            className={inputClass}
            autoComplete="new-password"
            minLength={12}
            required
          />
        </label>
        {message && (
          <p role="alert" className="text-sm text-destructive">
            {message}
          </p>
        )}
        <div className="flex gap-2">
          <Button type="submit" className="flex-1">
            Change password
          </Button>
          <Button type="button" variant="outline" onClick={signOut}>
            Sign out
          </Button>
        </div>
      </form>
    </main>
  );
}
