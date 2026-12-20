"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Spinner } from "@/components/ui";
import { getSupabase } from "@/lib/supabase/client";
import { homeFor, useSession } from "@/lib/session";

/** Sends each user to the dashboard for their role. */
export default function DashboardRedirect() {
  const { loading, user, profile } = useSession();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    getSupabase()
      .rpc("claim_patient_record")
      .then(() => router.replace(homeFor(profile?.role)));
  }, [loading, user, profile, router]);

  return <Spinner label="Opening your dashboard…" />;
}
