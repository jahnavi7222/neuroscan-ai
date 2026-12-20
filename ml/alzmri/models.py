"""Model construction and the export wrapper (requires the `train` extra)."""

from __future__ import annotations

import timm
import torch
from torch import nn

from alzmri.constants import NUM_CLASSES, TIMM_IDS


def build_model(name: str, num_classes: int = NUM_CLASSES, pretrained: bool = True, drop_rate: float = 0.3) -> nn.Module:
    if name not in TIMM_IDS:
        raise ValueError(f"unknown model {name!r}; choose from {sorted(TIMM_IDS)}")
    return timm.create_model(TIMM_IDS[name], pretrained=pretrained, num_classes=num_classes, drop_rate=drop_rate)


def classifier_layer(model: nn.Module) -> nn.Linear:
    head = model.get_classifier()
    if not isinstance(head, nn.Linear):
        raise TypeError(f"expected a Linear classifier, got {type(head).__name__}")
    return head


class LogitsAndFeatures(nn.Module):
    """Exports (logits, features NCHW) so CAM can be computed without autograd at inference."""

    def __init__(self, model: nn.Module, name: str):
        super().__init__()
        self.model = model
        self.name = name

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        feats = self.model.forward_features(x)
        logits = self.model.forward_head(feats)
        if self.name == "swin_tiny":  # timm Swin returns NHWC
            feats = feats.permute(0, 3, 1, 2)
        return logits, feats


def count_params(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())


def gradcam_target_layer(model: nn.Module, name: str):
    """Layer used with pytorch-grad-cam for the parity check / research notebook."""
    if name == "resnet18":
        return model.layer4[-1]
    return model.layers[-1].blocks[-1].norm1


def swin_reshape_transform(t: torch.Tensor) -> torch.Tensor:
    # timm Swin blocks output NHWC; pytorch-grad-cam expects NCHW.
    return t.permute(0, 3, 1, 2) if t.ndim == 4 else t
