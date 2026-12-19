import { Suspense } from "react";
import { Outlet } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { useDrawer } from "@/lib/drawer";
import { featureRoutes } from "@/lib/features";
import { useSession } from "@/lib/session";
import { Sidebar } from "./Sidebar";
import { SkillEntry } from "./SkillEntry";
import { Loading } from "./State";

const items = [{ to: "/", label: "Home" }, ...featureRoutes];

export function Shell() {
  const { content, hide } = useDrawer();
  const { signOut } = useSession();
  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex h-14 items-center justify-between border-b bg-card px-4">
        <span className="font-semibold">
          People<span className="text-primary">Desk</span>
        </span>
        <div className="flex items-center gap-2">
          <SkillEntry />
          <Button variant="ghost" size="sm" onClick={signOut}>
            Sign out
          </Button>
        </div>
      </header>
      <div className="flex flex-1 flex-col md:flex-row">
        <Sidebar items={items} />
        <main className="flex-1 p-4 md:p-8">
          <Suspense fallback={<Loading />}>
            <Outlet />
          </Suspense>
        </main>
      </div>
      <Sheet open={content !== null} onOpenChange={(o) => !o && hide()}>
        <SheetContent side="right">
          <SheetTitle className="sr-only">Details</SheetTitle>
          <div className="p-4">{content}</div>
        </SheetContent>
      </Sheet>
    </div>
  );
}
