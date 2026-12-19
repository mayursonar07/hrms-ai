import { Button } from "@/components/ui/button";
import { useDrawer } from "@/lib/drawer";
import { useSession } from "@/lib/session";
import { ScopeBadge } from "./context";
import { Empty } from "./State";

export function Home() {
  const { session } = useSession();
  const { show } = useDrawer();
  if (!session) return null;
  const { job_roles, capabilities } = session;

  const access = capabilities.length ? (
    <ul className="space-y-2">
      {capabilities.map(({ area, action, scope }) => (
        <li key={`${area}-${action}-${scope}`} className="flex items-center justify-between text-sm">
          <span className="capitalize">
            {area} · {action}
          </span>
          <ScopeBadge scope={scope} />
        </li>
      ))}
    </ul>
  ) : (
    <Empty message="No access has been granted yet." />
  );

  return (
    <section className="max-w-xl space-y-4">
      <h1 className="text-2xl font-semibold">Welcome</h1>
      <p className="text-muted-foreground">
        Signed in as {job_roles.length ? job_roles.join(", ").replaceAll("_", " ") : "an employee"}.
      </p>
      <Button
        variant="outline"
        onClick={() =>
          show(
            <div className="space-y-3">
              <h2 className="font-semibold">Your access</h2>
              {access}
            </div>,
          )
        }
      >
        View my access
      </Button>
    </section>
  );
}
