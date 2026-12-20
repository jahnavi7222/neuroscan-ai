"""Temperature-scale each model on validation logits and fit the ensemble weight.

  python ml/scripts/calibrate.py --resnet ml/runs/resnet18_oasis --swin ml/runs/swin_tiny_oasis \
      --out ml/runs/ensemble_oasis

Writes calibration.json (temperatures + weights, consumed by export/publish) and metrics.json
(test metrics before/after calibration for each model and for the ensemble).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from alzmri.calibration import ensemble_probs, fit_ensemble_weight, fit_temperature, softmax
from alzmri.metrics import classification_metrics, merge_mild_moderate, roc_curves


def load(run: Path, split: str) -> tuple[np.ndarray, np.ndarray]:
    z = np.load(run / f"logits_{split}.npz")
    return z["logits"], z["labels"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--resnet", required=True)
    ap.add_argument("--swin", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    runs = {"resnet18": Path(args.resnet), "swin_tiny": Path(args.swin)}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    temps, val_probs, test_probs, report = {}, {}, {}, {}
    y_val = y_test = None
    for name, run in runs.items():
        lv, y_val = load(run, "val")
        lt, y_test = load(run, "test")
        t = fit_temperature(lv, y_val)
        temps[name] = round(t, 4)
        val_probs[name] = softmax(lv, t)
        test_probs[name] = softmax(lt, t)
        report[name] = {
            "temperature": temps[name],
            "test_uncalibrated": classification_metrics(softmax(lt), y_test),
            "test_calibrated": classification_metrics(test_probs[name], y_test),
        }

    w = fit_ensemble_weight(val_probs["resnet18"], val_probs["swin_tiny"], y_val)
    weights = {"resnet18": w, "swin_tiny": round(1 - w, 4)}
    p_ens = ensemble_probs([test_probs["resnet18"], test_probs["swin_tiny"]], [w, 1 - w])
    report["ensemble"] = {
        "weights": weights,
        "test": classification_metrics(p_ens, y_test),
        "test_roc": roc_curves(p_ens, y_test),
    }
    dataset = json.loads((runs["resnet18"] / "metrics.json").read_text()).get("dataset")
    if dataset in ("oasis", "synthetic"):
        p3, y3, cls3 = merge_mild_moderate(p_ens, y_test)
        report["ensemble"]["test_3class"] = classification_metrics(p3, y3, cls3)

    (out / "calibration.json").write_text(json.dumps({"temperatures": temps, "ensemble_weights": weights}, indent=2))
    (out / "metrics.json").write_text(json.dumps(report, indent=2))
    for name in runs:
        u, c = report[name]["test_uncalibrated"], report[name]["test_calibrated"]
        print(f"{name}: T={temps[name]} ECE {u['ece']} -> {c['ece']}, acc {c['accuracy']}, macro-F1 {c['macro_f1']}")
    e = report["ensemble"]["test"]
    print(f"ensemble {weights}: acc {e['accuracy']} macro-F1 {e['macro_f1']} AUC {e['macro_auc_ovr']} ECE {e['ece']}")


if __name__ == "__main__":
    main()
