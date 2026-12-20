"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { UserPlus } from "lucide-react";
import { ClassBadge } from "@/components/badges";
import { RoleGate } from "@/components/role-gate";
import { ScanTable, useScans } from "@/components/scans";
import { Card, CardTitle, EmptyState, Input, PageHeader, Spinner, Stat } from "@/components/ui";
import type { AdClass } from "@/lib/constants";
import { getSupabase } from "@/lib/supabase/client";
import type { Patient } from "@/lib/types";
import { age } from "@/lib/utils";

type Row = Patient & { latest?: { ai_class: AdClass | null; final_class: AdClass | null } };

function DoctorHome() {
  const [patients, setPatients] = useState<Row[] | null>(null);
  const [q, setQ] = useState("");
  const { rows: pending } = useScans({ pendingOnly: true });
  const { rows: all } = useScans();

  useEffect(() => {
    const sb = getSupabase();
    Promise.all([
      sb.from("patients").select("*").order("created_at", { ascending: false }),
      sb.from("v_patient_latest_result").select("patient_id, ai_class, final_class"),
    ]).then(([p, l]) => {
      const latest = new Map((l.data ?? []).map((r) => [r.patient_id, r]));
      setPatients(((p.data as Patient[]) ?? []).map((pt) => ({ ...pt, latest: latest.get(pt.id) })));
    });
  }, []);

  const filtered = useMemo(
    () =>
      (patients ?? []).filter(
        (p) => !q || p.full_name.toLowerCase().includes(q.toLowerCase()) || p.mrn.toLowerCase().includes(q.toLowerCase()),
      ),
    [patients, q],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Doctor dashboard"
        sub="Your assigned patients, scans awaiting review and recent analyses."
        action={
          <Link href="/doctor/patients/new" className="inline-flex items-center gap-2 rounded-lg bg-brand px-4 py-2 text-sm font-medium text-white hover:bg-brand-hover">
            <UserPlus className="size-4" aria-hidden /> Add patient
          </Link>
        }
      />
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="Patients" value={patients?.length ?? "—"} />
        <Stat label="Awaiting review" value={pending?.filter((r) => r.status === "completed").length ?? "—"} hint="analysed, report not finalized" />
        <Stat label="Scans total" value={all?.length ?? "—"} />
      </div>

      <Card>
        <CardTitle sub="Analysed scans whose report is not yet finalized">Review worklist</CardTitle>
        {pending ? <ScanTable rows={pending} empty="Nothing waiting for review." /> : <Spinner />}
      </Card>

      <Card>
        <CardTitle action={<Input placeholder="Search name or MRN" value={q} onChange={(e) => setQ(e.target.value)} className="w-56" />}>
          Patients
        </CardTitle>
        {!patients ? (
          <Spinner />
        ) : filtered.length === 0 ? (
          <EmptyState title="No patients yet">Add a patient to upload their first MRI scan.</EmptyState>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted">
                  <th className="py-2 pr-4 font-medium">Patient</th>
                  <th className="py-2 pr-4 font-medium">Age / Sex</th>
                  <th className="py-2 pr-4 font-medium">MMSE</th>
                  <th className="py-2 pr-4 font-medium">CDR</th>
                  <th className="py-2 pr-4 font-medium">Latest result</th>
                  <th className="py-2 font-medium"><span className="sr-only">Open</span></th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((p) => (
                  <tr key={p.id} className="border-b border-border last:border-0">
                    <td className="py-2.5 pr-4">
                      <p className="font-medium">{p.full_name}</p>
                      <p className="tabular text-xs text-muted">{p.mrn}{p.profile_id ? " · has login" : ""}</p>
                    </td>
                    <td className="tabular py-2.5 pr-4 text-muted">{age(p.date_of_birth)} / {p.sex ?? "—"}</td>
                    <td className="tabular py-2.5 pr-4">{p.mmse_score ?? "—"}</td>
                    <td className="tabular py-2.5 pr-4">{p.cdr_score ?? "—"}</td>
                    <td className="py-2.5 pr-4"><ClassBadge value={p.latest?.final_class ?? p.latest?.ai_class} /></td>
                    <td className="py-2.5 text-right">
                      <Link href={`/doctor/patients/${p.id}`} className="text-brand hover:underline">Open</Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

export default function DoctorPage() {
  return <RoleGate roles={["doctor", "admin"]}>{() => <DoctorHome />}</RoleGate>;
}
