"use client";

import { useEffect, useState } from "react";
import { ImageUp, RotateCcw } from "lucide-react";
import { AnalysisView } from "@/components/analysis-view";
import { Alert, Button, Card, PageHeader } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { AnalysisResult } from "@/lib/types";

export default function DemoPage() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [serverUp, setServerUp] = useState<boolean | null>(null);

  // Wake the scale-to-zero model server as soon as the page opens.
  useEffect(() => {
    api.health().then(() => setServerUp(true)).catch(() => setServerUp(false));
  }, []);

  function choose(f: File | null) {
    if (preview) URL.revokeObjectURL(preview);
    setFile(f);
    setPreview(f ? URL.createObjectURL(f) : null);
    setResult(null);
    setError(null);
  }

  async function analyse() {
    if (!file) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await api.demoPredict(file, file.name));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Analysis failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <PageHeader
        title="Try the model"
        sub="Upload one axial brain MRI slice (PNG/JPEG). It is analysed in memory and never stored."
      />
      <Card className="mb-6">
        <div className="flex flex-wrap items-center gap-4">
          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-dashed border-border px-4 py-3 text-sm hover:border-brand hover:text-brand">
            <ImageUp className="size-4" aria-hidden />
            {file ? file.name : "Choose an MRI image"}
            <input
              type="file"
              accept="image/png,image/jpeg"
              className="sr-only"
              onChange={(e) => choose(e.target.files?.[0] ?? null)}
            />
          </label>
          <Button onClick={analyse} disabled={!file} loading={busy}>
            {busy ? "Analysing…" : "Run analysis"}
          </Button>
          {result && (
            <Button variant="ghost" onClick={() => choose(null)}>
              <RotateCcw className="size-4" aria-hidden /> Reset
            </Button>
          )}
          <span className="ml-auto text-xs text-muted">
            Model server: {serverUp === null ? "waking up…" : serverUp ? "ready" : "unreachable — it may still be starting"}
          </span>
        </div>
        <p className="mt-3 text-xs text-subtle">
          Tip: use a skull-stripped axial slice similar to the OASIS dataset. Photos, documents or colour images are rejected by the validation stage.
        </p>
      </Card>
      {error && <div className="mb-6"><Alert kind="error" title="Could not analyse the image">{error}</Alert></div>}
      {result && <AnalysisView result={result} originalUrl={preview ?? undefined} fileName={file?.name} />}
    </div>
  );
}
