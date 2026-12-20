"use client";

/* eslint-disable @next/next/no-img-element -- images are data:/signed URLs, not static assets */
import { useState } from "react";
import { MODEL_LABEL } from "@/lib/constants";
import { cn } from "@/lib/utils";

/**
 * Preprocessed slice with a Grad-CAM heatmap (RGBA PNG) layered on top.
 * Opacity is adjustable client-side; one heatmap per model plus the ensemble.
 */
export function CamViewer({
  base,
  cams,
  size = 320,
}: {
  base: string;
  cams: Partial<Record<"ensemble" | "resnet18" | "swin_tiny", string>>;
  size?: number;
}) {
  const keys = (["ensemble", "resnet18", "swin_tiny"] as const).filter((k) => cams[k]);
  const [active, setActive] = useState<(typeof keys)[number] | "none">(keys[0] ?? "none");
  const [opacity, setOpacity] = useState(0.85);

  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-1" role="tablist" aria-label="Heatmap source">
        {[...keys, "none" as const].map((k) => (
          <button
            key={k}
            role="tab"
            aria-selected={active === k}
            onClick={() => setActive(k)}
            className={cn(
              "rounded-md border px-2.5 py-1 text-xs",
              active === k ? "border-brand bg-brand-soft text-brand" : "border-border text-muted hover:text-brand",
            )}
          >
            {k === "none" ? "No overlay" : MODEL_LABEL[k]}
          </button>
        ))}
      </div>
      <div className="relative overflow-hidden rounded-lg bg-black" style={{ width: size, height: size, maxWidth: "100%" }}>
        <img src={base} alt="Preprocessed MRI slice" className="absolute inset-0 size-full object-contain" />
        {active !== "none" && cams[active] && (
          <img
            src={cams[active]}
            alt={`Grad-CAM heatmap — ${MODEL_LABEL[active]}`}
            className="absolute inset-0 size-full object-contain"
            style={{ opacity }}
          />
        )}
      </div>
      <label className="mt-3 flex items-center gap-3 text-xs text-muted">
        Heatmap opacity
        <input type="range" min={0} max={1} step={0.05} value={opacity} onChange={(e) => setOpacity(Number(e.target.value))} className="w-40 accent-[#3346c4]" />
        <span className="tabular w-8">{Math.round(opacity * 100)}%</span>
      </label>
      <div className="mt-2 flex items-center gap-2 text-[11px] text-muted" aria-hidden>
        <span>low influence</span>
        <span className="h-2 w-32 rounded-full" style={{ background: "linear-gradient(90deg, rgba(255,214,102,0.1), rgba(244,140,64,0.6), rgb(232,67,26))" }} />
        <span>high influence</span>
      </div>
    </div>
  );
}
