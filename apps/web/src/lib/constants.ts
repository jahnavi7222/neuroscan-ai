export const CLASSES = ["NonDemented", "VeryMildDemented", "MildDemented", "ModerateDemented"] as const;
export type AdClass = (typeof CLASSES)[number];

export const CLASS_LABEL: Record<AdClass, string> = {
  NonDemented: "Non-Demented",
  VeryMildDemented: "Very Mild Dementia",
  MildDemented: "Mild Dementia",
  ModerateDemented: "Moderate Dementia",
};

export const CLASS_CDR: Record<AdClass, string> = {
  NonDemented: "CDR 0",
  VeryMildDemented: "CDR 0.5",
  MildDemented: "CDR 1",
  ModerateDemented: "CDR 2",
};

// Classes are ordinal (increasing severity): one-hue ordinal ramp, light → dark.
// Validated with the dataviz validator (--ordinal, light surface). Status colours are
// reserved for state (draft/finalized), never for classes.
export const CLASS_COLOR: Record<AdClass, string> = {
  NonDemented: "#86b6ef",
  VeryMildDemented: "#3987e5",
  MildDemented: "#1c5cab",
  ModerateDemented: "#0d366b",
};

// Sequential ramp for heatmaps (confusion matrix): near-zero recedes toward the surface.
export const SEQ_BLUE = ["#f3f7fd", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"];

export const MODEL_LABEL: Record<string, string> = {
  resnet18: "ResNet18 (CNN)",
  swin_tiny: "Swin-Tiny (Transformer)",
  ensemble: "Calibrated ensemble",
};

// Categorical slots 1–3 (fixed order; validated all-pairs for CVD on light surface).
export const MODEL_COLOR: Record<string, string> = {
  resnet18: "#2a78d6",
  swin_tiny: "#eb6834",
  ensemble: "#1baf7a",
};
export const SERIES = ["#2a78d6", "#eb6834", "#1baf7a"];

export const TEAM = [
  { name: "MD. Adnaan Uddin", roll: "23B81A7205" },
  { name: "L. Bhanu Prasad", roll: "23B81A7210" },
  { name: "R. Jahnavi", roll: "23B81A7222" },
];

export const DISCLAIMER =
  "NeuroScan AI is an academic research and educational project. It is not a medical device and does not provide a diagnosis. Always consult a qualified doctor.";
