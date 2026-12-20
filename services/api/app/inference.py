"""ONNX inference: preprocessing -> ResNet18 + Swin-Tiny -> calibrated ensemble -> CAM heatmaps."""

from __future__ import annotations

import io
import json
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

from alzmri.calibration import softmax
from alzmri.cam import compute_cam, heatmap_rgba, overlay
from alzmri.constants import CLASS_DISPLAY, CLASSES
from alzmri.preprocess import GateResult, decode_image, mri_likeness, prepare_gray, to_gray

MODEL_NAMES = ("resnet18", "swin_tiny")


def png(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG", optimize=True)
    return buf.getvalue()


@dataclass
class LoadedModel:
    name: str
    session: ort.InferenceSession
    weight: np.ndarray
    temperature: float
    head: dict


class ModelBundle:
    """Everything the API needs from ml/artifacts/<version>/ (or a smoke bundle)."""

    def __init__(self, model_dir: Path):
        self.dir = Path(model_dir)
        ens_path = self.dir / "ensemble.json"
        if not ens_path.exists():
            raise FileNotFoundError(f"no model bundle at {self.dir} (expected ensemble.json)")
        self.ensemble = json.loads(ens_path.read_text())
        self.version: str = self.ensemble["version"]
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.models: dict[str, LoadedModel] = {}
        for name in MODEL_NAMES:
            head = json.loads((self.dir / f"{name}.head.json").read_text())
            if head["classes"] != list(CLASSES):
                raise ValueError(f"{name}: class order mismatch {head['classes']}")
            sess = ort.InferenceSession(str(self.dir / f"{name}.onnx"), opts, providers=["CPUExecutionProvider"])
            temperature = float(self.ensemble.get("temperatures", {}).get(name, head.get("temperature", 1.0)))
            self.models[name] = LoadedModel(name, sess, np.asarray(head["weight"], np.float32), temperature, head)
        w = self.ensemble.get("weights", {})
        self.weights = {n: float(w.get(n, 0.5)) for n in MODEL_NAMES}
        total = sum(self.weights.values())
        self.weights = {n: v / total for n, v in self.weights.items()}

    def info(self) -> dict:
        return {
            "version": self.version,
            "dataset": self.ensemble.get("dataset"),
            "classes": list(CLASSES),
            "ensemble_weights": self.weights,
            "models": {
                n: {"params": m.head.get("num_params"), "temperature": m.temperature,
                    "feature_shape": m.head.get("feature_shape")}
                for n, m in self.models.items()
            },
        }


def describe_attention(cam: np.ndarray) -> str:
    """Plain-language, hedged description of where the heatmap is concentrated."""
    hot = cam >= np.quantile(cam, 0.9)
    if not hot.any():
        return "no concentrated region"
    ys, xs = np.nonzero(hot)
    h, w = cam.shape
    cy, cx = ys.mean() / h - 0.5, xs.mean() / w - 0.5
    r = float(np.hypot(cx, cy))
    if r < 0.15:
        return "the central region of the slice (around the ventricles)"
    if cy > 0.12 and abs(cx) < 0.3:
        return "the lower-central region of the slice (medial temporal area)"
    side = "left" if cx < 0 else "right"
    if r > 0.3:
        return f"the outer cortical margin on the image {side}"
    return f"the image-{side} hemisphere"


def probs_dict(p: np.ndarray) -> dict[str, float]:
    return {c: round(float(v), 5) for c, v in zip(CLASSES, p)}


class Analyzer:
    def __init__(self, bundle: ModelBundle, low_confidence: float = 0.6):
        self.bundle = bundle
        self.low_confidence = low_confidence

    def gate(self, data: bytes) -> tuple[np.ndarray | None, GateResult]:
        try:
            rgb = decode_image(data)
        except Exception:
            return None, GateResult(False, ["file could not be decoded as an image"], {})
        return rgb, mri_likeness(rgb)

    def run(self, rgb: np.ndarray) -> dict:
        """Full 8-stage result. Images are returned as PNG bytes under result['images']."""
        t_start = time.perf_counter()
        pre = prepare_gray(to_gray(rgb))
        t_pre = time.perf_counter()

        per_model: dict[str, dict] = {}
        cams: dict[str, np.ndarray] = {}
        features: dict[str, np.ndarray] = {}
        calibrated: dict[str, np.ndarray] = {}
        for name, m in self.bundle.models.items():
            t0 = time.perf_counter()
            logits, feats = m.session.run(None, {"input": pre.tensor})
            ms = (time.perf_counter() - t0) * 1000
            p = softmax(logits[0], m.temperature)
            calibrated[name] = p
            features[name] = feats[0]
            idx = int(p.argmax())
            cams[name] = compute_cam(feats[0], m.weight, idx, pre.resized.shape[0])
            fmap = feats[0]
            per_model[name] = {
                "predicted_class": CLASSES[idx],
                "confidence": round(float(p[idx]), 5),
                "probabilities": probs_dict(p),
                "raw_probabilities": probs_dict(softmax(logits[0])),
                "temperature": m.temperature,
                "inference_ms": round(ms, 1),
                "feature_map": {"channels": int(fmap.shape[0]), "grid": [int(fmap.shape[1]), int(fmap.shape[2])],
                                "mean_activation": round(float(fmap.mean()), 4)},
            }

        p_ens = sum(self.bundle.weights[n] * calibrated[n] for n in calibrated)
        e_idx = int(np.argmax(p_ens))
        # Ensemble CAM: each model's CAM for the ensemble class, combined with ensemble weights.
        ens_cam = np.zeros_like(cams["resnet18"])
        for name, m in self.bundle.models.items():
            c = cams[name] if per_model[name]["predicted_class"] == CLASSES[e_idx] else                 compute_cam(features[name], m.weight, e_idx, pre.resized.shape[0])
            ens_cam += self.bundle.weights[name] * c
        if ens_cam.max() > 0:
            ens_cam /= ens_cam.max()

        agree = len({v["predicted_class"] for v in per_model.values()}) == 1
        confidence = float(p_ens[e_idx])
        uncertain = confidence < self.low_confidence or not agree
        total_ms = (time.perf_counter() - t_start) * 1000

        images = {
            "original": png(pre.original),
            "preprocessed": png(pre.resized),
            "cam_resnet18": png(heatmap_rgba(cams["resnet18"])),
            "cam_swin_tiny": png(heatmap_rgba(cams["swin_tiny"])),
            "cam_ensemble": png(heatmap_rgba(ens_cam)),
            "overlay_ensemble": png(overlay(pre.resized, ens_cam)),
        }
        ensemble = {
            "predicted_class": CLASSES[e_idx],
            "display_name": CLASS_DISPLAY[CLASSES[e_idx]],
            "confidence": round(confidence, 5),
            "probabilities": probs_dict(p_ens),
            "weights": self.bundle.weights,
            "models_agree": agree,
            "uncertain": uncertain,
            "attention": describe_attention(ens_cam),
        }
        return {
            "model_version": self.bundle.version,
            "stages": {
                "preprocessing": {
                    "original_size": [int(pre.original.shape[1]), int(pre.original.shape[0])],
                    "crop_box": list(pre.crop_box),
                    "brain_mask_ratio": round(pre.brain_mask_ratio, 4),
                    "steps": ["grayscale", "brain-region crop (Otsu mask)", "CLAHE contrast enhancement",
                              "resize 224x224", "ImageNet normalisation"],
                    "ms": round((t_pre - t_start) * 1000, 1),
                },
                "models": per_model,
                "ensemble": ensemble,
            },
            "summary": ai_summary(ensemble, per_model),
            "total_ms": round(total_ms, 1),
            "images": images,
        }


def ai_summary(ens: dict, per_model: dict) -> str:
    pct = f"{ens['confidence'] * 100:.1f}%"
    parts = [
        f"The ensemble of ResNet18 and Swin-Tiny classified this MRI slice as {ens['display_name']} "
        f"with {pct} calibrated confidence."
    ]
    rn, sw = per_model["resnet18"], per_model["swin_tiny"]
    parts.append(
        f"ResNet18: {CLASS_DISPLAY[rn['predicted_class']]} ({rn['confidence'] * 100:.1f}%); "
        f"Swin-Tiny: {CLASS_DISPLAY[sw['predicted_class']]} ({sw['confidence'] * 100:.1f}%)."
    )
    parts.append("Both models agree." if ens["models_agree"] else "The two models disagree.")
    parts.append(f"The Grad-CAM heatmap is concentrated in {ens['attention']}.")
    if ens["uncertain"]:
        parts.append("This result is flagged as UNCERTAIN; specialist review is recommended.")
    parts.append("AI-generated research output — not a diagnosis; requires clinician review.")
    return " ".join(parts)
