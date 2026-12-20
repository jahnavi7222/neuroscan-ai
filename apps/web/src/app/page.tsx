import Link from "next/link";
import { ArrowRight, Brain, Eye, FileText, Layers, MessageCircle, ShieldCheck } from "lucide-react";
import { CLASSES, CLASS_CDR, CLASS_COLOR, CLASS_LABEL } from "@/lib/constants";

const FEATURES = [
  { Icon: Layers, title: "Dual deep-learning models", text: "ResNet18 (CNN) captures local texture; Swin-Tiny (shifted-window transformer) captures long-range structure. A calibrated ensemble combines them." },
  { Icon: Eye, title: "Explainable predictions", text: "Grad-CAM heatmaps show which regions of the slice influenced each model, with calibrated confidence and an uncertainty flag." },
  { Icon: ShieldCheck, title: "Leakage-free evaluation", text: "Trained on OASIS-1 derived slices with subject-level splits — no patient appears in both training and test data." },
  { Icon: FileText, title: "Doctor-reviewed reports", text: "Doctors review, override and finalize each AI result; patients see only finalized reports, downloadable as PDF." },
  { Icon: MessageCircle, title: "Cited assistant", text: "A retrieval-augmented chatbot answers questions about Alzheimer's and MRI from a curated, referenced knowledge base." },
  { Icon: Brain, title: "Open research platform", text: "Training curves, confusion matrices, ROC curves and model comparisons are published on the Research page." },
];

export default function Home() {
  return (
    <div className="space-y-16">
      <section className="grid items-center gap-10 py-6 md:grid-cols-[1.2fr_1fr]">
        <div>
          <p className="mb-3 inline-flex rounded-full bg-brand-soft px-3 py-1 text-xs font-medium text-brand">
            B.Tech AI &amp; DS Major Project · CVR College of Engineering
          </p>
          <h1 className="text-4xl font-semibold leading-tight tracking-tight md:text-5xl">
            Optimized AI for Alzheimer&apos;s disease prediction from brain MRI
          </h1>
          <p className="mt-4 max-w-xl text-lg text-muted">
            Upload an axial MRI slice and follow all eight stages — validation, preprocessing, feature extraction, dual-model
            classification, calibrated ensemble, Grad-CAM explanation and report.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href="/demo" className="inline-flex items-center gap-2 rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-hover">
              Try the model <ArrowRight className="size-4" aria-hidden />
            </Link>
            <Link href="/research" className="rounded-lg border border-border bg-surface px-5 py-2.5 font-medium hover:border-brand hover:text-brand">
              See the results
            </Link>
          </div>
          <p className="mt-4 text-xs text-subtle">Research and education only — not a medical device, not a diagnosis.</p>
        </div>
        <div className="rounded-2xl border border-border bg-surface p-6">
          <p className="mb-4 text-sm font-medium">Four predicted stages (OASIS Clinical Dementia Rating)</p>
          <ul className="space-y-3">
            {CLASSES.map((c) => (
              <li key={c} className="flex items-center justify-between rounded-lg bg-background px-4 py-3">
                <span className="flex items-center gap-2 text-sm font-medium">
                  <span className="size-3 rounded-full" style={{ background: CLASS_COLOR[c] }} aria-hidden />
                  {CLASS_LABEL[c]}
                </span>
                <span className="tabular text-xs text-muted">{CLASS_CDR[c]}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section>
        <h2 className="mb-6 text-xl font-semibold">What the platform does</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(({ Icon, title, text }) => (
            <div key={title} className="rounded-xl border border-border bg-surface p-5">
              <Icon className="mb-3 size-5 text-brand" aria-hidden />
              <h3 className="font-medium">{title}</h3>
              <p className="mt-1 text-sm text-muted">{text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-border bg-surface p-5">
          <h3 className="font-medium">SDG 3 — Good Health and Well-being</h3>
          <p className="mt-1 text-sm text-muted">
            Explores how AI can support earlier, more consistent assessment of Alzheimer&apos;s-related changes in MRI — complementing, never
            replacing, clinicians.
          </p>
        </div>
        <div className="rounded-xl border border-border bg-surface p-5">
          <h3 className="font-medium">SDG 9 — Industry, Innovation and Infrastructure</h3>
          <p className="mt-1 text-sm text-muted">
            Demonstrates an end-to-end, explainable and deployable medical-imaging AI pipeline built entirely on open, low-cost infrastructure.
          </p>
        </div>
      </section>
    </div>
  );
}
