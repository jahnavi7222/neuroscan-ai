"""Train ResNet18 or Swin-Tiny on a split manifest.

  python ml/scripts/train.py --config ml/configs/resnet18_oasis.yaml
  # CPU smoke run on a tiny subset:
  python ml/scripts/train.py --config ml/configs/resnet18_synthetic.yaml --epochs 1 --limit-per-class 40

Outputs (ml/runs/<model>_<dataset>/): best.pt, history.json, config.json
"""

from __future__ import annotations

import argparse
import json
import math
import random
import subprocess
import time
from pathlib import Path

import numpy as np
import torch
import yaml
from sklearn.metrics import f1_score
from torch import nn
from torch.utils.data import DataLoader

from alzmri.checkpoint import save_checkpoint
from alzmri.data import MRISliceDataset, class_weights, eval_transform, load_manifest, train_transform
from alzmri.models import build_model, count_params

DEFAULTS = {
    "epochs": 30,
    "batch_size": 32,
    "lr": 3e-4,
    "weight_decay": 0.05,
    "warmup_epochs": 1,
    "label_smoothing": 0.1,
    "drop_rate": 0.3,
    "patience": 5,
    "num_workers": 2,
    "seed": 42,
    "class_weight_power": 0.5,
    "pretrained": True,
    "img_size": 224,
    "limit_per_class": None,
}


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def git_commit() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return None


@torch.no_grad()
def run_eval(model: nn.Module, loader: DataLoader, device: str, criterion: nn.Module) -> dict:
    model.eval()
    losses, preds, labels = [], [], []
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        logits = model(x)
        losses.append(criterion(logits, y).item() * len(y))
        preds.append(logits.argmax(1).cpu())
        labels.append(y.cpu())
    p, t = torch.cat(preds).numpy(), torch.cat(labels).numpy()
    return {
        "loss": float(sum(losses) / len(t)),
        "acc": float((p == t).mean()),
        "macro_f1": float(f1_score(t, p, average="macro", labels=np.unique(t), zero_division=0)),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--epochs", type=int)
    ap.add_argument("--limit-per-class", type=int, help="subsample each class (smoke tests)")
    ap.add_argument("--data-root")
    ap.add_argument("--manifest")
    ap.add_argument("--out")
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--no-pretrained", action="store_true")
    ap.add_argument("--batch-size", type=int)
    ap.add_argument("--num-workers", type=int)
    args = ap.parse_args()

    cfg = {**DEFAULTS, **yaml.safe_load(Path(args.config).read_text())}
    for key in ("epochs", "limit_per_class", "data_root", "manifest", "batch_size", "num_workers"):
        if getattr(args, key) is not None:
            cfg[key] = getattr(args, key)
    if args.no_pretrained:
        cfg["pretrained"] = False
    out = Path(args.out or f"ml/runs/{cfg['model']}_{cfg['dataset']}")
    out.mkdir(parents=True, exist_ok=True)
    seed_everything(cfg["seed"])
    device = args.device

    train_df = load_manifest(cfg["manifest"], "train", cfg["limit_per_class"], cfg["seed"])
    val_df = load_manifest(cfg["manifest"], "val", cfg["limit_per_class"], cfg["seed"])
    train_ds = MRISliceDataset(train_df, cfg["data_root"], train_transform(cfg["img_size"]), cfg["img_size"])
    val_ds = MRISliceDataset(val_df, cfg["data_root"], eval_transform(), cfg["img_size"])
    loader_kw = {"batch_size": cfg["batch_size"], "num_workers": cfg["num_workers"],
                 "pin_memory": device == "cuda", "persistent_workers": cfg["num_workers"] > 0}
    train_dl = DataLoader(train_ds, shuffle=True, drop_last=len(train_ds) > cfg["batch_size"], **loader_kw)
    val_dl = DataLoader(val_ds, shuffle=False, **loader_kw)

    model = build_model(cfg["model"], pretrained=cfg["pretrained"], drop_rate=cfg["drop_rate"]).to(device)
    weights = class_weights(train_ds.labels, power=cfg["class_weight_power"]).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights, label_smoothing=cfg["label_smoothing"])
    eval_criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=cfg["weight_decay"])
    steps_per_epoch = max(1, len(train_dl))
    total = cfg["epochs"] * steps_per_epoch
    warmup = cfg["warmup_epochs"] * steps_per_epoch

    def lr_lambda(step: int) -> float:
        if step < warmup:
            return (step + 1) / warmup
        return 0.5 * (1 + math.cos(math.pi * (step - warmup) / max(1, total - warmup)))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)
    scaler = torch.amp.GradScaler("cuda", enabled=device == "cuda")

    print(f"model={cfg['model']} params={count_params(model):,} train={len(train_ds)} val={len(val_ds)} "
          f"device={device} class_weights={weights.cpu().numpy().round(3).tolist()}")
    history: list[dict] = []
    best_f1, best_epoch, bad = -1.0, -1, 0
    started = time.time()
    for epoch in range(1, cfg["epochs"] + 1):
        model.train()
        t0, run_loss, correct, seen = time.time(), 0.0, 0, 0
        for x, y in train_dl:
            x, y = x.to(device, non_blocking=True), y.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=device == "cuda"):
                logits = model(x)
                loss = criterion(logits, y)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            run_loss += loss.item() * len(y)
            correct += (logits.argmax(1) == y).sum().item()
            seen += len(y)
        val = run_eval(model, val_dl, device, eval_criterion)
        row = {
            "epoch": epoch,
            "train_loss": round(run_loss / max(seen, 1), 5),
            "train_acc": round(correct / max(seen, 1), 5),
            "val_loss": round(val["loss"], 5),
            "val_acc": round(val["acc"], 5),
            "val_macro_f1": round(val["macro_f1"], 5),
            "lr": scheduler.get_last_lr()[0],
            "seconds": round(time.time() - t0, 1),
        }
        history.append(row)
        print(json.dumps(row))
        if val["macro_f1"] > best_f1:
            best_f1, best_epoch, bad = val["macro_f1"], epoch, 0
            save_checkpoint(out / "best.pt", model, cfg, epoch, val)
        else:
            bad += 1
            if bad >= cfg["patience"]:
                print(f"early stopping at epoch {epoch} (best {best_epoch})")
                break

    (out / "history.json").write_text(json.dumps(history, indent=2))
    (out / "config.json").write_text(json.dumps({
        **cfg,
        "best_epoch": best_epoch,
        "best_val_macro_f1": best_f1,
        "num_params": count_params(model),
        "train_images": len(train_ds),
        "val_images": len(val_ds),
        "device": device,
        "gpu": torch.cuda.get_device_name(0) if device == "cuda" else None,
        "train_minutes": round((time.time() - started) / 60, 2),
        "git_commit": git_commit(),
    }, indent=2, default=str))
    print(f"done: best val macro-F1 {best_f1:.4f} at epoch {best_epoch}; outputs in {out}")


if __name__ == "__main__":
    main()
