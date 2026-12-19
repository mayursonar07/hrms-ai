import { NavLink } from "react-router-dom";
import type { NavItem } from "@/lib/features";
import { cn } from "@/lib/utils";
import { RequireCapability } from "./guards";

export function Sidebar({ items }: { items: NavItem[] }) {
  return (
    <nav aria-label="Main" className="flex gap-1 overflow-x-auto border-b bg-card p-2 md:w-56 md:flex-col md:border-r md:border-b-0 md:p-4">
      {items.map(({ to, label, capability }) => {
        const link = (
          <NavLink
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              cn(
                "rounded-md px-3 py-2 text-sm font-medium whitespace-nowrap text-muted-foreground hover:bg-accent",
                isActive && "bg-accent text-accent-foreground",
              )
            }
          >
            {label}
          </NavLink>
        );
        return capability ? (
          <RequireCapability key={to} {...capability}>
            {link}
          </RequireCapability>
        ) : (
          <span key={to}>{link}</span>
        );
      })}
    </nav>
  );
}
