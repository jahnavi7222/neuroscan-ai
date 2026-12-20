"""End-to-end API flows against an in-memory fake of Supabase REST + Storage."""

import json
import re
import uuid
from urllib.parse import parse_qs, unquote, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from conftest import SUPABASE_URL, make_token

DOCTOR = "00000000-0000-4000-8000-0000000000d1"
PATIENT_ID = "22222222-2222-4222-8222-222222222222"
SCAN_ID = "33333333-3333-4333-8333-333333333333"


class FakeSupabase:
    """Just enough PostgREST/Storage behaviour for the API's calls, with call recording."""

    def __init__(self, mri_png: bytes):
        self.storage = {("mri-scans", f"{PATIENT_ID}/{SCAN_ID}.png"): mri_png}
        self.tables = {
            "mri_scans": [{"id": SCAN_ID, "patient_id": PATIENT_ID, "storage_path": f"{PATIENT_ID}/{SCAN_ID}.png",
                           "status": "uploaded", "created_at": "2026-12-19T10:00:00Z"}],
            "patients": [{"id": PATIENT_ID, "full_name": "Synthetic Patient", "mrn": "PT-000001",
                          "date_of_birth": "1950-04-02", "sex": "F", "mmse_score": 24, "cdr_score": 0.5}],
            "model_versions": [{"id": str(uuid.uuid4()), "name": n, "version": "0.0.1-test"}
                               for n in ("resnet18", "swin_tiny", "ensemble")],
            "predictions": [], "reports": [], "profiles": [{"id": DOCTOR, "full_name": "Asha Rao"}],
            "chat_sessions": [], "chat_messages": [],
        }
        self.care_team = True
        self.calls: list[tuple[str, str]] = []
        self.user_scoped: list[str] = []

    def _filter(self, rows, query):
        out = rows
        for key, vals in query.items():
            if key in ("select", "limit", "order", "on_conflict"):
                continue
            op, _, val = vals[0].partition(".")
            if op == "eq":
                out = [r for r in out if str(r.get(key)) == val]
            elif op == "is" and val == "true":
                out = [r for r in out if r.get(key) is True]
        return out

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = urlparse(str(request.url))
        path, query = unquote(url.path), parse_qs(url.query)
        self.calls.append((request.method, path))
        is_user = request.headers.get("authorization", "") != "Bearer service-key"
        if is_user:
            self.user_scoped.append(path)

        if path.startswith("/storage/v1/object/sign/"):
            return httpx.Response(200, json={"signedURL": "/object/sign/x?token=abc"})
        m = re.match(r"/storage/v1/object/([^/]+)/(.+)", path)
        if m:
            key = (m.group(1), m.group(2))
            if request.method == "POST":
                self.storage[key] = request.content
                return httpx.Response(200, json={"Key": "/".join(key)})
            if key in self.storage:
                return httpx.Response(200, content=self.storage[key], headers={"content-type": "image/png"})
            return httpx.Response(404, json={"message": "not found"})

        if path.startswith("/rest/v1/rpc/"):
            fn = path.rsplit("/", 1)[1]
            if fn == "is_care_team":
                return httpx.Response(200, json=self.care_team)
            if fn == "bump_usage":
                return httpx.Response(200, json=True)
            if fn == "match_kb_chunks":
                return httpx.Response(200, json=[{"title": "What is Alzheimer's disease?", "content": "AD is ...",
                                                  "source_url": "https://www.nia.nih.gov/x",
                                                  "source_name": "NIA", "similarity": 0.8}])
        table = path.removeprefix("/rest/v1/")
        rows = self.tables.setdefault(table, [])
        if request.method == "GET":
            return httpx.Response(200, json=self._filter(rows, query))
        if request.method == "POST":
            body = json.loads(request.content)
            body = body if isinstance(body, list) else [body]
            if len({tuple(sorted(item)) for item in body}) > 1:  # mirror PostgREST bulk-insert rule
                return httpx.Response(400, json={"message": "All object keys must match"})
            conflict = query.get("on_conflict", [None])[0]
            out = []
            for item in body:
                item = {"id": str(uuid.uuid4()), **item}
                if conflict:
                    keys = conflict.split(",")
                    for r in rows:
                        if all(str(r.get(k)) == str(item.get(k)) for k in keys):
                            r.update({k: v for k, v in item.items() if k != "id"})
                            item = r
                            break
                    else:
                        rows.append(item)
                else:
                    rows.append(item)
                out.append(item)
            return httpx.Response(201, json=out)
        if request.method == "PATCH":
            body = json.loads(request.content)
            hit = self._filter(rows, query)
            for r in hit:
                r.update(body)
            return httpx.Response(200, json=hit)
        return httpx.Response(405)


@pytest.fixture()
def fake(mri_png):
    return FakeSupabase(mri_png)


