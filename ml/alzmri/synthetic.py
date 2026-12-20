"""SYNTHETIC axial "MRI-like" phantom slices (NOT medical images).

Class-dependent changes loosely mimic Alzheimer's atrophy (enlarged ventricles, widened
sulci, smaller hippocampi, smaller brain) so the pipeline can be tested and smoke-trained
without licensed OASIS data.
"""

from __future__ import annotations

import cv2
import numpy as np

H, W = 208, 176


def phantom(cls_idx: int, rng: np.random.Generator, subject_shift: np.ndarray) -> np.ndarray:
    img = np.zeros((H, W), np.float32)
    cx, cy = W / 2 + subject_shift[0], H / 2 + subject_shift[1]
    atrophy = 1.0 - 0.035 * cls_idx + rng.normal(0, 0.01)
    a, b = 68 * atrophy, 86 * atrophy
    angle = rng.normal(0, 4)

    brain = np.zeros_like(img)
    cv2.ellipse(brain, (int(cx), int(cy)), (int(a), int(b)), angle, 0, 360, 1.0, -1)
    wm = np.zeros_like(img)
    cv2.ellipse(wm, (int(cx), int(cy)), (int(a - 9), int(b - 9)), angle, 0, 360, 1.0, -1)
    img += brain * 120 + wm * 70  # gray matter ring ~120, white matter ~190

    # Sulci: dark radial grooves, wider/longer with disease stage.
    n_sulci = 26
    for k in range(n_sulci):
        t = 2 * np.pi * k / n_sulci + rng.normal(0, 0.05)
        length = 8 + 4 * cls_idx + rng.normal(0, 1.5)
        width = 1 + cls_idx // 2 + int(rng.random() < 0.3 * cls_idx)
        x0, y0 = cx + a * np.cos(t), cy + b * np.sin(t)
        x1, y1 = cx + (a - length) * np.cos(t), cy + (b - length) * np.sin(t)
        cv2.line(img, (int(x0), int(y0)), (int(x1), int(y1)), 25.0, width)

    # Lateral ventricles: two dark lobes, enlarged with stage.
    v = 1.0 + 0.45 * cls_idx + rng.normal(0, 0.06)
    for side in (-1, 1):
        cv2.ellipse(img, (int(cx + side * 9 * v), int(cy - 4)), (int(6 * v), int(20 * v)),
                    angle + side * 12, 0, 360, 30.0, -1)
    # Hippocampal regions (medial temporal), shrinking with stage.
    hip = max(1, int(9 - 2 * cls_idx))
    for side in (-1, 1):
        cv2.ellipse(img, (int(cx + side * 30), int(cy + 38)), (hip, hip + 4), 0, 0, 360, 165.0, -1)

    noise = cv2.GaussianBlur(rng.normal(0, 18, img.shape).astype(np.float32), (0, 0), 1.6)
    img = (img + noise * (img > 10)) * rng.uniform(0.85, 1.1)
    img = cv2.GaussianBlur(img, (3, 3), 0)
    return np.clip(img, 0, 255).astype(np.uint8)
