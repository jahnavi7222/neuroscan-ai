"""Checkpoint save/load helpers shared by the training scripts (requires `train` extra)."""

from __future__ import annotations

from pathlib import Path

import torch

from alzmri.constants import CLASSES
from alzmri.models import build_model


def save_checkpoint(path: str | Path, model: torch.nn.Module, cfg: dict, epoch: int, val_metrics: dict) -> None:
    torch.save(
        {
            "model_name": cfg["model"],
            "classes": list(CLASSES),
            "state_dict": model.state_dict(),
            "config": cfg,
            "epoch": epoch,
            "val_metrics": val_metrics,
        },
        path,
    )


def load_checkpoint(path: str | Path, device: str = "cpu") -> tuple[torch.nn.Module, dict]:
    ckpt = torch.load(path, map_location=device, weights_only=False)
    cfg = ckpt["config"]
    model = build_model(ckpt["model_name"], num_classes=len(ckpt["classes"]), pretrained=False,
                        drop_rate=cfg.get("drop_rate", 0.0))
    model.load_state_dict(ckpt["state_dict"])
    model.to(device).eval()
    return model, ckpt
