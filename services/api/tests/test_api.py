"""API tests without a database (demo endpoint, input validation, auth)."""

import pytest
from fastapi.testclient import TestClient

from alzmri.constants import CLASSES


@pytest.fixture(scope="module")
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_health_and_models(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["model_version"] == "0.0.1-test"
    assert r.json()["database"] is False
    m = client.get("/v1/models").json()
    assert m["classes"] == list(CLASSES)
    assert abs(sum(m["ensemble_weights"].values()) - 1) < 1e-6


def test_demo_predict_full_payload(client, mri_png):
    r = client.post("/v1/demo/predict", files={"file": ("slice.png", mri_png, "image/png")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "completed"
    ens = body["stages"]["ensemble"]
    assert ens["predicted_class"] in CLASSES
    assert abs(sum(ens["probabilities"].values()) - 1) < 1e-3
    assert 0 < ens["confidence"] <= 1
    assert set(body["stages"]["models"]) == {"resnet18", "swin_tiny"}
    # Temperature scaling is applied: calibrated differs from raw softmax.
    rn = body["stages"]["models"]["resnet18"]
    assert rn["temperature"] == 1.5
    assert rn["probabilities"] != rn["raw_probabilities"]
    for k in ("preprocessed", "cam_resnet18", "cam_swin_tiny", "cam_ensemble", "overlay_ensemble"):
        assert body["images"][k].startswith("data:image/png;base64,")
    assert "not a diagnosis" in body["summary"]


def test_demo_rejects_non_mri(client, colour_png):
    r = client.post("/v1/demo/predict", files={"file": ("photo.png", colour_png, "image/png")})
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"
    assert r.json()["reasons"]


def test_demo_rejects_non_image(client):
    r = client.post("/v1/demo/predict", files={"file": ("x.pdf", b"%PDF-1.4 hello", "application/pdf")})
    assert r.status_code == 415


def test_demo_rejects_oversized(client):
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (10 * 1024 * 1024 + 10)
    r = client.post("/v1/demo/predict", files={"file": ("big.png", big, "image/png")})
    assert r.status_code == 413


def test_protected_routes_require_auth(client):
    sid = "11111111-1111-4111-8111-111111111111"
    assert client.post(f"/v1/scans/{sid}/analyze").status_code == 401
    assert client.post(f"/v1/reports/{sid}/pdf").status_code == 401


def test_invalid_tokens_rejected(client):
    from conftest import make_token

    sid = "11111111-1111-4111-8111-111111111111"
    for token in (make_token("u", secret="wrong-secret-wrong-secret-wrong-secret!!"),
                  make_token("u", exp_offset=-10),
                  make_token("u", role="anon"),
                  "not-a-jwt"):
        r = client.post(f"/v1/scans/{sid}/analyze", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401, (token, r.text)


def test_valid_token_without_database_is_503(client):
    from conftest import make_token

    sid = "11111111-1111-4111-8111-111111111111"
    r = client.post(f"/v1/scans/{sid}/analyze", headers={"Authorization": f"Bearer {make_token('u')}"})
    assert r.status_code == 503


def test_cors_preflight(client):
    r = client.options("/v1/demo/predict", headers={"Origin": "http://localhost:3000",
                                                     "Access-Control-Request-Method": "POST"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"
    r = client.options("/v1/demo/predict", headers={"Origin": "https://evil.example",
                                                     "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers
