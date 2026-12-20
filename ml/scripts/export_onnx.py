"""Export a trained run to ONNX (outputs: logits, features) + head.json, with parity checks.

  python ml/scripts/export_onnx.py --run ml/runs/resnet18_oasis --calibration ml/runs/ensemble_oasis/calibration.json

Writes <run>/export/{model_name}.onnx and {model_name}.head.json. The API needs nothing else.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch

from alzmri.cam import compute_cam
from alzmri.checkpoint import load_checkpoint
from alzmri.constants import CLASSES, IMAGENET_MEAN, IMAGENET_STD
from alzmri.models import (
    LogitsAndFeatures,
    classifier_layer,
    count_params,
    gradcam_target_layer,
    swin_reshape_transform,
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gradcam_reference(model, name: str, x: torch.Tensor, class_idx: int) -> np.ndarray:
    from pytorch_grad_cam import GradCAM
    from pytorch_grad_cam.utils.model_targets import ClassifierOutputTarget

    kwargs = {"reshape_transform": swin_reshape_transform} if name == "swin_tiny" else {}
    if name == "swin_tiny":
        # Grad-CAM on the final norm output equals CAM on exported features; norm1 of the
        # last block is the conventional Swin target, so compare against the final norm.
        target = model.norm
    else:
        target = gradcam_target_layer(model, name)
    with GradCAM(model=model, target_layers=[target], **kwargs) as cam:
        return cam(input_tensor=x, targets=[ClassifierOutputTarget(class_idx)])[0]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--calibration", help="calibration.json from calibrate.py")
    ap.add_argument("--opset", type=int, default=17)
    ap.add_argument("--skip-gradcam-check", action="store_true")
    args = ap.parse_args()

    run = Path(args.run)
    model, ckpt = load_checkpoint(run / "best.pt", "cpu")
    name = ckpt["model_name"]
    size = ckpt["config"].get("img_size", 224)
    export_dir = run / "export"
    export_dir.mkdir(exist_ok=True)
    onnx_path = export_dir / f"{name}.onnx"

    wrapper = LogitsAndFeatures(model, name).eval()
    dummy = torch.randn(1, 3, size, size)
    torch.onnx.export(
        wrapper, dummy, str(onnx_path), opset_version=args.opset,
        input_names=["input"], output_names=["logits", "features"],
        dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}, "features": {0: "batch"}},
        dynamo=False,
    )

    # Parity: ONNX vs torch.
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    x = torch.randn(2, 3, size, size)
    with torch.no_grad():
        t_logits, t_feats = wrapper(x)
    o_logits, o_feats = sess.run(None, {"input": x.numpy()})
    logit_err = float(np.abs(o_logits - t_logits.numpy()).max())
    assert logit_err < 1e-3, f"ONNX logits mismatch: {logit_err}"

    fc = classifier_layer(model)
    weight = fc.weight.detach().numpy()
    bias = fc.bias.detach().numpy()
    # CAM sanity: pooled features through the head reproduce the logits.
    recon = o_feats.mean(axis=(2, 3)) @ weight.T + bias
    recon_err = float(np.abs(recon - o_logits).max())
    assert recon_err < 1e-3, f"head reconstruction mismatch: {recon_err}"

    cam_corr = None
    if not args.skip_gradcam_check:
        cls = int(o_logits[0].argmax())
        ours = compute_cam(o_feats[0], weight, cls, size)
        ref = gradcam_reference(model, name, x[:1].clone().requires_grad_(True), cls)
        if ours.std() > 0 and ref.std() > 0:
            cam_corr = float(np.corrcoef(ours.ravel(), ref.ravel())[0, 1])
            print(f"CAM vs pytorch-grad-cam correlation: {cam_corr:.4f}")

    temperature = 1.0
    if args.calibration:
        temperature = json.loads(Path(args.calibration).read_text())["temperatures"][name]

    head = {
        "model_name": name,
        "classes": list(CLASSES),
        "input_size": size,
        "mean": IMAGENET_MEAN,
        "std": IMAGENET_STD,
        "temperature": temperature,
        "num_params": count_params(model),
        "feature_shape": list(o_feats.shape[1:]),
        "weight": np.round(weight, 7).tolist(),
        "bias": np.round(bias, 7).tolist(),
        "onnx_sha256": sha256(onnx_path),
        "parity": {"max_logit_err": logit_err, "head_recon_err": recon_err, "cam_corr_gradcam": cam_corr},
        "trained_on": ckpt["config"]["dataset"],
        "best_epoch": ckpt["epoch"],
    }
    (export_dir / f"{name}.head.json").write_text(json.dumps(head))
    print(f"exported {onnx_path} ({onnx_path.stat().st_size / 1e6:.1f} MB), logit err {logit_err:.2e}")


if __name__ == "__main__":
    main()
