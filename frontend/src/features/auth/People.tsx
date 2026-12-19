import { useEffect, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api/client";

const ROLES = [
  "software_developer",
  "software_tester",
  "engineering_manager",
  "engineering_head",
  "hr_staff",
  "hr_head",
];
const inputClass = "w-full rounded-md border bg-background px-3 py-2";
const label = (role: string) => role.replaceAll("_", " ");

type Created = { id: string; name: string; job_roles: string[] };
type Person = Created & { employment_status: string };

/** Creates an employee together with a sign-in account. The server decides who may. */
export function People() {
  const [form, setForm] = useState({
    name: "",
    username: "",
    password: "",
    role: ROLES[0],
    managerId: "",
  });
  const [people, setPeople] = useState<Person[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [created, setCreated] = useState<{ username: string; employee: Created } | null>(null);
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm({ ...form, [key]: e.target.value });

  const loadPeople = () =>
    api("get", "/auth-rbac/employees")
      .then((list) => setPeople(list as unknown as Person[]))
      .catch(() => setPeople([]));
  useEffect(() => {
    void loadPeople();
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setCreated(null);
    try {
      const employee = (await api("post", "/auth-rbac/employees", {
        body: {
          name: form.name.trim(),
          job_roles: [form.role],
          manager_id: form.managerId.trim() || null,
          username: form.username.trim(),
          temporary_password: form.password,
        },
      })) as unknown as Created;
      setCreated({ username: form.username.trim().toLowerCase(), employee });
      setForm({ ...form, name: "", username: "", password: "", managerId: "" });
      void loadPeople();
    } catch (err) {
      setMessage(
        err instanceof ApiError
          ? (Object.values(err.fieldErrors).join(" ") || err.message)
          : "Something went wrong. Please try again.",
      );
    }
  };

  return (
    <section className="max-w-xl space-y-4">
      <h1 className="text-2xl font-semibold">People</h1>
      <p className="text-sm text-muted-foreground">
        Add an employee and give them a temporary password. They must change it the first time they sign in.
      </p>
      <form onSubmit={submit} className="space-y-4 rounded-xl border bg-card p-6">
        <label className="block space-y-1 text-sm">
          Full name
          <input className={inputClass} value={form.name} onChange={set("name")} required />
        </label>
        <label className="block space-y-1 text-sm">
          Username
          <input
            className={inputClass}
            value={form.username}
            onChange={set("username")}
            autoCapitalize="none"
            pattern="[A-Za-z0-9._\-]{3,64}"
            title="3-64 letters, numbers, dot, underscore or dash"
            required
          />
        </label>
        <label className="block space-y-1 text-sm">
          Temporary password
          <input
            type="password"
            className={inputClass}
            value={form.password}
            onChange={set("password")}
            autoComplete="new-password"
            minLength={12}
            required
          />
        </label>
        <label className="block space-y-1 text-sm">
          Job role
          <select className={inputClass} value={form.role} onChange={set("role")}>
            {ROLES.map((role) => (
              <option key={role} value={role}>
                {label(role)}
              </option>
            ))}
          </select>
        </label>
        <label className="block space-y-1 text-sm">
          Reports to
          <select className={inputClass} value={form.managerId} onChange={set("managerId")} required>
            <option value="">Choose a manager</option>
            {people
              .filter((p) => p.employment_status !== "terminated")
              .map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.job_roles.map(label).join(", ")})
                </option>
              ))}
          </select>
        </label>
        {message && (
          <p role="alert" className="text-sm text-destructive">
            {message}
          </p>
        )}
        <Button type="submit">Create account</Button>
      </form>
      {people.length > 0 && (
        <table className="w-full text-left text-sm">
          <caption className="pb-2 text-left font-medium">Employees you can see</caption>
          <thead className="text-muted-foreground">
            <tr>
              <th>Name</th>
              <th>Job roles</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {people.map((p) => (
              <tr key={p.id}>
                <td>{p.name}</td>
                <td>{p.job_roles.map(label).join(", ")}</td>
                <td>{p.employment_status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {created && (
        <p role="status" className="rounded-lg border p-4 text-sm">
          Created {created.employee.name} ({created.employee.job_roles.map(label).join(", ")}). Username:{" "}
          <strong>{created.username}</strong>.
        </p>
      )}
    </section>
  );
}
