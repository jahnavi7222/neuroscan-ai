"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Alert, Button, Card, Input, Label } from "@/components/ui";
import { getSupabase, supabaseConfigured } from "@/lib/supabase/client";
import { homeFor } from "@/lib/session";

function LoginForm() {
  const router = useRouter();
  const next = useSearchParams().get("next");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const sb = getSupabase();
    const { data, error } = await sb.auth.signInWithPassword({ email, password });
    if (error || !data.user) {
      setError(error?.message ?? "Sign-in failed");
      setBusy(false);
      return;
    }
    await sb.rpc("claim_patient_record"); // link a doctor-created record to this login, if any
    const { data: profile } = await sb.from("profiles").select("role").eq("id", data.user.id).maybeSingle();
    router.replace(next && next.startsWith("/") ? next : homeFor(profile?.role));
    router.refresh();
  }

  if (!supabaseConfigured()) {
    return <Alert kind="warning" title="Accounts are not configured">Set the Supabase environment variables to enable sign-in.</Alert>;
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      {error && <Alert kind="error" title={error} />}
      <div>
        <Label htmlFor="email">Email</Label>
        <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      </div>
      <div>
        <Label htmlFor="password">Password</Label>
        <Input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
      </div>
      <Button type="submit" loading={busy} className="w-full">
        Sign in
      </Button>
      <p className="text-center text-sm text-muted">
        New here?{" "}
        <Link href="/signup" className="text-brand underline">
          Create an account
        </Link>
      </p>
    </form>
  );
}

export default function LoginPage() {
  return (
    <div className="mx-auto max-w-sm">
      <h1 className="mb-1 text-2xl font-semibold">Sign in</h1>
      <p className="mb-6 text-sm text-muted">Doctors, patients and administrators use the same sign-in.</p>
      <Card>
        <Suspense>
          <LoginForm />
        </Suspense>
      </Card>
    </div>
  );
}
