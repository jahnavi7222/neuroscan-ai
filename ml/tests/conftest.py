import io

import cv2
import numpy as np
import pytest
from PIL import Image

from alzmri.constants import CLASSES
from alzmri.synthetic import phantom


def png_bytes(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="session")
def phantoms() -> dict[str, np.ndarray]:
    rng = np.random.default_rng(0)
    return {c: phantom(i, rng, np.zeros(2)) for i, c in enumerate(CLASSES)}


@pytest.fixture(scope="session")
def phantom_png(phantoms) -> bytes:
    return png_bytes(phantoms["MildDemented"])


@pytest.fixture(scope="session")
def colour_photo_png() -> bytes:
    rng = np.random.default_rng(1)
    img = rng.integers(0, 255, (240, 320, 3), dtype=np.uint8)
    img = cv2.GaussianBlur(img, (0, 0), 6)
    img[..., 0] = np.clip(img[..., 0].astype(int) + 90, 0, 255)  # strong red cast
    return png_bytes(img)


@pytest.fixture(scope="session")
def document_png() -> bytes:
    img = np.full((300, 220), 250, np.uint8)
    for y in range(20, 280, 14):
        cv2.line(img, (15, y), (200, y), 30, 2)
    return png_bytes(img)
