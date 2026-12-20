"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ConfusionMatrix, CurveChart, ModelCompareChart, RocChart, type HistoryRow } from "@/components/charts";
import { Alert, Card, CardTitle, PageHeader, Spinner } from "@/components/ui";
import { CLASSES, CLASS_LABEL, MODEL_LABEL, type AdClass } from "@/lib/constants";
import { cn, pct } from "@/lib/utils";

interface Metrics {
  n: number;
  accuracy: number;
  macro_precision: number;
  macro_recall: number;
  macro_f1: number;
  macro_specificity: number;
  macro_auc_ovr: number | null;
  ece: number;
  cross_entropy: number;
  per_class: Record<string, { precision: number; recall: number; f1: number; specificity: number; auc: number | null; support: number }>;
  confusion_matrix: number[][];
  classes: string[];
}
interface ModelBlock {
  params?: number;
  cpu_latency_ms?: number;
  best_epoch?: number;
  temperature?: number;
  history?: HistoryRow[];
  test: Metrics;
  test_uncalibrated_ece?: number;
  roc?: Partial<Record<AdClass, { fpr: number[]; tpr: number[] }>>;
  test_3class?: Metrics | null;
  train_minutes?: number;
  gpu?: string | null;
}
interface Split {
  images: number;
  subjects: number;
  per_class: Record<string, number>;
  subjects_per_class: Record<string, number>;
}
interface Research {
  dataset: string;
  version: string;
  generated_at: string;
  ensemble_weights: Record<string, number>;
  split_summary: { splits: Record<"train" | "val" | "test", Split>; subject_overlap?: Record<string, number> } | null;
  leakage: { test?: { near_duplicate_rate: number; checked: number } } | null;
  models: Record<"resnet18" | "swin_tiny" | "ensemble", ModelBlock>;
}

const DATASET_LABEL: Record<string, string> = {
  oasis: "OASIS-1 (subject-level split)",
  falah: "Kaggle/HF 4-class (6,400 images)",
  synthetic: "Synthetic smoke test",
};
const MODELS = ["resnet18", "swin_tiny", "ensemble"] as const;

