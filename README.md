# NeuroScan AI — Optimized AI Model for Alzheimer's Disease Prediction Using MRI

B.Tech IV Year Major Project · Department of CSE (Data Science), AI & DS · CVR College of Engineering
Team: MD. Adnaan Uddin (23B81A7205), L. Bhanu Prasad (23B81A7210), R. Jahnavi (23B81A7222) · Guide: Mrs. Arava Nagasri

> **Research and education only — not a medical device, not a diagnosis.** See [DISCLAIMER.md](DISCLAIMER.md).

A full-stack platform that classifies an axial brain-MRI slice into four Alzheimer's stages
(Non-Demented, Very Mild, Mild, Moderate Dementia) with a **ResNet18 + Swin-Tiny calibrated ensemble**,
explains each prediction with **Grad-CAM**, and supports a **doctor-reviewed report workflow**,
**patient / doctor / admin dashboards**, **PDF reports**, and a **cited RAG chatbot**.

## Architecture

```
Browser ──► Next.js 16 (Vercel) ──► Supabase: Auth · Postgres + RLS · Storage · pgvector
   │ user JWT                                 ▲ secret key (server only)
   ▼                                          │
FastAPI + ONNX Runtime (Google Cloud Run) ────┘
  validate → preprocess → ResNet18 + Swin-T → calibrated ensemble → CAM heatmaps → PDF · RAG chat
Training (offline): PyTorch on Kaggle GPU → ONNX → private Hugging Face model repo
```

| Folder | What it is |
|---|---|
| `apps/web` | Next.js app: landing, research dashboard, demo, assistant, doctor/patient/admin dashboards, 8-stage scan analysis |
| `services/api` | FastAPI inference service (ONNX Runtime, no torch), PDF reports, chatbot, Dockerfile for Cloud Run |
| `ml/` | `alzmri` package (shared preprocessing, CAM, calibration, metrics) + training/evaluation/export scripts |
| `supabase/` | SQL migrations (schema, RLS, storage), seed, `setup_all.sql` one-paste setup, RLS tests |
| `scripts/` | `check_supabase.py` (config check), `e2e_live.py` (live end-to-end test), SQL bundler |
| `docs/` | Setup guides |

## Pipeline (the 8 stages)
1. **Upload** (PNG/JPEG, ≤ 10 MB, re-encoded in the browser) → 2. **Input validation** (rejects photos/documents)
→ 3. **Preprocessing** (grayscale, Otsu brain crop, CLAHE, 224×224, ImageNet normalisation)
→ 4. **Feature extraction** → 5. **Dual-model classification** (ResNet18, Swin-Tiny)
→ 6. **Calibrated ensemble** (temperature scaling + weighted average, uncertainty flag)
→ 7. **Grad-CAM** (exact CAM at the final layer, computed from ONNX features)
→ 8. **Report** (doctor review → finalize → PDF; patients see finalized reports only)

## Data
Primary: OASIS-1-derived slices with a **subject-level** train/val/test split (no patient leakage).
Secondary: the public 4-class set (`Falah/Alzheimer_MRI`) for comparison with earlier work.
No MRI images or weights are committed — see [DATA_LICENSE.md](DATA_LICENSE.md).

## Quick start (local)

Prerequisites: Python 3.12+, Node 20+, a free Supabase project.

```bash
# 1. Database — follow docs/database-setup.md (paste supabase/setup_all.sql into the SQL Editor)

# 2. Python env + tests
python -m venv .venv && .venv/Scripts/pip install -e "ml[train,dev]" -r services/api/requirements-dev.txt
.venv/Scripts/python -m pytest ml/tests services/api/tests

# 3. Smoke models (synthetic phantoms, CPU, ~10 min) → services/api/models
python ml/scripts/make_synthetic_mri.py && python ml/scripts/make_splits.py --dataset synthetic --root datasets/synthetic
python ml/scripts/train.py --config ml/configs/resnet18_synthetic.yaml --epochs 3
python ml/scripts/train.py --config ml/configs/swin_tiny_synthetic.yaml --epochs 2
#   then evaluate.py / calibrate.py / export_onnx.py / publish.py (see ml/README.md)

# 4. API  (copy services/api/.env.example → .env)
cd services/api && ../../.venv/Scripts/python -m uvicorn app.main:app --port 8080

# 5. Web  (copy apps/web/.env.example → .env.local)
npm install && npm run dev:web

# 6. Checks
npm run test:db                                   # RLS/security tests on in-process Postgres
.venv/Scripts/python scripts/check_supabase.py    # validates env + Supabase setup
.venv/Scripts/python scripts/e2e_live.py          # full live flow with temporary users
```

Behind a corporate TLS proxy (e.g. Zscaler): Python uses the OS certificate store via `truststore`;
for Node set `NODE_USE_SYSTEM_CA=1`.

## Project status
- [x] Database schema, RLS, storage, grants — tested (PGlite) and verified live (21/21 end-to-end checks)
- [x] ML pipeline (splits, training, evaluation, calibration, ONNX export, CAM ≡ Grad-CAM tests) — smoke-tested on synthetic data
- [x] Inference API, PDF reports, chat endpoint — 21 tests
- [x] Web app — builds, lint/typecheck clean
- [ ] Chatbot knowledge base content + ingestion
- [ ] GPU training on OASIS / public 4-class set (Kaggle notebook)
- [ ] CI/CD workflows, Cloud Run + Vercel deployment, keep-alive & backups

## References
The 10 papers from the project review are listed on the app's About page and in the project report.
OASIS: Marcus et al. (2007), *J. Cognitive Neuroscience* 19(9):1498–1507, doi:10.1162/jocn.2007.19.9.1498.

## License
Code: MIT ([LICENSE](LICENSE)). Data and weights: see [DATA_LICENSE.md](DATA_LICENSE.md).
