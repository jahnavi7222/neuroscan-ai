"""Class Activation Maps computed from exported features (no autograd needed).

Both ResNet18 and Swin-Tiny end in:  features A (C x h x w) -> global average pool -> linear (W, b).
For class c:  logit_c = sum_k W[c,k] * mean_hw(A_k) + b_c
so  d logit_c / d A_k(i,j) = W[c,k] / (h*w)  is spatially constant, and Grad-CAM at this
layer (alpha_k = mean gradient) reduces exactly to CAM:  ReLU( sum_k W[c,k] * A_k ).
`ml/tests/test_export.py` checks agreement with pytorch-grad-cam.
"""

from __future__ import annotations

import cv2
import numpy as np


def compute_cam(features: np.ndarray, weights: np.ndarray, class_idx: int, out_size: int = 224) -> np.ndarray:
    """features: C x h x w (float); weights: num_classes x C. Returns float32 HxW in [0, 1]."""
    if features.ndim == 4:
        features = features[0]
    cam = np.tensordot(weights[class_idx].astype(np.float32), features.astype(np.float32), axes=(0, 0))
    cam = np.maximum(cam, 0)
    cam = cv2.resize(cam, (out_size, out_size), interpolation=cv2.INTER_CUBIC)
    cam = np.maximum(cam, 0)
    peak = float(cam.max())
    if peak > 0:
        cam = cam / peak
    return cam.astype(np.float32)


# Single-hue heatmap (magnitude -> opacity + lightness), not a rainbow colormap:
# rainbow scales (e.g. JET) create false boundaries and are not colour-blind safe.
HEAT_RGB = np.array([232, 67, 26], dtype=np.float32)   # warm red-orange
HEAT_LIGHT = np.array([255, 214, 102], dtype=np.float32)  # light end (low but non-zero influence)


def _heat_colours(cam: np.ndarray) -> np.ndarray:
    c = np.clip(cam, 0, 1)[..., None]
    return HEAT_LIGHT * (1 - c) + HEAT_RGB * c


def overlay(gray: np.ndarray, cam: np.ndarray, strength: float = 0.75) -> np.ndarray:
    """Blend a [0,1] heatmap over a uint8 grayscale image. Returns RGB uint8."""
    if cam.shape != gray.shape:
        cam = cv2.resize(cam, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_CUBIC)
    alpha = (np.clip(cam, 0, 1) ** 1.5 * strength)[..., None]
    base = np.repeat(gray[..., None].astype(np.float32), 3, axis=2)
    out = base * (1 - alpha) + _heat_colours(cam) * alpha
    return out.clip(0, 255).astype(np.uint8)


def heatmap_rgba(cam: np.ndarray) -> np.ndarray:
    """Transparent-background heatmap (RGBA) so the UI can adjust opacity client-side."""
    alpha = (np.clip(cam, 0, 1) ** 1.5 * 255).astype(np.uint8)
    return np.dstack([_heat_colours(cam).astype(np.uint8), alpha])
