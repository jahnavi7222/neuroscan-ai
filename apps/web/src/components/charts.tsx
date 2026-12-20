"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CLASSES, CLASS_COLOR, CLASS_LABEL, MODEL_COLOR, MODEL_LABEL, SEQ_BLUE, SERIES, type AdClass } from "@/lib/constants";

const AXIS = { stroke: "#8a8fa3", fontSize: 11 };
const GRID = "#eceef3";

export interface HistoryRow {
  epoch: number;
  train_loss: number;
  val_loss: number;
  train_acc: number;
  val_acc: number;
  val_macro_f1: number;
}

/** Train vs validation for one metric (one y-axis per chart; never dual-axis). */
export function CurveChart({ history, metric }: { history: HistoryRow[]; metric: "loss" | "acc" }) {
  const isLoss = metric === "loss";
  const series = isLoss
    ? [
        { key: "train_loss", name: "Train loss", color: SERIES[0] },
        { key: "val_loss", name: "Validation loss", color: SERIES[1] },
      ]
    : [
        { key: "train_acc", name: "Train accuracy", color: SERIES[0] },
        { key: "val_acc", name: "Validation accuracy", color: SERIES[1] },
        { key: "val_macro_f1", name: "Validation macro-F1", color: SERIES[2] },
      ];
  return (
    <div className="h-64">
      <ResponsiveContainer>
        <LineChart data={history} margin={{ top: 8, right: 16, bottom: 4, left: -8 }}>
          <CartesianGrid stroke={GRID} vertical={false} />
          <XAxis dataKey="epoch" {...AXIS} tickLine={false} label={{ value: "epoch", position: "insideBottomRight", offset: -2, fontSize: 11, fill: "#8a8fa3" }} />
          <YAxis {...AXIS} tickLine={false} axisLine={false} domain={isLoss ? ["auto", "auto"] : [0, 1]} tickFormatter={(v) => (isLoss ? v.toFixed(2) : `${Math.round(v * 100)}%`)} />
          <Tooltip
            formatter={(v, name) => [isLoss ? Number(v).toFixed(4) : `${(Number(v) * 100).toFixed(1)}%`, name]}
            labelFormatter={(l) => `Epoch ${l}`}
            contentStyle={{ borderRadius: 8, borderColor: "#e2e5ee", fontSize: 12 }}
          />
          <Legend iconType="plainline" wrapperStyle={{ fontSize: 12 }} />
          {series.map((s) => (
            <Line key={s.key} type="monotone" dataKey={s.key} name={s.name} stroke={s.color} strokeWidth={2} dot={{ r: 3 }} activeDot={{ r: 5 }} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Accuracy and macro-F1 per model; colour = model identity, values direct-labelled. */
export function ModelCompareChart({ rows }: { rows: { model: string; accuracy: number; macro_f1: number }[] }) {
  const data = [
    { metric: "Accuracy", ...Object.fromEntries(rows.map((r) => [r.model, r.accuracy])) },
    { metric: "Macro-F1", ...Object.fromEntries(rows.map((r) => [r.model, r.macro_f1])) },
  ];
  return (
    <div className="h-64">
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 20, right: 8, bottom: 4, left: -8 }} barGap={2}>
          <CartesianGrid stroke={GRID} vertical={false} />
          <XAxis dataKey="metric" {...AXIS} tickLine={false} />
          <YAxis {...AXIS} domain={[0, 1]} tickLine={false} axisLine={false} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
          <Tooltip formatter={(v, name) => [`${(Number(v) * 100).toFixed(1)}%`, MODEL_LABEL[String(name)] ?? name]} contentStyle={{ borderRadius: 8, fontSize: 12 }} cursor={{ fill: "#f3f4f8" }} />
          <Legend formatter={(v) => MODEL_LABEL[v] ?? v} wrapperStyle={{ fontSize: 12 }} />
          {rows.map((r) => (
            <Bar key={r.model} dataKey={r.model} fill={MODEL_COLOR[r.model]} radius={[4, 4, 0, 0]} maxBarSize={36}>
              <LabelList dataKey={r.model} position="top" fontSize={10} fill="#5b6072" formatter={(v) => `${(Number(v) * 100).toFixed(1)}`} />
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** One-vs-rest ROC per class (ordinal class ramp) + chance diagonal. */
export function RocChart({ roc }: { roc: Partial<Record<AdClass, { fpr: number[]; tpr: number[] }>> }) {
  return (
    <div className="h-72">
      <ResponsiveContainer>
        <LineChart margin={{ top: 8, right: 16, bottom: 16, left: -8 }}>
          <CartesianGrid stroke={GRID} />
          <XAxis type="number" dataKey="fpr" domain={[0, 1]} {...AXIS} tickLine={false} label={{ value: "False positive rate", position: "insideBottom", offset: -8, fontSize: 11, fill: "#8a8fa3" }} />
          <YAxis type="number" dataKey="tpr" domain={[0, 1]} {...AXIS} tickLine={false} axisLine={false} />
          <Tooltip formatter={(v) => Number(v).toFixed(3)} labelFormatter={(l) => `FPR ${Number(l).toFixed(3)}`} contentStyle={{ borderRadius: 8, fontSize: 12 }} />
          <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8 }} iconType="plainline" />
          <Line data={[{ fpr: 0, tpr: 0 }, { fpr: 1, tpr: 1 }]} dataKey="tpr" name="Chance" stroke="#b6bac8" strokeDasharray="4 4" dot={false} isAnimationActive={false} />
          {CLASSES.filter((c) => roc[c]).map((c) => (
            <Line
              key={c}
              data={roc[c]!.fpr.map((f, i) => ({ fpr: f, tpr: roc[c]!.tpr[i] }))}
              dataKey="tpr"
              name={CLASS_LABEL[c]}
              stroke={CLASS_COLOR[c]}
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Confusion matrix heatmap (sequential single hue), counts printed in every cell. */
export function ConfusionMatrix({ matrix }: { matrix: number[][] }) {
  const max = Math.max(1, ...matrix.flat());
  const short = (c: AdClass) => CLASS_LABEL[c].replace(" Dementia", "").replace("Non-Demented", "Non-dem.");
  return (
    <div className="overflow-x-auto">
      <table className="text-xs">
        <thead>
          <tr>
            <th className="p-1 text-left font-normal text-muted">Actual ↓ / Predicted →</th>
            {CLASSES.map((c) => (
              <th key={c} className="w-20 p-1 text-center font-medium">{short(c)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => (
            <tr key={i}>
              <th className="p-1 pr-3 text-left font-medium">{short(CLASSES[i])}</th>
              {row.map((v, j) => {
                const step = v === 0 ? 0 : Math.min(SEQ_BLUE.length - 1, 1 + Math.floor((v / max) * (SEQ_BLUE.length - 2)));
                const dark = step >= 4;
                const rowTotal = row.reduce((a, b) => a + b, 0);
                return (
                  <td key={j} className="p-[1px]">
                    <div
                      className="tabular flex h-12 items-center justify-center rounded"
                      style={{ background: SEQ_BLUE[step], color: dark ? "#fff" : "#14161f", outline: i === j ? "2px solid #14161f22" : undefined }}
                      title={`Actual ${CLASS_LABEL[CLASSES[i]]}, predicted ${CLASS_LABEL[CLASSES[j]]}: ${v} (${rowTotal ? ((v / rowTotal) * 100).toFixed(1) : 0}% of row)`}
                    >
                      {v}
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
