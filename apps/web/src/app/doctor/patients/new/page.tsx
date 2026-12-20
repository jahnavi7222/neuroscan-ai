"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { RoleGate } from "@/components/role-gate";
import { Alert, Button, Card, Input, Label, PageHeader, Select, Textarea } from "@/components/ui";
import { getSupabase } from "@/lib/supabase/client";

function NewPatientForm({ userId }: { userId: string }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const num = (k: string) => (f.get(k) ? Number(f.get(k)) : null);
    setBusy(true);
    setError(null);
    const { data, error } = await getSupabase()
      .from("patients")
      .insert({
        full_name: String(f.get("full_name")).trim(),
        invite_email: String(f.get("invite_email") || "").trim().toLowerCase() || null,
        date_of_birth: f.get("date_of_birth") || null,
        sex: f.get("sex") || null,
        education_years: num("education_years"),
        mmse_score: num("mmse_score"),
        cdr_score: f.get("cdr_score") ? Number(f.get("cdr_score")) : null,
        family_history: f.get("family_history") === "yes" ? true : f.get("family_history") === "no" ? false : null,
        notes: String(f.get("notes") || "") || null,
        created_by: userId,
      })
      .select("id")
      .single();
    setBusy(false);
    if (error) setError(error.message);
    else router.push(`/doctor/patients/${data.id}`);
  }

  return (
    <Card className="max-w-2xl">
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        {error && <div className="sm:col-span-2"><Alert kind="error" title={error} /></div>}
        <div className="sm:col-span-2">
          <Label htmlFor="full_name">Full name *</Label>
          <Input id="full_name" name="full_name" required maxLength={120} />
        </div>
        <div>
          <Label htmlFor="date_of_birth">Date of birth</Label>
          <Input id="date_of_birth" name="date_of_birth" type="date" max={new Date().toISOString().slice(0, 10)} />
        </div>
        <div>
          <Label htmlFor="sex">Sex</Label>
          <Select id="sex" name="sex" defaultValue="">
            <option value="">—</option>
            <option value="F">Female</option>
            <option value="M">Male</option>
            <option value="O">Other</option>
          </Select>
        </div>
        <div>
          <Label htmlFor="mmse_score">MMSE (0–30)</Label>
          <Input id="mmse_score" name="mmse_score" type="number" min={0} max={30} />
        </div>
        <div>
          <Label htmlFor="cdr_score">CDR</Label>
          <Select id="cdr_score" name="cdr_score" defaultValue="">
            <option value="">—</option>
            {["0", "0.5", "1", "2", "3"].map((v) => <option key={v} value={v}>{v}</option>)}
          </Select>
        </div>
        <div>
          <Label htmlFor="education_years">Years of education</Label>
          <Input id="education_years" name="education_years" type="number" min={0} max={30} />
        </div>
        <div>
          <Label htmlFor="family_history">Family history of dementia</Label>
          <Select id="family_history" name="family_history" defaultValue="">
            <option value="">Unknown</option>
            <option value="yes">Yes</option>
            <option value="no">No</option>
          </Select>
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="invite_email">Patient e-mail (optional)</Label>
          <Input id="invite_email" name="invite_email" type="email" />
          <p className="mt-1 text-xs text-subtle">If the patient signs up with this e-mail, they get access to their finalized reports.</p>
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="notes">Clinical notes</Label>
          <Textarea id="notes" name="notes" maxLength={4000} />
        </div>
        <div className="sm:col-span-2">
          <Button type="submit" loading={busy}>Create patient</Button>
        </div>
      </form>
    </Card>
  );
}

export default function NewPatientPage() {
  return (
    <RoleGate roles={["doctor", "admin"]}>
      {({ user }) => (
        <>
          <PageHeader title="Add patient" sub="A medical record number (MRN) is generated automatically. You become the primary doctor." />
          <NewPatientForm userId={user!.id} />
        </>
      )}
    </RoleGate>
  );
}
