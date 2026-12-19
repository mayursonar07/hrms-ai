import { createContext, useContext, useState, type ReactNode } from "react";

type Drawer = {
  content: ReactNode | null;
  show: (content: ReactNode) => void;
  hide: () => void;
  /** Set by a feature that offers assistance; the keyboard entry point opens only this. */
  assistance: ReactNode | null;
  setAssistance: (content: ReactNode | null) => void;
};

const Ctx = createContext<Drawer | null>(null);

export function DrawerProvider({ children }: { children: ReactNode }) {
  const [content, setContent] = useState<ReactNode | null>(null);
  const [assistance, setAssistance] = useState<ReactNode | null>(null);
  return (
    <Ctx.Provider value={{ content, show: setContent, hide: () => setContent(null), assistance, setAssistance }}>
      {children}
    </Ctx.Provider>
  );
}

export function useDrawer() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useDrawer must be used inside DrawerProvider");
  return ctx;
}
