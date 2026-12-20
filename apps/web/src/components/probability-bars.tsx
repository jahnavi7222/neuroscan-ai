"use client";

import { useState } from "react";
import { CLASSES, CLASS_LABEL, MODEL_LABEL, type AdClass } from "@/lib/constants";
import { cn, pct } from "@/lib/utils";

/**
 * Horizontal probability bars for one model (single series => one hue, no legend).
 * Predicted class is marked with weight + a text tag, not colour. Values are always
 * printed, so the tooltip only adds the uncalibrated value.
 */
export function ProbabilityBars({
  probs,
  raw,
  title,
  predicted,
}: {
  probs: Record<AdClass, number>;
  raw?: Record<AdClass, number>;
  title?: string;
  predicted?: AdClass;
}) {
  const [hover, setHover] = useState<AdClass | null>(null);
  return (
    <figure>
      {title && <figcaption className="mb-2 text-sm font-medium">{title}</figcaption>}
      <ul className="space-y-2">
        {CLASSES.map((c) => {
          const v = probs[c] ?? 0;
          const isPred = c === predicted;
          return (
            <li
              key={c}
              className="relative"
              onPointerEnter={() => setHover(c)}
              onPointerLeave={() => setHover(null)}
              tabIndex={0}
              onFocus={() => setHover(c)}
              onBlur={() => setHover(null)}
            >
              <div className="mb-0.5 flex justify-between text-xs">
                <span className={cn("text-muted", isPred && "font-semibold text-foreground")}>
                  {CLASS_LABEL[c]}
                  {isPred && <span className="ml-1.5 rounded bg-brand-soft px-1 text-[10px] uppercase text-brand">predicted</span>}
                </span>
                <span className={cn("tabular", isPred ? "font-semibold" : "text-muted")}>{pct(v)}</span>
              </div>
              <div className="h-2.5 w-full rounded-full bg-[#eef0f4]">
                <div
                  className="h-full rounded-full"
                  style={{ width: `${Math.max(v * 100, 0.5)}%`, background: isPred ? "#1c5cab" : "#86b6ef" }}
                />
              </div>
              {hover === c && raw && (
                <div className="absolute right-0 top-full z-10 mt-1 rounded-md border border-border bg-surface px-2 py-1 text-xs shadow">
                  <strong className="tabular">{pct(v, 2)}</strong> calibrated · <span className="tabular">{pct(raw[c], 2)}</span> raw softmax
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </figure>
  );
}

export function ModelLabel({ name }: { name: string }) {
  return <>{MODEL_LABEL[name] ?? name}</>;
}
