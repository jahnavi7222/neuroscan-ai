"""Live end-to-end check against the real Supabase project + a running local API.

Creates two TEMPORARY users (doctor + patient, e-mails e2e-*@neuroscan.test), runs the whole
clinical flow through the real security rules, then deletes everything it created.

  # terminal 1 (from services/api):  ..\\..\\.venv\\Scripts\\python -m uvicorn app.main:app --port 8080
  .venv/Scripts/python scripts/e2e_live.py [--api http://localhost:8080] [--keep]
"""

from __future__ import annotations

import argparse
import hashlib
import io
import secrets
import sys
import uuid
from pathlib import Path

import httpx
import numpy as np
from PIL import Image

try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml"))
from alzmri.synthetic import phantom  # noqa: E402

passed = failed = 0


def check(cond: bool, msg: str) -> None:
    global passed, failed
    print(("  [ok]   " if cond else "  [FAIL] ") + msg)
    passed += cond
    failed += not cond


def env() -> dict[str, str]:
    out = {}
    for line in (ROOT / "services/api/.env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8080")
    ap.add_argument("--keep", action="store_true", help="do not delete the test data")
    args = ap.parse_args()

    e = env()
    url, pub, sec = e["SUPABASE_URL"], e["SUPABASE_PUBLISHABLE_KEY"], e["SUPABASE_SECRET_KEY"]
    h = httpx.Client(timeout=60)
    svc = {"apikey": sec, "Authorization": f"Bearer {sec}"}
    tag = secrets.token_hex(3)
    pw = secrets.token_urlsafe(16)
    doc_email, pat_email = f"e2e-doctor-{tag}@neuroscan.test", f"e2e-patient-{tag}@neuroscan.test"
    created_users: list[str] = []
    patient_id = None

    def admin_create(email: str, name: str) -> str:
        r = h.post(f"{url}/auth/v1/admin/users", headers=svc,
                   json={"email": email, "password": pw, "email_confirm": True, "user_metadata": {"full_name": name}})
        r.raise_for_status()
        created_users.append(r.json()["id"])
        return r.json()["id"]

    def login(email: str) -> str:
        r = h.post(f"{url}/auth/v1/token?grant_type=password", headers={"apikey": pub},
                   json={"email": email, "password": pw})
        r.raise_for_status()
        return r.json()["access_token"]

    def rest(token: str, method: str, path: str, **kw) -> httpx.Response:
        hd = {"apikey": pub, "Authorization": f"Bearer {token}", "Prefer": "return=representation"}
        return h.request(method, f"{url}/rest/v1/{path}", headers=hd, **kw)

    try:
        print("1. Accounts")
        api_health = h.get(f"{args.api}/health").json()
        check(api_health.get("database") is True, f"local API is connected to the database ({api_health})")
        doc_id = admin_create(doc_email, "E2E Test Doctor")
        r = h.get(f"{url}/rest/v1/profiles?id=eq.{doc_id}&select=role", headers=svc)
        check(r.json()[0]["role"] == "patient", "sign-up trigger created a profile with role=patient")
        h.patch(f"{url}/rest/v1/profiles?id=eq.{doc_id}", headers=svc, json={"role": "doctor"}).raise_for_status()
        h.post(f"{url}/rest/v1/doctors", headers=svc, json={"profile_id": doc_id}).raise_for_status()
        doc = login(doc_email)
        check(True, "doctor can sign in")

        print("2. Doctor creates patient and uploads an MRI")
        r = rest(doc, "POST", "patients", json={"full_name": "E2E Synthetic Patient", "invite_email": pat_email,
                                                 "created_by": doc_id, "mmse_score": 25, "cdr_score": 0.5})
        check(r.status_code == 201, f"patient created (HTTP {r.status_code}) {r.text[:150] if r.status_code != 201 else ''}")
        patient_id = r.json()[0]["id"]
        check(r.json()[0]["mrn"].startswith("PT-"), f"MRN generated: {r.json()[0]['mrn']}")

        buf = io.BytesIO()
        Image.fromarray(phantom(1, np.random.default_rng(11), np.zeros(2))).save(buf, format="PNG")
        png = buf.getvalue()
        scan_id = str(uuid.uuid4())
        path = f"{patient_id}/{scan_id}.png"
        r = h.post(f"{url}/storage/v1/object/mri-scans/{path}", content=png,
                   headers={"apikey": pub, "Authorization": f"Bearer {doc}", "Content-Type": "image/png"})
        check(r.status_code == 200, f"doctor uploaded the image to private storage (HTTP {r.status_code}) {r.text[:150] if r.status_code != 200 else ''}")
        r = rest(doc, "POST", "mri_scans", json={"id": scan_id, "patient_id": patient_id, "uploaded_by": doc_id,
                                                  "storage_path": path, "original_filename": "e2e.png",
                                                  "file_size_bytes": len(png), "sha256": hashlib.sha256(png).hexdigest()})
        check(r.status_code == 201, f"scan row created (HTTP {r.status_code}) {r.text[:150] if r.status_code != 201 else ''}")

        print("3. Analysis through the API (both models, ensemble, Grad-CAM)")
        r = h.post(f"{args.api}/v1/scans/{scan_id}/analyze", headers={"Authorization": f"Bearer {doc}"}, timeout=120)
        check(r.status_code == 200, f"analyze (HTTP {r.status_code}) {r.text[:200] if r.status_code != 200 else ''}")
        res = r.json()
        report_id = res.get("report_id")
        if r.status_code == 200:
            ens = res["stages"]["ensemble"]
            check(True, f"ensemble = {ens['predicted_class']} ({ens['confidence']:.1%}), total {res['total_ms']} ms")
        r = rest(doc, "GET", f"predictions?scan_id=eq.{scan_id}&select=is_ensemble")
        check(len(r.json()) == 3, f"3 predictions stored ({len(r.json())})")
        r = h.post(f"{url}/storage/v1/object/list/derived", headers=svc, json={"prefix": f"{patient_id}/{scan_id}/"})
        check(len(r.json()) == 5, f"5 derived images stored ({len(r.json())})")

        print("4. Patient signs up -> record linked -> cannot see the draft")
        pat_id = admin_create(pat_email, "E2E Patient")
        pat = login(pat_email)
        r = rest(pat, "GET", "patients?select=id")
        check([p["id"] for p in r.json()] == [patient_id], "patient record linked by invite e-mail")
        check(rest(pat, "GET", "reports?select=id").json() == [], "draft report is hidden from the patient")
        check(rest(pat, "GET", "predictions?select=id").json() == [], "AI predictions hidden before finalization")
        r = rest(pat, "PATCH", f"profiles?id=eq.{pat_id}", json={"role": "admin"})
        check(r.status_code >= 400, f"patient cannot make themself admin (HTTP {r.status_code})")

        print("5. Doctor finalizes; patient sees the report and PDF")
        r = rest(doc, "PATCH", f"reports?id=eq.{report_id}",
                 json={"status": "finalized", "final_class": res["stages"]["ensemble"]["predicted_class"],
                       "doctor_agrees": True, "doctor_id": doc_id, "doctor_findings": "E2E test — synthetic image."})
        check(r.status_code == 200 and r.json() and r.json()[0]["status"] == "finalized", f"report finalized (HTTP {r.status_code})")
        check(len(rest(pat, "GET", "reports?select=id").json()) == 1, "patient now sees the finalized report")
        r = h.post(f"{args.api}/v1/reports/{report_id}/pdf", headers={"Authorization": f"Bearer {pat}"}, timeout=120)
        check(r.status_code == 200, f"patient generated the PDF (HTTP {r.status_code}) {r.text[:150] if r.status_code != 200 else ''}")
        if r.status_code == 200:
            pdf = h.get(r.json()["url"])
            check(pdf.content.startswith(b"%PDF"), f"PDF downloadable via signed link ({len(pdf.content) // 1024} KB)")
        r = rest(doc, "PATCH", f"reports?id=eq.{report_id}", json={"doctor_findings": "changed"})
        check(r.status_code >= 400, f"finalized report is locked (HTTP {r.status_code})")

        print("6. Chat endpoint")
        r = h.post(f"{args.api}/v1/chat", headers={"Authorization": f"Bearer {pat}"},
                   json={"message": "What does my report mean?", "report_id": report_id}, timeout=120)
        check(r.status_code == 200, f"chat responds (HTTP {r.status_code}, provider {r.json().get('provider') if r.status_code == 200 else r.text[:120]})")
    finally:
        if args.keep:
            print("\n--keep: test data left in place")
        else:
            print("\nCleanup")
            if patient_id:
                for bucket, prefix in (("mri-scans", f"{patient_id}/"), ("derived", None), ("reports", f"{patient_id}/")):
                    names = []
                    if bucket == "derived":
                        for sub in h.post(f"{url}/storage/v1/object/list/derived", headers=svc,
                                          json={"prefix": f"{patient_id}/"}).json():
                            names += [f"{patient_id}/{sub['name']}/{o['name']}" for o in h.post(
                                f"{url}/storage/v1/object/list/derived", headers=svc,
                                json={"prefix": f"{patient_id}/{sub['name']}/"}).json()]
                    else:
                        names = [prefix + o["name"] for o in h.post(f"{url}/storage/v1/object/list/{bucket}",
                                                                    headers=svc, json={"prefix": prefix}).json()]
                    if names:
                        h.request("DELETE", f"{url}/storage/v1/object/{bucket}", headers=svc, json={"prefixes": names})
                h.delete(f"{url}/rest/v1/patients?id=eq.{patient_id}", headers=svc)
            for uid in created_users:
                h.delete(f"{url}/auth/v1/admin/users/{uid}", headers=svc)
            h.delete(f"{url}/rest/v1/usage_counters?subject=in.({','.join(created_users) or 'none'})", headers=svc)
            print(f"  removed {len(created_users)} test users and their patient/scan/report data")
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