function Tabs<T extends string>({ value, options, onChange, label }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void; label: string }) {
  return (
    <div className="flex flex-wrap gap-1" role="tablist" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.value}
          role="tab"
          aria-selected={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn("rounded-md border px-3 py-1 text-xs", value === o.value ? "border-brand bg-brand-soft text-brand" : "border-border text-muted hover:text-brand")}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export default function ResearchPage() {
  const [datasets, setDatasets] = useState<string[] | null>(null);
  const [dataset, setDataset] = useState<string>("");
  const [loaded, setLoaded] = useState<Research | null>(null);
  const data = loaded?.dataset === dataset ? loaded : null;
  const [curveModel, setCurveModel] = useState<"resnet18" | "swin_tiny">("resnet18");
  const [cmModel, setCmModel] = useState<(typeof MODELS)[number]>("ensemble");

  useEffect(() => {
    fetch("/research/index.json")
      .then((r) => r.json())
      .then((ix: { datasets: string[] }) => {
        const order = ["oasis", "falah", "synthetic"];
        const ds = [...ix.datasets].sort((a, b) => order.indexOf(a) - order.indexOf(b));
        setDatasets(ds);
        setDataset(ds[0]);
      })
      .catch(() => setDatasets([]));
  }, []);

  useEffect(() => {
    if (!dataset) return;
    fetch(`/research/${dataset}.json`).then((r) => r.json()).then(setLoaded);
  }, [dataset]);

  if (datasets === null) return <Spinner />;
  if (datasets.length === 0) return <Alert kind="info" title="No published results yet">Run ml/scripts/publish.py after training.</Alert>;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Research results"
        sub="Held-out test performance, training curves and explainability evidence for ResNet18, Swin-Tiny and their calibrated ensemble."
        action={<Tabs label="Dataset" value={dataset} onChange={setDataset} options={datasets.map((d) => ({ value: d, label: DATASET_LABEL[d] ?? d }))} />}
      />
      {dataset === "synthetic" && (
        <Alert kind="warning" title="Synthetic smoke-test results — not real model performance">
          These numbers come from the CI pipeline check on generated phantom images. Real OASIS results appear here after GPU training.
        </Alert>
      )}
      {dataset === "falah" && (
        <Alert kind="info" title="Comparability benchmark">
          This public 4-class set has no subject IDs, so slices of one person can appear in both train and test. Expect optimistic numbers; the OASIS
          subject-level split is the honest estimate.
        </Alert>
      )}
      {!data ? (
        <Spinner />
      ) : (
        <>
          <Card>
            <CardTitle sub={`Test set: ${data.models.ensemble.test.n} images · model bundle v${data.version}`}>Model comparison</CardTitle>
            <div className="grid gap-6 lg:grid-cols-[1.3fr_1fr]">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted">
                      <th className="py-2 pr-3 font-medium">Model</th>
                      <th className="py-2 pr-3 text-right font-medium">Accuracy</th>
                      <th className="py-2 pr-3 text-right font-medium">Macro-F1</th>
                      <th className="py-2 pr-3 text-right font-medium">AUC</th>
                      <th className="py-2 pr-3 text-right font-medium">ECE</th>
                      <th className="py-2 pr-3 text-right font-medium">Params</th>
                      <th className="py-2 text-right font-medium">CPU ms</th>
                    </tr>
                  </thead>
                  <tbody className="tabular">
                    {MODELS.map((m) => {
                      const b = data.models[m];
                      return (
                        <tr key={m} className="border-b border-border last:border-0">
                          <td className="py-2 pr-3 font-medium">{MODEL_LABEL[m]}</td>
                          <td className="py-2 pr-3 text-right">{pct(b.test.accuracy)}</td>
                          <td className="py-2 pr-3 text-right">{pct(b.test.macro_f1)}</td>
                          <td className="py-2 pr-3 text-right">{b.test.macro_auc_ovr?.toFixed(3) ?? "—"}</td>
                          <td className="py-2 pr-3 text-right">{b.test.ece.toFixed(3)}</td>
                          <td className="py-2 pr-3 text-right">{b.params ? `${(b.params / 1e6).toFixed(1)}M` : "—"}</td>
                          <td className="py-2 text-right">{b.cpu_latency_ms ?? "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                <p className="mt-3 text-xs text-muted">
                  ECE = expected calibration error after temperature scaling (lower is better). Ensemble weights: ResNet18{" "}
                  {pct(data.ensemble_weights.resnet18, 0)}, Swin {pct(data.ensemble_weights.swin_tiny, 0)}. Latency is PyTorch on CPU (ONNX Runtime in production is faster).
                </p>
              </div>
              <ModelCompareChart rows={MODELS.map((m) => ({ model: m, accuracy: data.models[m].test.accuracy, macro_f1: data.models[m].test.macro_f1 }))} />
            </div>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardTitle
                sub={`Best epoch ${data.models[curveModel].best_epoch ?? "—"}${data.models[curveModel].gpu ? ` · ${data.models[curveModel].gpu}` : ""}`}
                action={<Tabs label="Model" value={curveModel} onChange={setCurveModel} options={[{ value: "resnet18", label: "ResNet18" }, { value: "swin_tiny", label: "Swin-Tiny" }]} />}
              >
                Training curves
              </CardTitle>
              <p className="mb-1 text-xs font-medium text-muted">Loss</p>
              <CurveChart history={data.models[curveModel].history ?? []} metric="loss" />
              <p className="mb-1 mt-4 text-xs font-medium text-muted">Accuracy / macro-F1</p>
              <CurveChart history={data.models[curveModel].history ?? []} metric="acc" />
            </Card>
            <Card>
              <CardTitle
                sub="Rows = actual class, columns = predicted (test set)"
                action={<Tabs label="Model" value={cmModel} onChange={setCmModel} options={MODELS.map((m) => ({ value: m, label: m === "ensemble" ? "Ensemble" : m === "resnet18" ? "ResNet18" : "Swin" }))} />}
              >
                Confusion matrix
              </CardTitle>
              <ConfusionMatrix matrix={data.models[cmModel].test.confusion_matrix} />
              <table className="mt-5 w-full text-xs">
                <thead>
                  <tr className="border-b border-border text-left uppercase tracking-wide text-muted">
                    <th className="py-1.5 font-medium">Class</th>
                    <th className="py-1.5 text-right font-medium">Precision</th>
                    <th className="py-1.5 text-right font-medium">Recall</th>
                    <th className="py-1.5 text-right font-medium">F1</th>
                    <th className="py-1.5 text-right font-medium">Specificity</th>
                    <th className="py-1.5 text-right font-medium">n</th>
                  </tr>
                </thead>
                <tbody className="tabular">
                  {CLASSES.map((c) => {
                    const pc = data.models[cmModel].test.per_class[c];
                    return (
                      <tr key={c} className="border-b border-border last:border-0">
                        <td className="py-1.5">{CLASS_LABEL[c]}</td>
                        <td className="py-1.5 text-right">{pct(pc?.precision)}</td>
                        <td className="py-1.5 text-right">{pct(pc?.recall)}</td>
                        <td className="py-1.5 text-right">{pct(pc?.f1)}</td>
                        <td className="py-1.5 text-right">{pct(pc?.specificity)}</td>
                        <td className="py-1.5 text-right">{pc?.support ?? 0}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardTitle sub="One-vs-rest ROC curves for the calibrated ensemble">ROC curves</CardTitle>
              {data.models.ensemble.roc ? <RocChart roc={data.models.ensemble.roc} /> : <p className="text-sm text-muted">Not available.</p>}
            </Card>
            <Card>
              <CardTitle sub="Images (and distinct subjects) per class in each split">Dataset splits</CardTitle>
              {data.split_summary ? (
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-border text-left uppercase tracking-wide text-muted">
                      <th className="py-1.5 font-medium">Class</th>
                      {(["train", "val", "test"] as const).map((s) => <th key={s} className="py-1.5 text-right font-medium">{s}</th>)}
                    </tr>
                  </thead>
                  <tbody className="tabular">
                    {CLASSES.map((c) => (
                      <tr key={c} className="border-b border-border">
                        <td className="py-1.5">{CLASS_LABEL[c]}</td>
                        {(["train", "val", "test"] as const).map((s) => {
                          const sp = data.split_summary!.splits[s];
                          return (
                            <td key={s} className="py-1.5 text-right">
                              {sp.per_class[c]}
                              {sp.subjects ? <span className="text-muted"> ({sp.subjects_per_class[c]})</span> : null}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                    <tr className="font-medium">
                      <td className="py-1.5">Total</td>
                      {(["train", "val", "test"] as const).map((s) => (
                        <td key={s} className="py-1.5 text-right">{data.split_summary!.splits[s].images}</td>
                      ))}
                    </tr>
                  </tbody>
                </table>
              ) : (
                <p className="text-sm text-muted">Not available.</p>
              )}
              {data.split_summary?.subject_overlap && (
                <p className="mt-3 text-xs text-muted">
                  Subjects shared between train and test: <strong className="text-foreground">{data.split_summary.subject_overlap.train_test}</strong> (leakage-free split).
                </p>
              )}
              {data.leakage?.test && (
                <p className="mt-1 text-xs text-muted">
                  Near-duplicate test images found in training (perceptual hash): {pct(data.leakage.test.near_duplicate_rate)} of{" "}
                  {data.leakage.test.checked}.
                </p>
              )}
              {data.models.ensemble.test_3class && (
                <p className="mt-3 text-xs text-muted">
                  3-class view (Mild + Moderate merged): accuracy {pct(data.models.ensemble.test_3class.accuracy)}, macro-F1{" "}
                  {pct(data.models.ensemble.test_3class.macro_f1)}.
                </p>
              )}
            </Card>
          </div>
          <p className="text-xs text-subtle">
            Results generated {new Date(data.generated_at).toLocaleString("en-IN")}. Metrics definitions follow the project specification (accuracy,
            precision, recall, F1, specificity, cross-entropy, AUC-ROC). See the <Link href="/about" className="underline">method</Link>.
          </p>
        </>
      )}
    </div>
  );
}
