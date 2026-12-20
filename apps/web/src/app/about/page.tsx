import type { Metadata } from "next";
import { TEAM } from "@/lib/constants";

export const metadata: Metadata = { title: "About" };

const REFERENCES = [
  ["El-Assy, A. M., et al. (2024). A Novel CNN Architecture for Accurate Early Detection and Classification of Alzheimer's Disease Using MRI Data. Scientific Reports.", "https://doi.org/10.1038/s41598-024-53733-6"],
  ["Fathi, S., et al. (2024). A Deep Learning-Based Ensemble Method for Early Diagnosis of Alzheimer's Disease Using MRI Images. Neuroinformatics.", "https://doi.org/10.1007/s12021-023-09646-2"],
  ["Hajamohideen, F., et al. (2023). Four-Way Classification of Alzheimer's Disease Using Deep Siamese CNN with Triplet-Loss Function. Brain Informatics.", "https://doi.org/10.1186/s40708-023-00184-w"],
  ["Ben Hassen, S., et al. (2024). Deep Learning Methods for Early Detection of Alzheimer's Disease Using Structural MR Images: A Survey. Neurocomputing.", "https://doi.org/10.1016/j.neucom.2024.127325"],
  ["Alzheimer's Multiclassification Using Explainable AI Techniques. (2024). Applied Sciences, 14(18), 8287.", "https://doi.org/10.3390/app14188287"],
  ["Chattopadhyay, T., et al. (2024). Comparison of Explainable AI Models for MRI-Based Alzheimer's Disease Classification. bioRxiv.", "https://doi.org/10.1101/2024.09.17.613560"],
  ["Longitudinal MRI Analysis Using a Hybrid DenseNet-BiLSTM Method for Alzheimer's Disease Prediction. (2024). Behavioural Brain Research.", "https://doi.org/10.1016/j.bbr.2024.114900"],
  ["Vinukonda, E. R., & Jagadesh, B. N. (2025). An Integrated Deep Learning Model for Early and Multi-Class Diagnosis of Alzheimer's Disease from MRI Scans. Scientific Reports, 15, 17169.", "https://doi.org/10.1038/s41598-025-01845-y"],
  ["Mousavi, S. M., et al. (2025). Classifying and Diagnosing Alzheimer's Disease with Deep Learning Using 6735 Brain MRI Images. Scientific Reports, 15, 22721.", "https://doi.org/10.1038/s41598-025-08092-1"],
  ["Oraby, S., et al. (2025). Hybrid of DSR-GAN and CNN for Alzheimer Disease Detection Based on MRI Images. Scientific Reports, 15, 12727.", "https://doi.org/10.1038/s41598-025-94677-9"],
];

export default function AboutPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-10">
      <section>
        <h1 className="text-2xl font-semibold">About the project</h1>
        <p className="mt-3 text-muted">
          <strong className="text-foreground">Optimized Artificial Intelligence Model for Alzheimer&apos;s Disease Prediction Using MRI</strong> —
          B.Tech IV Year Major Project, Department of CSE (Data Science), Branch AI &amp; DS, CVR College of Engineering.
        </p>
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-border bg-surface p-4">
            <p className="text-xs uppercase tracking-wide text-muted">Team</p>
            <ul className="mt-2 space-y-1 text-sm">
              {TEAM.map((t) => (
                <li key={t.roll} className="flex justify-between">
                  <span>{t.name}</span>
                  <span className="tabular text-muted">{t.roll}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="rounded-xl border border-border bg-surface p-4 text-sm">
            <p className="text-xs uppercase tracking-wide text-muted">Guidance</p>
            <p className="mt-2">Mrs. Arava Nagasri, Assistant Professor (Guide)</p>
            <p>Dr. Afreen Fatima Mohammed (Project Section Coordinator)</p>
            <p className="text-muted">PRC: Mrs. A. Srichandana, Mrs. A. Nagasri</p>
          </div>
        </div>
      </section>

      <section>
        <h2 className="text-lg font-semibold">Method in brief</h2>
        <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-sm text-muted">
          <li>OASIS-1 derived axial slices, labelled from the Clinical Dementia Rating (CDR 0 / 0.5 / 1 / 2), split by subject (70/15/15).</li>
          <li>Preprocessing: grayscale, Otsu brain-mask crop, CLAHE, resize to 224×224, ImageNet normalisation; light augmentation for training.</li>
          <li>ResNet18 (11.2M parameters with a 4-class head) and Swin-Tiny (4×4 patches, 7×7 shifted windows, 28M parameters), ImageNet-pretrained.</li>
          <li>AdamW, cosine schedule with warm-up, label smoothing, class-weighted loss, early stopping on validation macro-F1.</li>
          <li>Temperature scaling on validation data, then a weighted ensemble; evaluation on the held-out test subjects.</li>
          <li>Grad-CAM at the final feature layer (computed exactly as CAM from exported features); ONNX Runtime for CPU inference.</li>
        </ol>
      </section>

      <section>
        <h2 className="text-lg font-semibold">Data acknowledgement</h2>
        <p className="mt-2 text-sm text-muted">
          Data were provided by OASIS-1: Cross-sectional — Principal Investigators D. Marcus, R. Buckner, J. Csernansky, J. Morris; P50 AG05681, P01
          AG03991, P01 AG026276, R01 AG021910, P20 MH071616, U24 RR021382. Marcus et al. (2007), Journal of Cognitive Neuroscience 19(9):1498–1507,{" "}
          <a className="text-brand underline" href="https://doi.org/10.1162/jocn.2007.19.9.1498">doi:10.1162/jocn.2007.19.9.1498</a>. Used for
          non-commercial academic research only; images are not redistributed.
        </p>
      </section>

      <section>
        <h2 className="text-lg font-semibold">References</h2>
        <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm text-muted">
          {REFERENCES.map(([text, url]) => (
            <li key={url}>
              {text}{" "}
              <a href={url} className="text-brand underline" target="_blank" rel="noreferrer">
                {url.replace("https://", "")}
              </a>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
