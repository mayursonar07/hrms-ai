import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { useSession } from "@/lib/session";

const inputClass = "w-full rounded-md border bg-background px-3 py-2";

export function Login() {
  const { session, signIn, loading, error } = useSession();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [failed, setFailed] = useState(false);
  if (session) return <Navigate to="/" replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setFailed(!(await signIn(username.trim(), password)));
  };

  return (
    <main className="grid min-h-screen place-items-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-xl border bg-card p-6 shadow-sm">
        <h1 className="text-xl font-semibold">Sign in</h1>
        <label className="block space-y-1 text-sm">
          Username
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className={inputClass}
            autoComplete="username"
            autoCapitalize="none"
            required
          />
        </label>
        <label className="block space-y-1 text-sm">
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={inputClass}
            autoComplete="current-password"
            required
          />
        </label>
        {(error || failed) && (
          <p role="alert" className="text-sm text-destructive">
            {error ?? "Could not sign in. Check your username and password and try again."}
          </p>
        )}
        <Button type="submit" className="w-full" disabled={loading}>
          Sign in
        </Button>
      </form>
    </main>
  );
}
