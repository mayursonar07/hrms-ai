import type { ReactNode } from "react";
import { Navigate, Outlet } from "react-router-dom";
import { useCan, useSession } from "@/lib/session";
import { ErrorState, Loading } from "./State";

export function RequireAuth() {
  const { session, loading, error } = useSession();
  if (loading) return <Loading />;
  if (error) return <ErrorState message={error} />;
  if (!session) return <Navigate to="/login" replace />;
  // A temporary password must be replaced before anything else is usable.
  return session.must_change_password ? <Navigate to="/change-password" replace /> : <Outlet />;
}

export function RequireCapability({
  area,
  action,
  children,
  fallback = null,
}: {
  area: string;
  action: string;
  children: ReactNode;
  fallback?: ReactNode;
}) {
  return useCan(area, action) ? children : fallback;
}
