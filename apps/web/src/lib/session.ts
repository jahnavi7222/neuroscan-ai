"use client";

import { useEffect, useState } from "react";
import type { User } from "@supabase/supabase-js";
import { getSupabase, supabaseConfigured } from "./supabase/client";
import type { Profile } from "./types";

export interface SessionState {
  loading: boolean;
  user: User | null;
  profile: Profile | null;
}

/** Current auth user + profile (role). Re-renders on sign-in/out. */
export function useSession(): SessionState {
  const [state, setState] = useState<SessionState>(() => ({ loading: supabaseConfigured(), user: null, profile: null }));

  useEffect(() => {
    if (!supabaseConfigured()) return;
    const sb = getSupabase();
    let cancelled = false;

    async function load(user: User | null) {
      if (!user) {
        if (!cancelled) setState({ loading: false, user: null, profile: null });
        return;
      }
      const { data } = await sb
        .from("profiles")
        .select("id, role, full_name, email, phone")
        .eq("id", user.id)
        .maybeSingle();
      if (!cancelled) setState({ loading: false, user, profile: (data as Profile) ?? null });
    }

    sb.auth.getUser().then(({ data }) => load(data.user));
    const { data: sub } = sb.auth.onAuthStateChange((_event, session) => {
      load(session?.user ?? null);
    });
    return () => {
      cancelled = true;
      sub.subscription.unsubscribe();
    };
  }, []);

  return state;
}

export function homeFor(role: Profile["role"] | undefined): string {
  if (role === "admin") return "/admin";
  if (role === "doctor") return "/doctor";
  return "/patient";
}
