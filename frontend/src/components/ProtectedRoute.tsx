import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { AppShellSkeleton } from "./ui";

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();

  // Wait for the /auth/me round-trip before deciding - there's no
  // JS-readable token to check synchronously anymore, the real session
  // lives in an httpOnly cookie only the server can verify. We don't yet
  // know which dashboard this resolves to, but every dashboard shares the
  // same shell (dark sidebar + light content), so that shell is what we
  // show instead of a bare spinner.
  if (loading) {
    return <AppShellSkeleton />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}
