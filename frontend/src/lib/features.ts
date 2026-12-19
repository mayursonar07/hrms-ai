import type { ReactNode } from "react";

export type NavItem = { to: string; label: string; capability?: { area: string; action: string } };
export type FeatureRoute = NavItem & { path: string; element: ReactNode };

// A feature appears in the portal by adding src/features/<name>/route.tsx with a default FeatureRoute.
const modules = import.meta.glob<{ default: FeatureRoute }>("../features/*/route.tsx", { eager: true });
export const featureRoutes = Object.values(modules).map((m) => m.default);
