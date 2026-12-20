"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ClassBadge, ReportStatus } from "@/components/badges";
import { RoleGate } from "@/components/role-gate";
import { useScans } from "@/components/scans";
import { Alert, Card, CardTitle, EmptyState, PageHeader, Spinner } from "@/components/ui";
import { getSupabase } from "@/lib/supabase/client";
import type { Patient } from "@/lib/types";
import { age, fmtDate } from "@/lib/utils";

function PatientHome() {
  const [me, setMe] = useState<Patient | null | undefined>(undefined);
  const { rows } = useScans();

  useEffect(() => {
    const sb = getSupabase();
    sb.rpc("claim_patient_record").then(() =>
      sb.from("patients").select("*").limit(1).maybeSingle().then(({ data }) => setMe(data as Patient | null)),
    );
  }, []);

  if (me === undefined) return <Spinner />;

  return (
    <div className="space-y-6">
      <PageHeader title="My health record" sub="Your MRI scans and the reports your doctor has finalized." />
      {!me ? (
        <Alert kind="info" title="No medical record is linked to your account yet">
          Ask your doctor to register you with the same e-mail address you used to sign up. Meanwhile you can use the{" "}
          <Link href="/chat" className="text-brand underline">assistant</Link> or <Link href="/demo" className="text-brand underline">try the model</Link>.
        </Alert>
      ) : (
        <Card>
          <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4 text-sm">
            <div><dt className="text-xs text-muted">Name</dt><dd className="font-medium">{me.full_name}</dd></div>
            <div><dt className="text-xs text-muted">MRN</dt><dd className="tabular font-medium">{me.mrn}</dd></div>
            <div><dt className="text-xs text-muted">Age</dt><dd className="tabular font-medium">{age(me.date_of_birth)}</dd></div>
            <div><dt className="text-xs text-muted">Registered</dt><dd className="font-medium">{fmtDate(me.created_at)}</dd></div>
          </dl>
        </Card>
      )}
      <Card>
        <CardTitle>My scans</CardTitle>
        {!rows ? (
          <Spinner />
        ) : rows.length === 0 ? (
          <EmptyState title="No scans yet" />
        ) : (
          <ul className="divide-y divide-border">
            {rows.map((r) => (
              <li key={r.scan_id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <p className="text-sm font-medium">MRI scan · {fmtDate(r.uploaded_at)}</p>
                  <div className="mt-1 flex items-center gap-3">
                    <ReportStatus status={r.report_status} />
                    {r.report_status === "finalized" && <ClassBadge value={r.final_class} />}
                  </div>
                </div>
                {r.report_status === "finalized" ? (
                  <Link href={`/scans/${r.scan_id}`} className="text-sm text-brand hover:underline">View report</Link>
                ) : (
                  <span className="text-xs text-muted">Awaiting doctor review</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

export default function PatientPage() {
  return <RoleGate roles={["patient"]}>{() => <PatientHome />}</RoleGate>;
}
