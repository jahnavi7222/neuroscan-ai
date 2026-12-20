"use client";

/* eslint-disable @next/next/no-img-element -- images are data:/signed URLs */
import type { ReactNode } from "react";
import { CheckCircle2, Cpu, Eye, FileText, Layers, ScanLine, ShieldCheck, Sparkles, Upload } from "lucide-react";
import { CLASS_LABEL, MODEL_LABEL } from "@/lib/constants";
import type { AnalysisResult } from "@/lib/types";
import { cn, pct } from "@/lib/utils";
import { CamViewer } from "./cam-viewer";
import { ProbabilityBars } from "./probability-bars";
import { Alert } from "./ui";

function Stage({ n, title, icon, children, className }: { n: number; title: string; icon: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("relative rounded-xl border border-border bg-surface p-5", className)} aria-labelledby={`stage-${n}`}>
      <header className="mb-3 flex items-center gap-3">
        <span className="flex size-8 items-center justify-center rounded-full bg-brand-soft text-brand">{icon}</span>
        <div>
          <p className="text-[11px] font-medium uppercase tracking-wide text-subtle">Stage {n}</p>
          <h3 id={`stage-${n}`} className="text-sm font-semibold">
            {title}
          </h3>
        </div>
      </header>
      {children}
    </section>
  );
}

function KV({ k, v }: { k: string; v: ReactNode }) {
  return (
    <div className="flex justify-between gap-4 border-b border-border py-1.5 text-xs last:border-0">
      <span className="text-muted">{k}</span>
      <span className="tabular text-right font-medium">{v}</span>
    </div>
  );
}

/**
 * The 8-stage pipeline view from the project proposal:
 * 1 Upload → 2 Validation → 3 Preprocessing → 4 Feature extraction → 5 Dual-model classification
 * → 6 Calibrated ensemble → 7 Grad-CAM explanation → 8 Report
 */
