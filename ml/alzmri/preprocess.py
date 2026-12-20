"""MRI preprocessing shared by training and the inference API (numpy + OpenCV only).

Pipeline (each stage is returned so the UI can show it):
    decode -> grayscale -> brain-region crop -> CLAHE -> resize 224 -> 3ch -> ImageNet normalise

The public datasets used here are already skull-stripped; the "skull-strip" step of
the project description is implemented as an Otsu brain mask + tight crop, which also
removes scanner-dependent black borders.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image, ImageOps

from alzmri.constants import IMAGENET_MEAN, IMAGENET_STD, INPUT_SIZE

MAX_SIDE = 1024
MIN_SIDE = 64


@dataclass
class PreprocessResult:
    original: np.ndarray          # uint8 HxW (grayscale, as decoded)
    cropped: np.ndarray           # uint8, brain bounding box
    enhanced: np.ndarray          # uint8, after CLAHE
    resized: np.ndarray           # uint8 INPUT_SIZE x INPUT_SIZE
    tensor: np.ndarray            # float32 1x3xHxW, normalised
    brain_mask_ratio: float       # brain pixels / image pixels in original
    crop_box: tuple[int, int, int, int] = field(default=(0, 0, 0, 0))  # x, y, w, h


def decode_image(data: bytes) -> np.ndarray:
    """Decode PNG/JPEG bytes to an RGB uint8 array (EXIF orientation applied)."""
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("I;16", "I;16B", "I"):
            arr = np.asarray(im, dtype=np.float32)
            arr = (255 * (arr - arr.min()) / max(float(np.ptp(arr)), 1.0)).astype(np.uint8)
            return np.stack([arr] * 3, axis=-1)
        return np.asarray(im.convert("RGB"))


def to_gray(rgb: np.ndarray) -> np.ndarray:
    if rgb.ndim == 2:
        return rgb.astype(np.uint8)
    return cv2.cvtColor(rgb.astype(np.uint8), cv2.COLOR_RGB2GRAY)


def limit_size(gray: np.ndarray, max_side: int = MAX_SIDE) -> np.ndarray:
    h, w = gray.shape
    scale = max_side / max(h, w)
    if scale >= 1:
        return gray
    return cv2.resize(gray, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)


def brain_mask(gray: np.ndarray) -> np.ndarray:
    """Binary mask (uint8 0/255) of the largest bright connected region."""
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, th = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # Background in skull-stripped slices is ~0; Otsu may pick a high threshold
    # on low-contrast images, so also accept anything clearly above black.
    th = cv2.bitwise_or(th, (blur > 20).astype(np.uint8) * 255)
    th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(th, connectivity=8)
    if n <= 1:
        return np.zeros_like(gray)
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    mask = (labels == largest).astype(np.uint8) * 255
    # Fill holes (ventricles are dark but inside the brain).
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = np.zeros_like(mask)
    cv2.drawContours(filled, contours, -1, 255, thickness=cv2.FILLED)
    return filled


def crop_to_brain(gray: np.ndarray, margin: float = 0.04) -> tuple[np.ndarray, tuple[int, int, int, int], float]:
    mask = brain_mask(gray)
    ratio = float((mask > 0).mean())
    if ratio < 0.05:
        h, w = gray.shape
        return gray, (0, 0, w, h), ratio
    x, y, w, h = cv2.boundingRect(mask)
    # Square box around the brain so resizing does not distort anatomy.
    side = int(max(w, h) * (1 + 2 * margin))
    cx, cy = x + w // 2, y + h // 2
    x0, y0 = cx - side // 2, cy - side // 2
    padded = cv2.copyMakeBorder(gray, side, side, side, side, cv2.BORDER_CONSTANT, value=0)
    crop = padded[y0 + side : y0 + 2 * side, x0 + side : x0 + 2 * side]
    return crop, (x0, y0, side, side), ratio


def apply_clahe(gray: np.ndarray, clip_limit: float = 2.0, tile: int = 8) -> np.ndarray:
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile, tile))
    return clahe.apply(gray)


def normalise(gray224: np.ndarray) -> np.ndarray:
    """uint8 HxW -> float32 1x3xHxW with ImageNet statistics."""
    x = gray224.astype(np.float32) / 255.0
    x = np.stack([x, x, x], axis=0)
    mean = np.asarray(IMAGENET_MEAN, dtype=np.float32)[:, None, None]
    std = np.asarray(IMAGENET_STD, dtype=np.float32)[:, None, None]
    return ((x - mean) / std)[None, ...].astype(np.float32)


def prepare_gray(gray: np.ndarray, size: int = INPUT_SIZE, clahe: bool = True) -> PreprocessResult:
    gray = limit_size(gray)
    cropped, box, ratio = crop_to_brain(gray)
    enhanced = apply_clahe(cropped) if clahe else cropped
    resized = cv2.resize(enhanced, (size, size), interpolation=cv2.INTER_AREA)
    return PreprocessResult(
        original=gray,
        cropped=cropped,
        enhanced=enhanced,
        resized=resized,
        tensor=normalise(resized),
        brain_mask_ratio=ratio,
        crop_box=box,
    )


def preprocess_bytes(data: bytes, size: int = INPUT_SIZE) -> PreprocessResult:
    return prepare_gray(to_gray(decode_image(data)), size=size)


# --------------------------------------------------------------------------- input gate
@dataclass
class GateResult:
    ok: bool
    reasons: list[str]
    stats: dict[str, float]


def mri_likeness(rgb: np.ndarray) -> GateResult:
    """Cheap heuristics that reject obviously non-MRI uploads (photos, documents, screenshots).

    This is NOT a guarantee that an image is a brain MRI; it catches common misuse.
    """
    reasons: list[str] = []
    h, w = rgb.shape[:2]
    if min(h, w) < MIN_SIDE:
        reasons.append(f"image too small ({w}x{h}); minimum side is {MIN_SIDE}px")
    rgbf = rgb.astype(np.float32)
    colourfulness = float(
        np.mean(np.abs(rgbf[..., 0] - rgbf[..., 1])) + np.mean(np.abs(rgbf[..., 1] - rgbf[..., 2]))
    ) if rgb.ndim == 3 else 0.0
    gray = to_gray(rgb)
    dark_ratio = float((gray < 25).mean())
    bright_ratio = float((gray > 235).mean())
    _, _, mask_ratio = crop_to_brain(limit_size(gray, 512))
    if colourfulness > 12:
        reasons.append("image is in colour; MRI slices are grayscale")
    if dark_ratio < 0.15:
        reasons.append("no dark background around the head; does not look like an MRI slice")
    if bright_ratio > 0.30:
        reasons.append("image is mostly white; looks like a document or screenshot")
    if not 0.10 <= mask_ratio <= 0.92:
        reasons.append("could not find a single brain-shaped region")
    return GateResult(
        ok=not reasons,
        reasons=reasons,
        stats={
            "colourfulness": round(colourfulness, 3),
            "dark_ratio": round(dark_ratio, 4),
            "bright_ratio": round(bright_ratio, 4),
            "brain_mask_ratio": round(mask_ratio, 4),
        },
    )
