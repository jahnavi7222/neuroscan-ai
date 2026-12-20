import { CheckCircle2, Clock3, FileClock, Loader2, ShieldAlert, XCircle } from "lucide-react";
import { CLASS_COLOR, CLASS_LABEL, type AdClass } from "@/lib/constants";
import type { Report, Scan } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Class identity: colour dot + text label (never colour alone). */
export function ClassBadge({ value, className }: { value: AdClass | null | undefined; className?: string }) {
  if (!value) return <span className="text-sm text-subtle">—</span>;
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-2.5 py-0.5 text-xs font-medium", className)}>
      <span className="size-2 rounded-full" style={{ background: CLASS_COLOR[value] }} aria-hidden />
      {CLASS_LABEL[value]}
    </span>
  );
}

const SCAN_STATUS: Record<Scan["status"], { label: string; cls: string; Icon: typeof Clock3 }> = {
  uploaded: { label: "Uploaded", cls: "text-muted", Icon: Clock3 },
  processing: { label: "Processing", cls: "text-brand", Icon: Loader2 },
  completed: { label: "Analysed", cls: "text-good", Icon: CheckCircle2 },
  rejected: { label: "Rejected", cls: "text-serious", Icon: ShieldAlert },
  failed: { label: "Failed", cls: "text-critical", Icon: XCircle },
};

export function ScanStatus({ status }: { status: Scan["status"] }) {
  const s = SCAN_STATUS[status];
  return (
    <span className={cn("inline-flex items-center gap-1 text-xs font-medium", s.cls)}>
      <s.Icon className={cn("size-3.5", status === "processing" && "animate-spin")} aria-hidden />
      {s.label}
    </span>
  );
}

export function ReportStatus({ status }: { status: Report["status"] | null | undefined }) {
  if (!status) return <span className="text-xs text-subtle">No report</span>;
  const finalized = status === "finalized";
  return (
    <span className={cn("inline-flex items-center gap-1 text-xs font-medium", finalized ? "text-good" : "text-muted")}>
      {finalized ? <CheckCircle2 className="size-3.5" aria-hidden /> : <FileClock className="size-3.5" aria-hidden />}
      {finalized ? "Finalized" : status === "pending_review" ? "Pending review" : "Draft"}
    </span>
  );
}