export function AnalysisView({
  result,
  originalUrl,
  fileName,
  reportSlot,
}: {
  result: AnalysisResult;
  originalUrl?: string;
  fileName?: string;
  reportSlot?: ReactNode;
}) {
  if (result.status === "rejected") {
    return (
      <Alert kind="warning" title="This image was rejected by the input validation stage">
        <ul className="mt-1 list-disc pl-5">
          {(result.reasons ?? []).map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
        <p className="mt-2">Please upload a single axial brain MRI slice (PNG or JPEG, grayscale, skull-stripped if possible).</p>
      </Alert>
    );
  }
  const st = result.stages!;
  const img = result.images ?? {};
  const ens = st.ensemble;

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Stage n={1} title="Upload" icon={<Upload className="size-4" aria-hidden />}>
        <div className="flex gap-4">
          {originalUrl && <img src={originalUrl} alt="Uploaded MRI" className="size-28 rounded-lg bg-black object-contain" />}
          <div className="flex-1">
            <KV k="File" v={fileName ?? "—"} />
            <KV k="Original size" v={`${st.preprocessing.original_size[0]} × ${st.preprocessing.original_size[1]} px`} />
            <KV k="Model version" v={result.model_version} />
          </div>
        </div>
      </Stage>

      <Stage n={2} title="Input validation" icon={<ShieldCheck className="size-4" aria-hidden />}>
        <p className="mb-2 flex items-center gap-1.5 text-sm text-good">
          <CheckCircle2 className="size-4" aria-hidden /> Looks like a grayscale brain MRI slice
        </p>
        {result.gate && (
          <>
            <KV k="Colourfulness (lower = grayscale)" v={result.gate.colourfulness?.toFixed(2)} />
            <KV k="Dark background ratio" v={pct(result.gate.dark_ratio)} />
            <KV k="Brain region / image" v={pct(result.gate.brain_mask_ratio)} />
          </>
        )}
      </Stage>

      <Stage n={3} title="Preprocessing" icon={<ScanLine className="size-4" aria-hidden />}>
        <div className="flex gap-4">
          {img.preprocessed && <img src={img.preprocessed} alt="Preprocessed 224×224 slice" className="size-28 rounded-lg bg-black" />}
          <ol className="flex-1 list-decimal space-y-0.5 pl-4 text-xs text-muted">
            {st.preprocessing.steps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
        </div>
        <p className="mt-2 text-xs text-subtle">
          Brain mask covers {pct(st.preprocessing.brain_mask_ratio)} of the image · {st.preprocessing.ms} ms
        </p>
      </Stage>

      <Stage n={4} title="Feature extraction" icon={<Layers className="size-4" aria-hidden />}>
        <div className="grid grid-cols-2 gap-3">
          {(["resnet18", "swin_tiny"] as const).map((m) => {
            const f = st.models[m].feature_map;
            return (
              <div key={m} className="rounded-lg bg-background p-3">
                <p className="text-xs font-medium">{MODEL_LABEL[m]}</p>
                <p className="tabular mt-1 text-lg font-semibold">
                  {f.channels} × {f.grid[0]}×{f.grid[1]}
                </p>
                <p className="text-[11px] text-muted">
                  {m === "resnet18" ? "residual conv blocks (local texture)" : "shifted-window attention (long-range context)"}
                </p>
              </div>
            );
          })}
        </div>
      </Stage>

      <Stage n={5} title="Dual-model classification" icon={<Cpu className="size-4" aria-hidden />} className="lg:col-span-2">
        <div className="grid gap-6 md:grid-cols-2">
          {(["resnet18", "swin_tiny"] as const).map((m) => (
            <div key={m}>
              <ProbabilityBars
                title={`${MODEL_LABEL[m]} · ${st.models[m].inference_ms} ms · T=${st.models[m].temperature}`}
                probs={st.models[m].probabilities}
                raw={st.models[m].raw_probabilities}
                predicted={st.models[m].predicted_class}
              />
            </div>
          ))}
        </div>
      </Stage>

      <Stage n={6} title="Calibrated ensemble" icon={<Sparkles className="size-4" aria-hidden />}>
        <p className="text-xs text-muted">Prediction</p>
        <p className="text-2xl font-semibold">{CLASS_LABEL[ens.predicted_class]}</p>
        <p className="tabular text-sm text-muted">{pct(ens.confidence)} calibrated confidence</p>
        <div className="mt-3 space-y-2">
          {ens.uncertain && (
            <Alert kind="warning" title="Uncertain result">
              {ens.models_agree ? "Confidence is below the review threshold." : "The two models disagree."} Specialist review is recommended.
            </Alert>
          )}
          <KV k="Models agree" v={ens.models_agree ? "Yes" : "No"} />
          <KV k="Ensemble weights" v={`ResNet18 ${pct(ens.weights.resnet18, 0)} · Swin ${pct(ens.weights.swin_tiny, 0)}`} />
          <KV k="Total inference" v={`${result.total_ms} ms`} />
        </div>
        <div className="mt-4">
          <ProbabilityBars probs={ens.probabilities} predicted={ens.predicted_class} />
        </div>
      </Stage>

      <Stage n={7} title="Grad-CAM explanation" icon={<Eye className="size-4" aria-hidden />}>
        {img.preprocessed ? (
          <CamViewer
            base={img.preprocessed}
            cams={{ ensemble: img.cam_ensemble, resnet18: img.cam_resnet18, swin_tiny: img.cam_swin_tiny }}
            size={300}
          />
        ) : (
          <p className="text-sm text-muted">Heatmaps unavailable.</p>
        )}
        <p className="mt-2 text-xs text-muted">
          Highlighted regions influenced the prediction most — here concentrated in {ens.attention}. Heatmaps explain the model, they are not
          anatomical findings.
        </p>
      </Stage>

      <Stage n={8} title="Report" icon={<FileText className="size-4" aria-hidden />} className="lg:col-span-2">
        <p className="text-sm leading-relaxed">{result.summary}</p>
        {reportSlot && <div className="mt-4">{reportSlot}</div>}
      </Stage>
    </div>
  );
}
