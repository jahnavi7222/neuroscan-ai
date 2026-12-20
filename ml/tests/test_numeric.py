import numpy as np

from alzmri.calibration import (
    ensemble_probs,
    expected_calibration_error,
    fit_ensemble_weight,
    fit_temperature,
    softmax,
)
from alzmri.cam import compute_cam, heatmap_rgba, overlay
from alzmri.metrics import classification_metrics, merge_mild_moderate


def test_cam_matches_manual_weighted_sum():
    rng = np.random.default_rng(0)
    feats = rng.random((8, 7, 7)).astype(np.float32)
    w = rng.normal(size=(4, 8)).astype(np.float32)
    cam = compute_cam(feats, w, 2, out_size=7)
    manual = np.maximum(np.tensordot(w[2], feats, axes=(0, 0)), 0)
    manual = manual / manual.max()
    assert cam.shape == (7, 7)
    assert np.corrcoef(cam.ravel(), manual.ravel())[0, 1] > 0.99
    assert 0 <= cam.min() and cam.max() <= 1.0


def test_overlay_and_rgba_shapes():
    gray = np.full((224, 224), 100, np.uint8)
    cam = np.linspace(0, 1, 49, dtype=np.float32).reshape(7, 7)
    assert overlay(gray, cam).shape == (224, 224, 3)
    assert heatmap_rgba(compute_cam(np.ones((2, 7, 7)), np.ones((1, 2)), 0)).shape == (224, 224, 4)


def test_temperature_recovers_overconfidence():
    rng = np.random.default_rng(0)
    n = 4000
    labels = rng.integers(0, 4, n)
    true_logits = rng.normal(0, 1, (n, 4))
    true_logits[np.arange(n), labels] += 1.5
    # Sample labels from the true distribution so T_true = 1, then make the model 3x overconfident.
    p = softmax(true_logits)
    labels = np.array([rng.choice(4, p=row) for row in p])
    t = fit_temperature(true_logits * 3, labels)
    assert 2.4 < t < 3.6
    before = expected_calibration_error(softmax(true_logits * 3), labels)
    after = expected_calibration_error(softmax(true_logits * 3, t), labels)
    assert after < before


def test_ensemble_weight_prefers_better_model():
    rng = np.random.default_rng(1)
    labels = rng.integers(0, 4, 500)
    good = np.full((500, 4), 0.05, np.float32)
    good[np.arange(500), labels] = 0.85
    bad = np.full((500, 4), 0.25, np.float32)
    assert fit_ensemble_weight(good, bad, labels) == 0.8  # upper bound keeps both models
    np.testing.assert_allclose(ensemble_probs([good, bad], [1, 1]).sum(1), 1, atol=1e-5)


def test_metrics_definitions():
    labels = np.array([0, 0, 1, 1, 2, 3])
    preds = np.array([0, 1, 1, 1, 2, 3])
    probs = np.eye(4)[preds] * 0.9 + 0.025
    m = classification_metrics(probs, labels)
    assert m["accuracy"] == round(5 / 6, 4)
    nd = m["per_class"]["NonDemented"]
    assert nd["precision"] == 1.0 and nd["recall"] == 0.5 and nd["specificity"] == 1.0
    vm = m["per_class"]["VeryMildDemented"]
    assert vm["precision"] == round(2 / 3, 4) and vm["specificity"] == 0.75
    assert m["confusion_matrix"][0] == [1, 1, 0, 0]
    p3, y3, cls3 = merge_mild_moderate(probs, labels)
    assert p3.shape == (6, 3) and y3.max() == 2 and len(cls3) == 3
