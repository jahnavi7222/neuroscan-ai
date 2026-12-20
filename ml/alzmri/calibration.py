"""Temperature scaling and ensemble weighting (numpy only, so the API can reuse `softmax`)."""

from __future__ import annotations

import numpy as np


def softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    z = np.asarray(logits, dtype=np.float64) / temperature
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return (e / e.sum(axis=-1, keepdims=True)).astype(np.float32)


def nll(probs: np.ndarray, labels: np.ndarray) -> float:
    p = np.clip(probs[np.arange(len(labels)), labels], 1e-12, 1.0)
    return float(-np.log(p).mean())


def fit_temperature(logits: np.ndarray, labels: np.ndarray, lo: float = 0.05, hi: float = 20.0) -> float:
    """Minimise validation NLL over T with a golden-section search on log T."""
    a, b = np.log(lo), np.log(hi)
    gr = (np.sqrt(5) - 1) / 2

    def f(log_t: float) -> float:
        return nll(softmax(logits, float(np.exp(log_t))), labels)

    c, d = b - gr * (b - a), a + gr * (b - a)
    for _ in range(80):
        if f(c) < f(d):
            b = d
        else:
            a = c
        c, d = b - gr * (b - a), a + gr * (b - a)
    return float(np.exp((a + b) / 2))


def expected_calibration_error(probs: np.ndarray, labels: np.ndarray, n_bins: int = 15) -> float:
    conf = probs.max(axis=1)
    pred = probs.argmax(axis=1)
    correct = (pred == labels).astype(np.float64)
    bins = np.linspace(0, 1, n_bins + 1)
    ece = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            ece += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(ece)


def ensemble_probs(prob_list: list[np.ndarray], weights: list[float]) -> np.ndarray:
    w = np.asarray(weights, dtype=np.float64)
    w = w / w.sum()
    out = sum(wi * p for wi, p in zip(w, prob_list))
    return np.asarray(out, dtype=np.float32)


def fit_ensemble_weight(p_a: np.ndarray, p_b: np.ndarray, labels: np.ndarray, step: float = 0.05,
                        lo: float = 0.2, hi: float = 0.8) -> float:
    """Weight for model A minimising validation NLL (ties -> closer to 0.5).

    Bounded to [lo, hi] so both models always contribute: a small validation set can
    otherwise collapse the ensemble onto one model."""
    best_w, best = 0.5, float("inf")
    for w in np.arange(lo, hi + 1e-9, step):
        loss = nll(w * p_a + (1 - w) * p_b, labels) + 1e-6 * abs(w - 0.5)
        if loss < best:
            best_w, best = float(round(w, 4)), loss
    return best_w
