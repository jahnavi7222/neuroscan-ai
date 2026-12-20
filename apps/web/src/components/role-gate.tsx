"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { homeFor, useSession, type SessionState } from "@/lib/session";
import type { Role } from "@/lib/types";
import { Alert, Spinner } from "./ui";

/** Client-side role check for UX. Real enforcement is RLS in Postgres + JWT checks in the API. */
export function RoleGate({ roles, children }: { roles: Role[]; children: (s: SessionState) => ReactNode }) {
  const session = useSession();
  if (session.loading) return <Spinner />;
  if (!session.user) {
    return (
      <Alert kind="info" title="Please sign in">
        <Link href="/login" className="text-brand underline">Sign in</Link> to continue.
      </Alert>
    );
  }
  if (!session.profile || !roles.includes(session.profile.role)) {
    return (
      <Alert kind="warning" title="This area is not available for your account">
        Go to <Link href={homeFor(session.profile?.role)} className="text-brand underline">your dashboard</Link>.
      </Alert>
    );
  }
  return <>{children(session)}</>;
}
