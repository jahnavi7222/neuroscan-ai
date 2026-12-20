"""Checks the no-autograd CAM used by the API against pytorch-grad-cam, and ONNX parity."""

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("timm")

from alzmri.cam import compute_cam  # noqa: E402
from alzmri.models import LogitsAndFeatures, build_model, classifier_layer, swin_reshape_transform  # noqa: E402


def autograd_gradcam(model, name: str, x, cls: int) -> np.ndarray:
    """Textbook Grad-CAM at the last feature layer, at native feature resolution."""
    feats = model.forward_features(x)
    feats.retain_grad()
    model.forward_head(feats)[0, cls].backward()
    a, g = feats[0], feats.grad[0]
    if name == "swin_tiny":  # NHWC -> CHW
        a, g = a.permute(2, 0, 1), g.permute(2, 0, 1)
    alpha = g.mean(dim=(1, 2))
    return torch.relu((alpha[:, None, None] * a).sum(0)).detach().numpy()


@pytest.mark.parametrize("name", ["resnet18", "swin_tiny"])
def test_cam_equals_gradcam_at_last_layer(name):
    from pytorch_grad_cam import GradCAM
    from pytorch_grad_cam.utils.model_targets import ClassifierOutputTarget

    torch.manual_seed(0)
    model = build_model(name, pretrained=False, drop_rate=0.0).eval()
    wrapper = LogitsAndFeatures(model, name).eval()
    x = torch.randn(1, 3, 224, 224)
    with torch.no_grad():
        logits, feats = wrapper(x)
    # The CAM identity relies on logits == linear(mean(features)).
    fc = classifier_layer(model)
    recon = feats.mean(dim=(2, 3)) @ fc.weight.T + fc.bias
    assert torch.allclose(recon, logits, atol=1e-4)

    cls = int(logits.argmax())
    weight = fc.weight.detach().numpy()
    grid = feats.shape[-1]
    # Exact equality (up to scale) with textbook Grad-CAM at native resolution.
    ours_native = compute_cam(feats[0].numpy(), weight, cls, out_size=grid)
    ref_native = autograd_gradcam(model, name, x, cls)
    if ref_native.max() == 0:
        pytest.skip("degenerate CAM for random weights")
    np.testing.assert_allclose(ours_native, ref_native / ref_native.max(), atol=1e-4)

    # Sanity check against the pytorch-grad-cam package (different upsampling/normalisation).
    if name == "resnet18":
        target, kwargs = model.layer4[-1], {}
    else:
        target, kwargs = model.norm, {"reshape_transform": swin_reshape_transform}
    with GradCAM(model=model, target_layers=[target], **kwargs) as cam:
        ref = cam(input_tensor=x.clone().requires_grad_(True), targets=[ClassifierOutputTarget(cls)])[0]
    ours = compute_cam(feats[0].numpy(), weight, cls, 224)
    assert np.corrcoef(ours.ravel(), ref.ravel())[0, 1] > 0.97


def test_onnx_export_parity(tmp_path):
    ort = pytest.importorskip("onnxruntime")
    model = build_model("resnet18", pretrained=False, drop_rate=0.0).eval()
    wrapper = LogitsAndFeatures(model, "resnet18").eval()
    path = tmp_path / "m.onnx"
    torch.onnx.export(wrapper, torch.randn(1, 3, 224, 224), str(path), opset_version=17,
                      input_names=["input"], output_names=["logits", "features"],
                      dynamic_axes={"input": {0: "batch"}}, dynamo=False)
    sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    x = torch.randn(2, 3, 224, 224)
    with torch.no_grad():
        t_logits, t_feats = wrapper(x)
    o_logits, o_feats = sess.run(None, {"input": x.numpy()})
    assert o_feats.shape == (2, 512, 7, 7)
    np.testing.assert_allclose(o_logits, t_logits.numpy(), atol=1e-3)
