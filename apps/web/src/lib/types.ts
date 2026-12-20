import type { AdClass } from "./constants";

export type Role = "patient" | "doctor" | "admin";

export interface Profile {
  id: string;
  role: Role;
  full_name: string;
  email: string | null;
  phone: string | null;
}

export interface Patient {
  id: string;
  profile_id: string | null;
  invite_email: string | null;
  mrn: string;
  full_name: string;
  date_of_birth: string | null;
  sex: "M" | "F" | "O" | null;
  education_years: number | null;
  mmse_score: number | null;
  cdr_score: number | null;
  family_history: boolean | null;
  notes: string | null;
  created_at: string;
}

export interface Scan {
  id: string;
  patient_id: string;
  storage_path: string;
  preprocessed_path: string | null;
  original_filename: string | null;
  status: "uploaded" | "processing" | "completed" | "rejected" | "failed";
  rejection_reason: string | null;
  source: string;
  created_at: string;
  processed_at: string | null;
}

export interface Prediction {
  id: string;
  scan_id: string;
  predicted_class: AdClass;
  confidence: number;
  probabilities: Record<AdClass, number>;
  cam_path: string | null;
  inference_ms: number | null;
  is_ensemble: boolean;
  model_versions?: { name: string; version: string } | null;
}

export interface Report {
  id: string;
  scan_id: string;
  ensemble_prediction_id: string | null;
  status: "draft" | "pending_review" | "finalized";
  ai_summary: string | null;
  analysis?: unknown;
  doctor_id: string | null;
  doctor_agrees: boolean | null;
  final_class: AdClass | null;
  doctor_findings: string | null;
  recommendation: string | null;
  pdf_path: string | null;
  created_at: string;
  finalized_at: string | null;
}

export interface ScanOverview {
  scan_id: string;
  patient_id: string;
  mrn: string;
  patient_name: string;
  status: Scan["status"];
  rejection_reason: string | null;
  uploaded_at: string;
  ai_class: AdClass | null;
  ai_confidence: number | null;
  report_id: string | null;
  report_status: Report["status"] | null;
  final_class: AdClass | null;
  finalized_at: string | null;
}

export interface ModelStage {
  predicted_class: AdClass;
  confidence: number;
  probabilities: Record<AdClass, number>;
  raw_probabilities: Record<AdClass, number>;
  temperature: number;
  inference_ms: number;
  feature_map: { channels: number; grid: [number, number]; mean_activation: number };
}

export interface EnsembleStage {
  predicted_class: AdClass;
  display_name: string;
  confidence: number;
  probabilities: Record<AdClass, number>;
  weights: Record<string, number>;
  models_agree: boolean;
  uncertain: boolean;
  attention: string;
}

export interface AnalysisResult {
  status: "completed" | "rejected";
  reasons?: string[];
  gate?: Record<string, number>;
  model_version?: string;
  summary?: string;
  total_ms?: number;
  report_id?: string;
  stages?: {
    preprocessing: {
      original_size: [number, number];
      crop_box: number[];
      brain_mask_ratio: number;
      steps: string[];
      ms: number;
    };
    models: Record<"resnet18" | "swin_tiny", ModelStage>;
    ensemble: EnsembleStage;
  };
  /** data: URLs (demo) or signed URLs (stored scans) */
  images?: Record<string, string>;
}

export interface ChatCitation {
  n: number;
  title: string;
  url: string;
  source: string;
}
