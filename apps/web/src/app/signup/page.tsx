"use client";

import { useState } from "react";
import Link from "next/link";
import { Alert, Button, Card, Input, Label } from "@/components/ui";
import { getSupabase, supabaseConfigured } from "@/lib/supabase/client";

export default function SignupPage() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const { error } = await getSupabase().auth.signUp({
      email,
      password,
      options: { data: { full_name: name }, emailRedirectTo: `${window.location.origin}/auth/callback` },
    });
    setBusy(false);
    if (error) setError(error.message);
    else setDone(true);
  }

  if (!supabaseConfigured()) {
    return <Alert kind="warning" title="Accounts are not configured">Set the Supabase environment variables to enable sign-up.</Alert>;
  }

  return (
    <div className="mx-auto max-w-sm">
      <h1 className="mb-1 text-2xl font-semibold">Create an account</h1>
      <p className="mb-6 text-sm text-muted">
        New accounts are patient accounts. If your doctor registered you with this e-mail, your record is linked automatically. Doctor accounts are
        enabled by an administrator.
      </p>
      <Card>
        {done ? (
          <Alert kind="success" title="Check your inbox">
            We sent a confirmation link to {email}. After confirming, <Link href="/login" className="text-brand underline">sign in</Link>.
          </Alert>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            {error && <Alert kind="error" title={error} />}
            <div>
              <Label htmlFor="name">Full name</Label>
              <Input id="name" required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div>
              <Label htmlFor="email">Email</Label>
              <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div>
              <Label htmlFor="password">Password</Label>
              <Input id="password" type="password" autoComplete="new-password" minLength={8} required value={password} onChange={(e) => setPassword(e.target.value)} />
              <p className="mt-1 text-xs text-subtle">At least 8 characters.</p>
            </div>
            <label className="flex items-start gap-2 text-xs text-muted">
              <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5" required />
              I understand this is an academic research tool, not a medical service, and I agree to the{" "}
              <Link href="/privacy" className="text-brand underline">privacy notice</Link>.
            </label>
            <Button type="submit" loading={busy} disabled={!consent} className="w-full">
              Create account
            </Button>
          </form>
        )}
      </Card>
    </div>
  );
}
