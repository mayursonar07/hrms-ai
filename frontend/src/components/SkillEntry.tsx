import { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { useDrawer } from "@/lib/drawer";

/** Opens the assistance a feature registered; renders nothing when none is registered. */
export function SkillEntry() {
  const { assistance, show } = useDrawer();
  useEffect(() => {
    if (!assistance) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        show(assistance);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [assistance, show]);
  if (!assistance) return null;
  return (
    <Button variant="outline" size="sm" onClick={() => show(assistance)} aria-keyshortcuts="Control+K Meta+K">
      Assistance <kbd className="text-xs text-muted-foreground">⌘K</kbd>
    </Button>
  );
}
