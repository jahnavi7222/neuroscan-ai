"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Download, PlayCircle } from "lucide-react";
import { AnalysisView } from "@/components/analysis-view";
import { ClassBadge, ReportStatus, ScanStatus } from "@/components/badges";
import { ChatPanel } from "@/components/chat-panel";
import { RoleGate } from "@/components/role-gate";
import { Alert, Button, Card, CardTitle, Label, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { CLASSES, CLASS_LABEL, type AdClass } from "@/lib/constants";
import { getSupabase } from "@/lib/supabase/client";
import type { AnalysisResult, Patient, Report, Scan } from "@/lib/types";
import { fmtDate } from "@/lib/utils";

type ReportRow = Report & { analysis: AnalysisResult | null };

interface Loaded {
  scan: Scan;
  patient: Patient | null;
  report: ReportRow | null;
  images: Record<string, string>;
  originalUrl?: string;
}

async function loadScan(id: string): Promise<Loaded | null> {
  const sb = getSupabase();
  const { data: scan } = await sb.from("mri_scans").select("*").eq("id", id).maybeSingle();
  if (!scan) return null;
  const [{ data: patient }, { data: report }, original] = await Promise.all([
    sb.from("patients").select("*").eq("id", scan.patient_id).maybeSingle(),
    sb.from("reports").select("*").eq("scan_id", id).maybeSingle(),
    sb.storage.from("mri-scans").createSignedUrl(scan.storage_path, 300),
  ]);
  const images: Record<string, string> = {};
  if (report) {
    const keys = ["preprocessed", "cam_resnet18", "cam_swin_tiny", "cam_ensemble"];
    const { data } = await sb.storage.from("derived").createSignedUrls(keys.map((k) => `${scan.patient_id}/${id}/${k}.png`), 300);
    data?.forEach((d, i) => {
      if (d.signedUrl) images[keys[i]] = d.signedUrl;
    });
  }
  return { scan, patient, report, images, originalUrl: original.data?.signedUrl };
}

function ReviewForm({ report, userId, onSaved }: { report: ReportRow; userId: string; onSaved: () => void }) {
  const aiClass = report.analysis?.stages?.ensemble.predicted_class ?? null;
  const [finalClass, setFinalClass] = useState<AdClass | "">(report.final_class ?? aiClass ?? "");
  const [findings, setFindings] = useState(report.doctor_findings ?? "");
  const [recommendation, setRecommendation] = useState(report.recommendation ?? "");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function save(finalize: boolean) {
    if (finalize && !finalClass) return setError("Choose the final classification before finalizing.");
    if (finalize && !confirm("Finalize this report? It becomes visible to the patient and can no longer be edited.")) return;
    setBusy(finalize ? "finalize" : "draft");
    setError(null);
    const { error } = await getSupabase()
      .from("reports")
      .update({
        final_class: finalClass || null,
        doctor_agrees: finalClass && aiClass ? finalClass === aiClass : null,
        doctor_findings: findings || null,
        recommendation: recommendation || null,
        doctor_id: userId,
        status: finalize ? "finalized" : "pending_review",
      })
      .eq("id", report.id);
    setBusy(null);
    if (error) setError(error.message);
    else onSaved();
  }

  return (
    <div className="space-y-4 rounded-xl border border-border bg-background p-4">
      <p className="text-sm font-medium">Clinician review</p>
      {error && <Alert kind="error" title={error} />}
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <Label htmlFor="final_class">Final classification</Label>
          <Select id="final_class" value={finalClass} onChange={(e) => setFinalClass(e.target.value as AdClass)}>
            <option value="">— choose —</option>
            {CLASSES.map((c) => (
              <option key={c} value={c}>
                {CLASS_LABEL[c]}{c === aiClass ? " (AI prediction)" : ""}
              </option>
            ))}
          </Select>
          {finalClass && aiClass && finalClass !== aiClass && (
            <p className="mt-1 text-xs text-serious">You are overriding the AI prediction ({CLASS_LABEL[aiClass]}).</p>
          )}
        </div>
      </div>
      <div>
        <Label htmlFor="findings">Findings</Label>
        <Textarea id="findings" value={findings} onChange={(e) => setFindings(e.target.value)} maxLength={4000} placeholder="e.g. Mild bilateral hippocampal volume loss; ventricles within normal limits for age." />
      </div>
      <div>
        <Label htmlFor="recommendation">Recommendation</Label>
        <Textarea id="recommendation" value={recommendation} onChange={(e) => setRecommendation(e.target.value)} maxLength={2000} placeholder="e.g. Neuropsychological assessment; follow-up MRI in 12 months." />
      </div>
      <div className="flex flex-wrap gap-2">
        <Button variant="secondary" onClick={() => save(false)} loading={busy === "draft"}>Save draft</Button>
        <Button onClick={() => save(true)} loading={busy === "finalize"}>Finalize report</Button>
      </div>
    </div>
  );
}

function PdfButton({ reportId }: { reportId: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <div>
      <Button
        variant="secondary"
        loading={busy}
        onClick={async () => {
          setBusy(true);
          setError(null);
          try {
            const { url } = await api.reportPdf(reportId);
            window.open(url, "_blank", "noopener");
          } catch (e) {
            setError(e instanceof ApiError ? e.message : "Could not create the PDF");
          } finally {
            setBusy(false);
          }
        }}
      >
        <Download className="size-4" aria-hidden /> Download PDF report
      </Button>
      {error && <p className="mt-1 text-xs text-critical">{error}</p>}
    </div>
  );
}

function FinalizedSummary({ report }: { report: ReportRow }) {
  return (
    <div className="space-y-3 rounded-xl border border-border bg-background p-4 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-muted">Doctor&apos;s final classification:</span>
        <ClassBadge value={report.final_class} />
        <ReportStatus status={report.status} />
        <span className="text-xs text-muted">{fmtDate(report.finalized_at)}</span>
      </div>
      {report.doctor_findings && <p><span className="text-muted">Findings: </span>{report.doctor_findings}</p>}
      {report.recommendation && <p><span className="text-muted">Recommendation: </span>{report.recommendation}</p>}
      <PdfButton reportId={report.id} />
    </div>
  );
}

function ScanPage({ id, userId, isCareTeam }: { id: string; userId: string; isCareTeam: boolean }) {
  const [data, setData] = useState<Loaded | null | undefined>(undefined);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(() => loadScan(id).then(setData), [id]);
  useEffect(() => {
    reload();
  }, [reload]);
  useEffect(() => {
    if (data?.scan.status !== "processing") return;
    const t = setInterval(reload, 3000);
    return () => clearInterval(t);
  }, [data?.scan.status, reload]);

  async function runAnalysis() {
    setRunning(true);
    setError(null);
    try {
      await api.analyzeScan(id);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Analysis failed");
    } finally {
      setRunning(false);
      reload();
    }
  }

  if (data === undefined) return <Spinner />;
  if (data === null) return <Alert kind="warning" title="Scan not found, or you do not have access to it" />;
  const { scan, patient, report, images, originalUrl } = data;
  const result: AnalysisResult | null = report?.analysis ? { ...report.analysis, status: "completed", images } : null;
  const finalized = report?.status === "finalized";

  return (
    <div className="space-y-6">
      <PageHeader
        title={`MRI analysis — ${patient?.full_name ?? "patient"}`}
        sub={
          <span className="flex flex-wrap items-center gap-3">
            {patient && (isCareTeam ? <Link href={`/doctor/patients/${patient.id}`} className="text-brand hover:underline">{patient.mrn}</Link> : patient.mrn)}
            <span>Uploaded {fmtDate(scan.created_at)}</span>
            <ScanStatus status={scan.status} />
            {report && <ReportStatus status={report.status} />}
          </span>
        }
        action={
          isCareTeam && !finalized && scan.status !== "processing" ? (
            <Button onClick={runAnalysis} loading={running} variant={result ? "secondary" : "primary"}>
              <PlayCircle className="size-4" aria-hidden /> {result ? "Re-run analysis" : "Run analysis"}
            </Button>
          ) : null
        }
      />
      {error && <Alert kind="error" title={error} />}
      {scan.status === "rejected" && <Alert kind="warning" title="Rejected by input validation">{scan.rejection_reason}</Alert>}
      {scan.status === "failed" && <Alert kind="error" title="Analysis failed">{scan.rejection_reason} — try running it again.</Alert>}
      {scan.status === "processing" && <Spinner label="Analysis in progress…" />}

      {result ? (
        <AnalysisView
          result={result}
          originalUrl={originalUrl}
          fileName={scan.original_filename ?? undefined}
          reportSlot={
            finalized ? (
              <FinalizedSummary report={report!} />
            ) : isCareTeam ? (
              <ReviewForm report={report!} userId={userId} onSaved={reload} />
            ) : null
          }
        />
      ) : (
        !isCareTeam && <Alert kind="info" title="Your report is not ready yet">Your doctor will review the analysis and finalize your report.</Alert>
      )}

      {finalized && (
        <Card>
          <CardTitle sub="Questions about your result? The assistant can explain it in plain language.">Ask about this report</CardTitle>
          <ChatPanel reportId={report!.id} compact />
        </Card>
      )}
    </div>
  );
}

export default function ScanRoute() {
  const { id } = useParams<{ id: string }>();
  return (
    <RoleGate roles={["patient", "doctor", "admin"]}>
      {({ user, profile }) => <ScanPage id={id} userId={user!.id} isCareTeam={profile!.role !== "patient"} />}
    </RoleGate>
  );
}
