"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ImageUp } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { getSupabase } from "@/lib/supabase/client";
import type { ScanOverview } from "@/lib/types";
import { fmtDate, normaliseImage, pct } from "@/lib/utils";
import { ClassBadge, ReportStatus, ScanStatus } from "./badges";
import { Alert, Button, EmptyState } from "./ui";

/** Doctor uploads a slice for a patient: re-encode → Storage → mri_scans row → analyse. */
export function ScanUploader({ patientId, userId }: { patientId: string; userId: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function onFile(file: File | undefined) {
    if (!file) return;
    setError(null);
    try {
      setBusy("Preparing image…");
      const { blob, width, height, sha256 } = await normaliseImage(file);
      const sb = getSupabase();
      const scanId = crypto.randomUUID();
      const path = `${patientId}/${scanId}.png`;
      setBusy("Uploading securely…");
      const up = await sb.storage.from("mri-scans").upload(path, blob, { contentType: "image/png", upsert: false });
      if (up.error) throw new Error(up.error.message);
      const ins = await sb.from("mri_scans").insert({
        id: scanId,
        patient_id: patientId,
        uploaded_by: userId,
        storage_path: path,
        original_filename: file.name.slice(0, 255),
        mime_type: "image/png",
        file_size_bytes: blob.size,
        sha256,
        width,
        height,
      });
      if (ins.error) {
        await sb.storage.from("mri-scans").remove([path]);
        throw new Error(ins.error.code === "23505" ? "This exact image was already uploaded for this patient." : ins.error.message);
      }
      setBusy("Running the 8-stage analysis…");
      await api.analyzeScan(scanId).catch((e: ApiError) => {
        // The scan is stored; the doctor can retry analysis from the scan page.
        setError(`Uploaded, but analysis did not complete: ${e.message}`);
      });
      router.push(`/scans/${scanId}`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <div>
      <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-border bg-background px-4 py-6 text-sm text-muted hover:border-brand hover:text-brand">
        <ImageUp className="size-5" aria-hidden />
        {busy ?? "Upload an axial MRI slice (PNG or JPEG, ≤ 10 MB)"}
        <input type="file" accept="image/png,image/jpeg" className="sr-only" disabled={!!busy} onChange={(e) => onFile(e.target.files?.[0])} />
      </label>
      {error && <div className="mt-3"><Alert kind="error" title={error} /></div>}
    </div>
  );
}

/** Scans table from the RLS-filtered v_scan_overview view. */
function fetchScans(patientId?: string, pendingOnly?: boolean) {
  let q = getSupabase().from("v_scan_overview").select("*").order("uploaded_at", { ascending: false }).limit(200);
  if (patientId) q = q.eq("patient_id", patientId);
  if (pendingOnly) q = q.or("report_status.is.null,report_status.neq.finalized");
  return q.then(({ data }) => (data as ScanOverview[]) ?? []);
}

export function useScans(filter?: { patientId?: string; pendingOnly?: boolean }) {
  const patientId = filter?.patientId;
  const pendingOnly = filter?.pendingOnly;
  const [rows, setRows] = useState<ScanOverview[] | null>(null);
  const reload = useCallback(() => fetchScans(patientId, pendingOnly).then(setRows), [patientId, pendingOnly]);
  useEffect(() => {
    let active = true;
    fetchScans(patientId, pendingOnly).then((r) => active && setRows(r));
    return () => {
      active = false;
    };
  }, [patientId, pendingOnly]);
  return { rows, reload };
}

export function ScanTable({ rows, showPatient = true, empty }: { rows: ScanOverview[]; showPatient?: boolean; empty: string }) {
  if (rows.length === 0) return <EmptyState title={empty} />;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted">
            {showPatient && <th className="py-2 pr-4 font-medium">Patient</th>}
            <th className="py-2 pr-4 font-medium">Uploaded</th>
            <th className="py-2 pr-4 font-medium">Status</th>
            <th className="py-2 pr-4 font-medium">AI result</th>
            <th className="py-2 pr-4 font-medium">Report</th>
            <th className="py-2 font-medium"><span className="sr-only">Open</span></th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.scan_id} className="border-b border-border last:border-0">
              {showPatient && (
                <td className="py-2.5 pr-4">
                  <p className="font-medium">{r.patient_name}</p>
                  <p className="tabular text-xs text-muted">{r.mrn}</p>
                </td>
              )}
              <td className="py-2.5 pr-4 text-muted">{fmtDate(r.uploaded_at)}</td>
              <td className="py-2.5 pr-4"><ScanStatus status={r.status} /></td>
              <td className="py-2.5 pr-4">
                {r.ai_class ? (
                  <span className="flex items-center gap-2">
                    <ClassBadge value={r.final_class ?? r.ai_class} />
                    <span className="tabular text-xs text-muted">{pct(r.ai_confidence, 0)}</span>
                  </span>
                ) : (
                  <span className="text-xs text-subtle">—</span>
                )}
              </td>
              <td className="py-2.5 pr-4"><ReportStatus status={r.report_status} /></td>
              <td className="py-2.5 text-right">
                <Link href={`/scans/${r.scan_id}`} className="text-sm text-brand hover:underline">Open</Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function RefreshButton({ onClick }: { onClick: () => void }) {
  return <Button variant="secondary" onClick={onClick}>Refresh</Button>;
}
