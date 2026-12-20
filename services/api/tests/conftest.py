import io
import json
import os
import sys
import time
from pathlib import Path

import jwt
import numpy as np
import onnx
import pytest
from onnx import TensorProto, helper, numpy_helper
from PIL import Image

API_ROOT = Path(__file__).resolve().parents[1]
REPO = API_ROOT.parents[1]
sys.path.insert(0, str(API_ROOT))
sys.path.insert(0, str(REPO / "ml"))

from alzmri.constants import CLASSES  # noqa: E402
from alzmri.synthetic import phantom  # noqa: E402

JWT_SECRET = "test-secret-with-at-least-32-bytes-long!!"
SUPABASE_URL = "https://test.supabase.co"


def tiny_model(path: Path, channels: int, seed: int) -> np.ndarray:
    """input(Nx3x224x224) -Conv(k=32,s=32)-> features(NxCx7x7) -GAP-> Gemm -> logits(Nx4).
    Same interface/CAM identity as the real exported models."""
    rng = np.random.default_rng(seed)
    conv_w = rng.normal(0, 0.05, (channels, 3, 32, 32)).astype(np.float32)
    fc_w = rng.normal(0, 0.5, (len(CLASSES), channels)).astype(np.float32)
    fc_b = np.zeros(len(CLASSES), np.float32)
    nodes = [
        helper.make_node("Conv", ["input", "conv_w"], ["conv"], kernel_shape=[32, 32], strides=[32, 32]),
        helper.make_node("Relu", ["conv"], ["features"]),
        helper.make_node("GlobalAveragePool", ["features"], ["gap"]),
        helper.make_node("Flatten", ["gap"], ["flat"]),
        helper.make_node("Gemm", ["flat", "fc_w", "fc_b"], ["logits"], transB=1),
    ]
    graph = helper.make_graph(
        nodes, "tiny",
        [helper.make_tensor_value_info("input", TensorProto.FLOAT, ["N", 3, 224, 224])],
        [helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["N", len(CLASSES)]),
         helper.make_tensor_value_info("features", TensorProto.FLOAT, ["N", channels, 7, 7])],
        [numpy_helper.from_array(conv_w, "conv_w"), numpy_helper.from_array(fc_w, "fc_w"),
         numpy_helper.from_array(fc_b, "fc_b")],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)])
    model.ir_version = 9
    onnx.save(model, path)
    return fc_w


@pytest.fixture(scope="session")
def bundle_dir(tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("models")
    for i, (name, ch) in enumerate((("resnet18", 16), ("swin_tiny", 12))):
        w = tiny_model(d / f"{name}.onnx", ch, i)
        (d / f"{name}.head.json").write_text(json.dumps({
            "model_name": name, "classes": list(CLASSES), "input_size": 224, "temperature": 1.0,
            "num_params": int(w.size), "feature_shape": [ch, 7, 7], "weight": w.tolist(), "bias": [0.0] * 4,
        }))
    (d / "ensemble.json").write_text(json.dumps({
        "version": "0.0.1-test", "dataset": "synthetic", "classes": list(CLASSES),
        "temperatures": {"resnet18": 1.5, "swin_tiny": 1.2}, "weights": {"resnet18": 0.6, "swin_tiny": 0.4},
    }))
    return d


@pytest.fixture(scope="session", autouse=True)
def env(bundle_dir):
    os.environ.update({
        "MODEL_DIR": str(bundle_dir),
        "SUPABASE_URL": SUPABASE_URL,  # set, but no service key => database disabled
        "SUPABASE_SERVICE_ROLE_KEY": "",
        "SUPABASE_JWT_SECRET": JWT_SECRET,
        "ALLOWED_ORIGINS": "http://localhost:3000",
        "LLM_PROVIDER": "none",
    })
    from app.config import get_settings

    get_settings.cache_clear()
    yield


def png_bytes(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="session")
def mri_png() -> bytes:
    return png_bytes(phantom(1, np.random.default_rng(3), np.zeros(2)))


@pytest.fixture(scope="session")
def colour_png() -> bytes:
    rng = np.random.default_rng(1)
    img = rng.integers(0, 255, (200, 200, 3), dtype=np.uint8)
    img[..., 0] = 255
    return png_bytes(img)


def make_token(sub: str, secret: str = JWT_SECRET, exp_offset: int = 3600, role: str = "authenticated") -> str:
    now = int(time.time())
    return jwt.encode({"sub": sub, "role": role, "aud": "authenticated", "iss": f"{SUPABASE_URL}/auth/v1",
                       "exp": now + exp_offset, "iat": now, "email": "doc@example.test"}, secret, algorithm="HS256")