@pytest.fixture()
def client(fake):
    from app.main import app
    from app.supabase import Supabase

    with TestClient(app) as c:
        app.state.sb = Supabase(SUPABASE_URL, "service-key", "anon-key",
                                httpx.Client(transport=httpx.MockTransport(fake.handler)))
        app.state.version_ids = None
        yield c
        app.state.sb = None


def auth():
    return {"Authorization": f"Bearer {make_token(DOCTOR)}"}


def test_analyze_writes_predictions_report_and_images(client, fake):
    r = client.post(f"/v1/scans/{SCAN_ID}/analyze", headers=auth())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "completed" and body["report_id"]
    # Authorisation checks used the caller's JWT (RLS), not the service key.
    assert "/rest/v1/mri_scans" in fake.user_scoped
    assert "/rest/v1/rpc/is_care_team" in fake.user_scoped
    # 3 predictions (2 models + ensemble), 1 draft report, 5 derived images.
    preds = fake.tables["predictions"]
    assert len(preds) == 3 and sum(p["is_ensemble"] for p in preds) == 1
    assert fake.tables["reports"][0]["status"] == "draft"
    assert fake.tables["reports"][0]["analysis"]["stages"]["ensemble"]["predicted_class"]
    derived = [k for k in fake.storage if k[0] == "derived"]
    assert len(derived) == 5
    assert all(k[1].startswith(f"{PATIENT_ID}/{SCAN_ID}/") for k in derived)
    assert fake.tables["mri_scans"][0]["status"] == "completed"

    # Re-analysis upserts rather than duplicating.
    assert client.post(f"/v1/scans/{SCAN_ID}/analyze", headers=auth()).status_code == 200
    assert len(fake.tables["predictions"]) == 3 and len(fake.tables["reports"]) == 1


def test_analyze_forbidden_for_non_care_team(client, fake):
    fake.care_team = False
    r = client.post(f"/v1/scans/{SCAN_ID}/analyze", headers=auth())
    assert r.status_code == 403
    assert not fake.tables["predictions"]


def test_analyze_blocked_after_finalization(client, fake):
    fake.tables["reports"].append({"id": "r1", "scan_id": SCAN_ID, "status": "finalized"})
    assert client.post(f"/v1/scans/{SCAN_ID}/analyze", headers=auth()).status_code == 409


def test_analyze_rejects_non_mri(client, fake, colour_png):
    fake.storage[("mri-scans", f"{PATIENT_ID}/{SCAN_ID}.png")] = colour_png
    r = client.post(f"/v1/scans/{SCAN_ID}/analyze", headers=auth())
    assert r.json()["status"] == "rejected"
    assert fake.tables["mri_scans"][0]["status"] == "rejected"
    assert fake.tables["mri_scans"][0]["rejection_reason"]


def test_report_pdf(client, fake):
    rid = client.post(f"/v1/scans/{SCAN_ID}/analyze", headers=auth()).json()["report_id"]
    fake.tables["reports"][0].update({"status": "finalized", "final_class": "VeryMildDemented",
                                      "doctor_id": DOCTOR, "doctor_agrees": True,
                                      "finalized_at": "2026-12-19T11:00:00Z"})
    for p in fake.tables["predictions"]:
        name = next(m["name"] for m in fake.tables["model_versions"] if m["id"] == p["model_version_id"])
        p["model_versions"] = {"name": name, "version": "0.0.1-test"}
    r = client.post(f"/v1/reports/{rid}/pdf", headers=auth())
    assert r.status_code == 200, r.text
    pdf = fake.storage[("reports", f"{PATIENT_ID}/{SCAN_ID}.pdf")]
    assert pdf.startswith(b"%PDF") and len(pdf) > 5000
    assert r.json()["url"].startswith(SUPABASE_URL)


def test_chat_falls_back_to_kb_and_persists(client, fake, monkeypatch):
    from app import chat

    monkeypatch.setattr(chat, "embed_query", lambda q, m: [0.0] * 384)
    r = client.post("/v1/chat", headers=auth(),
                    json={"message": "What is Alzheimer's? My email is a@b.com and phone 9876543210"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["used_fallback"] is True and body["citations"][0]["source"] == "NIA"
    stored = fake.tables["chat_messages"][0]["content"]
    assert "a@b.com" not in stored and "9876543210" not in stored
    assert body["session_id"] == fake.tables["chat_sessions"][0]["id"]


def test_anonymous_chat_is_not_persisted(client, fake, monkeypatch):
    from app import chat

    monkeypatch.setattr(chat, "embed_query", lambda q, m: [0.0] * 384)
    r = client.post("/v1/chat", json={"message": "How is MRI used?"})
    assert r.status_code == 200
    assert r.json()["session_id"] is None and not fake.tables["chat_messages"]
