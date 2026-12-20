-- NeuroScan AI — 0003: scans, model versions, predictions, reports

create table public.mri_scans (
  id                 uuid primary key default gen_random_uuid(),
  patient_id         uuid not null references public.patients (id) on delete cascade,
  uploaded_by        uuid references public.profiles (id) on delete set null,
  -- mri-scans/{patient_id}/{scan_id}.png  (path inside the bucket, without bucket name)
  storage_path       text not null unique,
  preprocessed_path  text,
  original_filename  text check (char_length(original_filename) <= 255),
  mime_type          text not null default 'image/png' check (mime_type in ('image/png', 'image/jpeg')),
  file_size_bytes    integer check (file_size_bytes between 1 and 10485760),
  sha256             text check (sha256 ~ '^[0-9a-f]{64}$'),
  width              integer check (width > 0),
  height             integer check (height > 0),
  plane              text not null default 'axial' check (plane in ('axial', 'coronal', 'sagittal')),
  scan_date          date,
  source             text not null default 'upload' check (source in ('upload', 'demo_sample')),
  status             public.scan_status not null default 'uploaded',
  rejection_reason   text,
  created_at         timestamptz not null default now(),
  processed_at       timestamptz,
  unique (patient_id, sha256)
);
create index mri_scans_patient_created_idx on public.mri_scans (patient_id, created_at desc);
create index mri_scans_uploaded_by_idx on public.mri_scans (uploaded_by);
create index mri_scans_status_idx on public.mri_scans (status) where status in ('uploaded', 'processing');

-- Registry of deployed model artifacts. Written by ml/scripts/publish.py (service role).
create table public.model_versions (
  id                     uuid primary key default gen_random_uuid(),
  name                   text not null check (name in ('resnet18', 'swin_tiny', 'ensemble')),
  version                text not null,
  architecture           text not null,
  dataset_name           text not null,
  hf_repo                text,
  hf_revision            text,
  onnx_sha256            text,
  input_size             integer not null default 224,
  num_params             bigint,
  temperature            numeric(6, 4) not null default 1 check (temperature > 0),
  ensemble_weights       jsonb,
  component_version_ids  uuid[],
  metrics                jsonb not null default '{}'::jsonb,
  is_active              boolean not null default false,
  created_at             timestamptz not null default now(),
  unique (name, version)
);
create unique index model_versions_one_active_idx on public.model_versions (name) where is_active;

create table public.predictions (
  id                uuid primary key default gen_random_uuid(),
  scan_id           uuid not null references public.mri_scans (id) on delete cascade,
  model_version_id  uuid not null references public.model_versions (id) on delete restrict,
  predicted_class   public.ad_class not null,
  confidence        numeric(6, 5) not null check (confidence between 0 and 1),
  probabilities     jsonb not null check (jsonb_typeof(probabilities) = 'object'),
  cam_path          text,
  inference_ms      integer check (inference_ms >= 0),
  is_ensemble       boolean not null default false,
  created_at        timestamptz not null default now(),
  unique (scan_id, model_version_id)
);
create index predictions_model_version_idx on public.predictions (model_version_id);

create table public.reports (
  id                      uuid primary key default gen_random_uuid(),
  scan_id                 uuid not null unique references public.mri_scans (id) on delete cascade,
  ensemble_prediction_id  uuid references public.predictions (id) on delete set null,
  status                  public.report_status not null default 'draft',
  ai_summary              text,
  -- Full 8-stage analysis payload (no images) returned by the API; read-only for clients.
  analysis                jsonb,
  doctor_id               uuid references public.doctors (profile_id) on delete set null,
  doctor_agrees           boolean,
  final_class             public.ad_class,
  doctor_findings         text check (char_length(doctor_findings) <= 4000),
  recommendation          text check (char_length(recommendation) <= 2000),
  -- reports/{patient_id}/{scan_id}.pdf
  pdf_path                text,
  created_at              timestamptz not null default now(),
  updated_at              timestamptz not null default now(),
  reviewed_at             timestamptz,
  finalized_at            timestamptz,
  constraint reports_finalized_complete check (
    status <> 'finalized'
    or (final_class is not null and doctor_id is not null and finalized_at is not null)
  )
);
create index reports_doctor_idx on public.reports (doctor_id);
create index reports_prediction_idx on public.reports (ensemble_prediction_id);
create index reports_status_idx on public.reports (status);
create trigger reports_updated_at before update on public.reports
  for each row execute function public.set_updated_at();
