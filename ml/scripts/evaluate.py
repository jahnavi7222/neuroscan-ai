"""Evaluate a trained run on val + test: metrics, plots, logits for calibration, CPU latency.

  python ml/scripts/evaluate.py --run ml/runs/resnet18_oasis
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
from torch.utils.data import DataLoader  # noqa: E402

from alzmri.calibration import softmax  # noqa: E402
from alzmri.checkpoint import load_checkpoint  # noqa: E402
from alzmri.constants import CLASSES  # noqa: E402
from alzmri.data import MRISliceDataset, eval_transform, load_manifest  # noqa: E402
from alzmri.metrics import classification_metrics, merge_mild_moderate, roc_curves  # noqa: E402
from alzmri.models import count_params  # noqa: E402


@torch.no_grad()
def collect_logits(model, ds, device, batch_size=64) -> tuple[np.ndarray, np.ndarray]:
    dl = DataLoader(ds, batch_size=batch_size, shuffle=False, num_workers=2)
    out, labels = [], []
    for x, y in dl:
        out.append(model(x.to(device)).float().cpu().numpy())
        labels.append(y.numpy())
    return np.concatenate(out), np.concatenate(labels)


@torch.no_grad()
def cpu_latency_ms(model, img_size=224, runs=30) -> float:
    m = model.to("cpu").eval()
    x = torch.randn(1, 3, img_size, img_size)
    for _ in range(3):
        m(x)
    t0 = time.perf_counter()
    for _ in range(runs):
        m(x)
    return round((time.perf_counter() - t0) / runs * 1000, 2)


def plot_all(run: Path, history: list[dict], metrics: dict) -> None:
    if history:
        ep = [h["epoch"] for h in history]
        fig, ax = plt.subplots(1, 2, figsize=(10, 4))
        ax[0].plot(ep, [h["train_loss"] for h in history], label="train")
        ax[0].plot(ep, [h["val_loss"] for h in history], label="val")
        ax[0].set_title("Loss")
        ax[1].plot(ep, [h["train_acc"] for h in history], label="train acc")
        ax[1].plot(ep, [h["val_acc"] for h in history], label="val acc")
        ax[1].plot(ep, [h["val_macro_f1"] for h in history], label="val macro-F1")
        ax[1].set_title("Accuracy / F1")
        for a in ax:
            a.set_xlabel("epoch")
            a.legend()
        fig.tight_layout()
        fig.savefig(run / "curves.png", dpi=120)
        plt.close(fig)

    cm = np.array(metrics["confusion_matrix"])
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(CLASSES)), [c.replace("Demented", "") for c in CLASSES], rotation=30)
    ax.set_yticks(range(len(CLASSES)), [c.replace("Demented", "") for c in CLASSES])
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black")
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title("Confusion matrix (test)")
    fig.tight_layout()
    fig.savefig(run / "confusion.png", dpi=120)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = ap.parse_args()

    run = Path(args.run)
    model, ckpt = load_checkpoint(run / "best.pt", args.device)
    cfg = ckpt["config"]
    results = {"model": cfg["model"], "dataset": cfg["dataset"], "best_epoch": ckpt["epoch"]}
    for split in ("val", "test"):
        df = load_manifest(cfg["manifest"], split, cfg.get("limit_per_class"), cfg["seed"])
        if df.empty:
            continue
        ds = MRISliceDataset(df, cfg["data_root"], eval_transform(), cfg.get("img_size", 224))
        logits, labels = collect_logits(model, ds, args.device)
        np.savez_compressed(run / f"logits_{split}.npz", logits=logits, labels=labels)
        probs = softmax(logits)
        results[split] = classification_metrics(probs, labels)
        if split == "test":
            results["test_roc"] = roc_curves(probs, labels)
            if cfg["dataset"] in ("oasis", "synthetic"):
                p3, y3, cls3 = merge_mild_moderate(probs, labels)
                results["test_3class"] = classification_metrics(p3, y3, cls3)

    results["num_params"] = count_params(model)
    results["cpu_latency_ms"] = cpu_latency_ms(model, cfg.get("img_size", 224))
    history = json.loads((run / "history.json").read_text()) if (run / "history.json").exists() else []
    (run / "metrics.json").write_text(json.dumps(results, indent=2))
    if "test" in results:
        plot_all(run, history, results["test"])
        t = results["test"]
        print(f"[{cfg['model']}/{cfg['dataset']}] test acc={t['accuracy']} macro-F1={t['macro_f1']} "
              f"AUC={t['macro_auc_ovr']} ECE={t['ece']} latency={results['cpu_latency_ms']}ms")


if __name__ == "__main__":
    main()
