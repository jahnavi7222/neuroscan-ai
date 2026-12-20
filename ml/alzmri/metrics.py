"""Evaluation metrics matching the project specification (slide 30)."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import confusion_matrix, roc_auc_score, roc_curve

from alzmri.calibration import expected_calibration_error, nll
from alzmri.constants import CLASSES


def classification_metrics(probs: np.ndarray, labels: np.ndarray, classes=CLASSES) -> dict:
    """Accuracy, per-class precision/recall/F1/specificity/AUC, macro & weighted averages,
    confusion matrix (rows = actual, cols = predicted), cross-entropy, ECE."""
    n_cls = len(classes)
    preds = probs.argmax(axis=1)
    cm = confusion_matrix(labels, preds, labels=list(range(n_cls)))
    total = cm.sum()
    per_class = {}
    for i, name in enumerate(classes):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        tn = total - tp - fp - fn
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        specificity = tn / (tn + fp) if tn + fp else 0.0
        y_bin = (labels == i).astype(int)
        auc = float(roc_auc_score(y_bin, probs[:, i])) if 0 < y_bin.sum() < len(y_bin) else None
        per_class[name] = {
            "precision": round(float(precision), 4),
            "recall": round(float(recall), 4),
            "f1": round(float(f1), 4),
            "specificity": round(float(specificity), 4),
            "auc": None if auc is None else round(auc, 4),
            "support": int(cm[i, :].sum()),
        }
    present = [c for c in classes if per_class[c]["support"] > 0]
    supports = np.array([per_class[c]["support"] for c in present], dtype=float)

    def macro(key: str) -> float:
        return round(float(np.mean([per_class[c][key] for c in present])), 4)

    def weighted(key: str) -> float:
        return round(float(np.average([per_class[c][key] for c in present], weights=supports)), 4)

    aucs = [per_class[c]["auc"] for c in present if per_class[c]["auc"] is not None]
    return {
        "n": int(total),
        "accuracy": round(float(np.trace(cm) / total), 4) if total else 0.0,
        "macro_precision": macro("precision"),
        "macro_recall": macro("recall"),
        "macro_f1": macro("f1"),
        "macro_specificity": macro("specificity"),
        "weighted_f1": weighted("f1"),
        "macro_auc_ovr": round(float(np.mean(aucs)), 4) if aucs else None,
        "cross_entropy": round(nll(probs, labels), 4),
        "ece": round(expected_calibration_error(probs, labels), 4),
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
        "classes": list(classes),
    }


def roc_curves(probs: np.ndarray, labels: np.ndarray, classes=CLASSES, max_points: int = 60) -> dict:
    """Down-sampled one-vs-rest ROC curves for the dashboard."""
    out = {}
    for i, name in enumerate(classes):
        y = (labels == i).astype(int)
        if not 0 < y.sum() < len(y):
            continue
        fpr, tpr, _ = roc_curve(y, probs[:, i])
        idx = np.unique(np.linspace(0, len(fpr) - 1, min(max_points, len(fpr))).astype(int))
        out[name] = {"fpr": np.round(fpr[idx], 4).tolist(), "tpr": np.round(tpr[idx], 4).tolist()}
    return out


def merge_mild_moderate(probs: np.ndarray, labels: np.ndarray) -> tuple[np.ndarray, np.ndarray, tuple[str, ...]]:
    """3-class view (Mild + Moderate merged) used for the OASIS subject-split report."""
    p3 = np.concatenate([probs[:, :2], probs[:, 2:].sum(axis=1, keepdims=True)], axis=1)
    y3 = np.minimum(labels, 2)
    return p3, y3, ("NonDemented", "VeryMildDemented", "Mild+ModerateDemented")
