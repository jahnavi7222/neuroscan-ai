import numpy as np

from alzmri.constants import INPUT_SIZE, normalize_label
from alzmri.preprocess import decode_image, mri_likeness, preprocess_bytes


def test_pipeline_shapes_and_determinism(phantom_png):
    a = preprocess_bytes(phantom_png)
    b = preprocess_bytes(phantom_png)
    assert a.tensor.shape == (1, 3, INPUT_SIZE, INPUT_SIZE)
    assert a.tensor.dtype == np.float32
    assert a.resized.shape == (INPUT_SIZE, INPUT_SIZE)
    np.testing.assert_array_equal(a.tensor, b.tensor)
    # Normalised with ImageNet stats -> roughly in [-2.2, 2.7]
    assert -2.5 < a.tensor.min() < 0 < a.tensor.max() < 3.0
    assert 0.2 < a.brain_mask_ratio < 0.9


def test_crop_is_square_and_contains_brain(phantom_png):
    r = preprocess_bytes(phantom_png)
    h, w = r.cropped.shape
    assert h == w
    # Brain should fill most of the crop.
    assert (r.cropped > 20).mean() > 0.5


def test_gate_accepts_mri_like(phantom_png):
    g = mri_likeness(decode_image(phantom_png))
    assert g.ok, g.reasons


def test_gate_rejects_colour_photo(colour_photo_png):
    g = mri_likeness(decode_image(colour_photo_png))
    assert not g.ok
    assert any("colour" in r for r in g.reasons)


def test_gate_rejects_document(document_png):
    g = mri_likeness(decode_image(document_png))
    assert not g.ok


def test_label_normalisation():
    assert normalize_label("Non Demented") == "NonDemented"
    assert normalize_label("Very mild Dementia") == "VeryMildDemented"
    assert normalize_label("Mild Dementia") == "MildDemented"
    assert normalize_label("ModerateDemented") == "ModerateDemented"
