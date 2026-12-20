"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { RoleGate } from "@/components/role-gate";
import { ScanTable, ScanUploader, useScans } from "@/components/scans";
import { Alert, Card, CardTitle, PageHeader, Spinner } from "@/components/ui";
import { getSupabase } from "@/lib/supabase/client";
import type { Patient } from "@/lib/types";
import { age, fmtDate } from "@/lib/utils";

function Field({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted">{k}</dt>
      <dd className="tabular text-sm font-medium">{v ?? "—"}</dd>
    </div>
  );
}

function PatientDetail({ id, userId }: { id: string; userId: string }) {
  const [patient, setPatient] = useState<Patient | null | undefined>(undefined);
  const { rows } = useScans({ patientId: id });

  useEffect(() => {
    getSupabase().from("patients").select("*").eq("id", id).maybeSingle().then(({ data }) => setPatient(data as Patient | null));
  }, [id]);

  if (patient === undefined) return <Spinner />;
  if (!patient) return <Alert kind="warning" title="Patient not found or not assigned to you" />;

  return (
    <div className="space-y-6">
      <PageHeader title={patient.full_name} sub={`${patient.mrn} · registered ${fmtDate(patient.created_at)}`} />
      <Card>
        <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Field k="Age" v={age(patient.date_of_birth)} />
          <Field k="Sex" v={patient.sex} />
          <Field k="MMSE" v={patient.mmse_score} />
          <Field k="CDR" v={patient.cdr_score} />
          <Field k="Education (years)" v={patient.education_years} />
          <Field k="Family history" v={patient.family_history == null ? "Unknown" : patient.family_history ? "Yes" : "No"} />
          <Field k="Patient login" v={patient.profile_id ? "Linked" : patient.invite_email ? `Invited (${patient.invite_email})` : "None"} />
        </dl>
        {patient.notes && <p className="mt-4 whitespace-pre-wrap border-t border-border pt-4 text-sm text-muted">{patient.notes}</p>}
      </Card>
      <Card>
        <CardTitle sub="The image is re-encoded in your browser, stored privately, then analysed by both models.">New MRI scan</CardTitle>
        <ScanUploader patientId={patient.id} userId={userId} />
      </Card>
      <Card>
        <CardTitle>Scan history</CardTitle>
        {rows ? <ScanTable rows={rows} showPatient={false} empty="No scans yet." /> : <Spinner />}
      </Card>
    </div>
  );
}

export default function PatientDetailPage() {
  const { id } = useParams<{ id: string }>();
  return <RoleGate roles={["doctor", "admin"]}>{({ user }) => <PatientDetail id={id} userId={user!.id} />}</RoleGate>;
}
