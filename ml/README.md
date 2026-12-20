# alzmri — training & evaluation

Shared package used by both training and the inference API. Only `numpy`, `opencv` and `pillow`
are needed at inference; install `.[train]` for PyTorch training.

```bash
pip install -e "ml[train,dev]"
```

## End-to-end recipe (per dataset)

```bash
# 1. data (never committed)
python ml/scripts/download_data.py oasis          # needs ~/.kaggle/kaggle.json + OASIS data-use agreement
python ml/scripts/download_data.py falah

# 2. leakage-free splits + audit
python ml/scripts/make_splits.py --dataset oasis --root datasets/oasis
python ml/scripts/audit_leakage.py --manifest data/manifests/oasis_split.csv --root datasets/oasis

# 3. train both models (GPU recommended)
python ml/scripts/train.py --config ml/configs/resnet18_oasis.yaml
python ml/scripts/train.py --config ml/configs/swin_tiny_oasis.yaml

# 4. evaluate, calibrate, export
python ml/scripts/evaluate.py --run ml/runs/resnet18_oasis
python ml/scripts/evaluate.py --run ml/runs/swin_tiny_oasis
python ml/scripts/calibrate.py --resnet ml/runs/resnet18_oasis --swin ml/runs/swin_tiny_oasis --out ml/runs/ensemble_oasis
python ml/scripts/export_onnx.py --run ml/runs/resnet18_oasis --calibration ml/runs/ensemble_oasis/calibration.json
python ml/scripts/export_onnx.py --run ml/runs/swin_tiny_oasis --calibration ml/runs/ensemble_oasis/calibration.json

# 5. publish: bundle → (private) HF repo → Supabase model_versions → web research JSON
python ml/scripts/publish.py --dataset oasis --version 1.0.0 \
  --resnet ml/runs/resnet18_oasis --swin ml/runs/swin_tiny_oasis --ensemble ml/runs/ensemble_oasis \
  --hf-repo <user>/neuroscan-models --supabase --activate
```

Smoke test without licensed data: `make_synthetic_mri.py` generates labelled SYNTHETIC phantoms
(`--dataset synthetic` configs), which exercise every step on CPU in ~10 minutes.

## Key design points
- **Subject-level splits** (`make_splits.py`): no OASIS subject appears in two splits; OASIS has only
  ~2 Moderate (CDR 2) subjects, so Moderate metrics are reported with a caveat plus a 3-class view.
- **Calibration**: temperature scaling on validation logits; ensemble weight bounded to [0.2, 0.8].
- **Explainability**: both networks end in GAP → linear, so Grad-CAM at the last feature layer equals
  CAM; the API computes it from ONNX features without autograd (`tests/test_export.py` proves equality).
