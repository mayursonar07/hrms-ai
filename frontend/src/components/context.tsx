import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** Shows the scope the server returned. Renders nothing when none is supplied. */
export function ScopeBadge({ scope }: { scope?: string }) {
  if (!scope) return null;
  return (
    <span className="rounded-full bg-secondary px-2 py-0.5 text-xs font-medium text-secondary-foreground">
      Scope: {scope}
    </span>
  );
}

/** Lists sources the owning service supplied. Renders nothing when there are none. */
export function Citations({ items }: { items?: { label: string; href?: string }[] }) {
  if (!items?.length) return null;
  return (
    <ul aria-label="Sources" className="space-y-1 text-xs text-muted-foreground">
      {items.map(({ label, href }) => (
        <li key={label}>{href ? <a className="underline" href={href}>{label}</a> : label}</li>
      ))}
    </ul>
  );
}

/** Presents an action. It only displays state; the owning module passes its own buttons as children. */
export function ActionReview({
  title,
  status,
  children,
}: {
  title: string;
  status: "proposed" | "completed";
  children?: ReactNode;
}) {
  const proposed = status === "proposed";
  return (
    <section
      data-status={status}
      className={cn("space-y-2 rounded-lg border p-4", proposed ? "border-amber-300 bg-amber-50" : "border-emerald-300 bg-emerald-50")}
    >
      <p className="text-xs font-semibold uppercase">{proposed ? "Proposed — not yet done" : "Completed"}</p>
      <p className="text-sm font-medium">{title}</p>
      {children}
    </section>
  );
}
