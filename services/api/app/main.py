"""NeuroScan AI inference API (FastAPI)."""

from __future__ import annotations

import base64
import hashlib
import io
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import UUID

import httpx
import numpy as np
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from PIL import Image
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded

from app import chat as chatbot
from app.auth import User, client_ip, current_user, optional_user
from app.config import Settings, get_settings
from app.inference import Analyzer, ModelBundle, png
from app.reports import build_report_pdf
from app.supabase import Supabase, SupabaseError

log = logging.getLogger("neuroscan")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

MAX_UPLOAD = 10 * 1024 * 1024
DERIVED_KEYS = ("preprocessed", "cam_resnet18", "cam_swin_tiny", "cam_ensemble", "overlay_ensemble")

limiter = Limiter(key_func=client_ip)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.bundle = ModelBundle(settings.model_dir)
    app.state.analyzer = Analyzer(app.state.bundle, settings.low_confidence)
    app.state.http = httpx.Client(timeout=30)
    app.state.sb = (
        Supabase(settings.supabase_url, settings.supabase_service_key, settings.supabase_anon_key, app.state.http)
        if settings.supabase_configured else None
    )
    app.state.version_ids = None
    log.info("models loaded: version=%s weights=%s", app.state.bundle.version, app.state.bundle.weights)
    yield
    app.state.http.close()


app = FastAPI(
    title="NeuroScan AI API",
    version="1.0.0",
    description="Alzheimer's disease stage prediction from brain MRI (research use only — not a diagnosis).",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().origins,
    allow_methods=["GET", "POST"],
    allow_headers=["authorization", "content-type"],
    max_age=3600,
)


@app.exception_handler(RateLimitExceeded)
def _rate_limited(_: Request, exc: RateLimitExceeded):
    return JSONResponse({"detail": f"rate limit exceeded: {exc.detail}"}, status_code=429)


@app.exception_handler(SupabaseError)
def _sb_error(_: Request, exc: SupabaseError):
    log.warning("supabase error: %s", exc)
    code = exc.status if exc.status in (401, 403, 404, 409) else 502
    return JSONResponse({"detail": str(exc)}, status_code=code)


# ------------------------------------------------------------------ helpers
def sb_required(request: Request) -> Supabase:
    sb = request.app.state.sb
    if sb is None:
        raise HTTPException(503, "database not configured")
    return sb


def ip_subject(request: Request) -> str:
    return "ip:" + hashlib.sha256(client_ip(request).encode()).hexdigest()[:24]


def within_cap(sb: Supabase | None, subject: str, kind: str, cap: int) -> bool:
    if sb is None:
        return True
    try:
        return bool(sb.rpc("bump_usage", {"p_subject": subject, "p_kind": kind, "p_cap": cap}))
    except SupabaseError:
        log.exception("usage counter failed; allowing request")
        return True


async def read_upload(file: UploadFile) -> bytes:
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "file larger than 10 MB")
    if not (data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff")):
        raise HTTPException(415, "only PNG or JPEG images are accepted")
    return data


def data_url(b: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(b).decode()


def public_result(res: dict) -> dict:
    return {k: v for k, v in res.items() if k != "images"}


def model_version_ids(request: Request, sb: Supabase) -> dict[str, str]:
    if request.app.state.version_ids:
        return request.app.state.version_ids
    version = request.app.state.bundle.version
    rows = sb.select("model_versions", f"version=eq.{version}&select=id,name")
    ids = {r["name"]: r["id"] for r in rows}
    if not {"resnet18", "swin_tiny", "ensemble"} <= ids.keys():
        log.warning("bundle version %s not registered in model_versions; using active versions", version)
        ids = {r["name"]: r["id"] for r in sb.select("model_versions", "is_active=is.true&select=id,name")}
    if not {"resnet18", "swin_tiny", "ensemble"} <= ids.keys():
        raise HTTPException(500, "model_versions table has no usable rows; run supabase/seed.sql")
    request.app.state.version_ids = ids
    return ids


def compose_overlay(base_png: bytes, cam_rgba_png: bytes, strength: float = 0.6) -> bytes:
    base = np.asarray(Image.open(io.BytesIO(base_png)).convert("RGB"), dtype=np.float32)
    cam = np.asarray(Image.open(io.BytesIO(cam_rgba_png)).convert("RGBA"), dtype=np.float32)
    a = (cam[..., 3:4] / 255.0) * strength
    out = base * (1 - a) + cam[..., :3] * a
    return png(out.clip(0, 255).astype(np.uint8))


# -------------------------------------------------------------------- routes
@app.get("/health")
def health(request: Request):
    return {"status": "ok", "model_version": request.app.state.bundle.version,
            "database": request.app.state.sb is not None, "time": datetime.now(timezone.utc).isoformat()}


@app.get("/v1/models")
def models(request: Request):
    return request.app.state.bundle.info()


@app.post("/v1/demo/predict")
@limiter.limit("10/minute")
async def demo_predict(request: Request, file: UploadFile = File(...), settings: Settings = Depends(get_settings)):
    """Public demo: analyse an uploaded slice without storing anything."""
    if not within_cap(request.app.state.sb, ip_subject(request), "demo_predict", settings.demo_daily_cap_per_ip):
        raise HTTPException(429, "daily demo limit reached for this network; please try again tomorrow")
    data = await read_upload(file)
    analyzer: Analyzer = request.app.state.analyzer
    rgb, gate = analyzer.gate(data)
    if not gate.ok:
        return {"status": "rejected", "reasons": gate.reasons, "gate": gate.stats}
    res = analyzer.run(rgb)
    out = public_result(res)
    out["status"] = "completed"
    out["gate"] = gate.stats
    out["images"] = {k: data_url(v) for k, v in res["images"].items() if k != "original"}
    return out


@app.post("/v1/scans/{scan_id}/analyze")
@limiter.limit("20/minute")
def analyze_scan(request: Request, scan_id: UUID, user: User = Depends(current_user),
                 settings: Settings = Depends(get_settings)):
    sb = sb_required(request)
    sid = str(scan_id)
    scan = sb.select_one("mri_scans", f"id=eq.{sid}&select=*", user.token)  # RLS: must be visible to caller
    if not scan:
        raise HTTPException(404, "scan not found")
    if not sb.rpc("is_care_team", {"p_patient_id": scan["patient_id"]}, user.token):
        raise HTTPException(403, "only the patient's doctors can run an analysis")
    existing = sb.select_one("reports", f"scan_id=eq.{sid}&select=id,status")
    if existing and existing["status"] == "finalized":
        raise HTTPException(409, "report already finalized; upload a new scan to re-analyse")
    if not within_cap(sb, user.id, "analyze", settings.analyze_daily_cap_per_user):
        raise HTTPException(429, "daily analysis limit reached")

    sb.update("mri_scans", f"id=eq.{sid}", {"status": "processing", "rejection_reason": None})
    try:
        data = sb.download("mri-scans", scan["storage_path"])
        analyzer: Analyzer = request.app.state.analyzer
        rgb, gate = analyzer.gate(data)
        if not gate.ok:
            sb.update("mri_scans", f"id=eq.{sid}", {
                "status": "rejected", "rejection_reason": "; ".join(gate.reasons),
                "processed_at": datetime.now(timezone.utc).isoformat()})
            return {"scan_id": sid, "status": "rejected", "reasons": gate.reasons, "gate": gate.stats}

        res = analyzer.run(rgb)
        base = f"{scan['patient_id']}/{sid}"
        paths = {}
        for key in DERIVED_KEYS:
            paths[key] = f"{base}/{key}.png"
            sb.upload("derived", paths[key], res["images"][key], "image/png")

        ids = model_version_ids(request, sb)
        models_out = res["stages"]["models"]
        rows = [
            {"scan_id": sid, "model_version_id": ids[name], "predicted_class": m["predicted_class"],
             "confidence": m["confidence"], "probabilities": m["probabilities"],
             "cam_path": paths[f"cam_{name}"], "inference_ms": int(m["inference_ms"]), "is_ensemble": False}
            for name, m in models_out.items()
        ]
        ens = res["stages"]["ensemble"]
        rows.append({"scan_id": sid, "model_version_id": ids["ensemble"], "predicted_class": ens["predicted_class"],
                     "confidence": ens["confidence"], "probabilities": ens["probabilities"],
                     "cam_path": paths["cam_ensemble"], "inference_ms": int(res["total_ms"]), "is_ensemble": True})
        inserted = sb.insert("predictions", rows, upsert_on="scan_id,model_version_id")
        ens_row = next(r for r in inserted if r["is_ensemble"])
        analysis = {**public_result(res), "gate": gate.stats}
        report = sb.insert("reports", {"scan_id": sid, "ensemble_prediction_id": ens_row["id"],
                                       "ai_summary": res["summary"], "analysis": analysis, "status": "draft"},
                           upsert_on="scan_id")[0]
        h, w = rgb.shape[:2]
        sb.update("mri_scans", f"id=eq.{sid}", {
            "status": "completed", "preprocessed_path": paths["preprocessed"], "width": w, "height": h,
            "processed_at": datetime.now(timezone.utc).isoformat()})
    except HTTPException:
        raise
    except Exception as e:
        log.exception("analysis failed for scan %s", sid)
        sb.update("mri_scans", f"id=eq.{sid}", {"status": "failed", "rejection_reason": str(e)[:300]})
        raise HTTPException(500, "analysis failed") from e

    out = public_result(res)
    out.update({"scan_id": sid, "status": "completed", "report_id": report["id"], "paths": paths,
                "gate": gate.stats})
    return out


@app.post("/v1/reports/{report_id}/pdf")
@limiter.limit("20/minute")
def report_pdf(request: Request, report_id: UUID, user: User = Depends(current_user)):
    sb = sb_required(request)
    rid = str(report_id)
    report = sb.select_one("reports", f"id=eq.{rid}&select=*", user.token)  # RLS (patients: finalized only)
    if not report:
        raise HTTPException(404, "report not found")
    scan = sb.select_one("mri_scans", f"id=eq.{report['scan_id']}&select=*", user.token)
    patient = sb.select_one("patients", f"id=eq.{scan['patient_id']}&select=*", user.token) if scan else None
    if not scan or not patient:
        raise HTTPException(404, "scan or patient not found")

    preds = sb.select("predictions", f"scan_id=eq.{scan['id']}&select=*,model_versions(name,version)")
    by_name = {p["model_versions"]["name"]: p for p in preds if p.get("model_versions")}
    images: dict[str, bytes] = {}
    base = f"{patient['id']}/{scan['id']}"
    try:
        images["preprocessed"] = sb.download("derived", f"{base}/preprocessed.png")
        images["overlay_ensemble"] = sb.download("derived", f"{base}/overlay_ensemble.png")
        for name in ("resnet18", "swin_tiny"):
            images[f"overlay_{name}"] = compose_overlay(images["preprocessed"],
                                                        sb.download("derived", f"{base}/cam_{name}.png"))
    except SupabaseError:
        log.warning("derived images missing for scan %s", scan["id"])
    doctor = sb.select_one("profiles", f"id=eq.{report['doctor_id']}&select=full_name") \
        if report.get("doctor_id") else None
    ctx = {
        "patient": patient, "scan": scan, "report": report, "predictions": by_name,
        "doctor_name": f"Dr. {doctor['full_name']}" if doctor and doctor.get("full_name") else None,
        "model_version": (by_name.get("ensemble") or {}).get("model_versions", {}).get("version", "—"),
    }
    pdf = build_report_pdf(ctx, images)
    path = f"{patient['id']}/{scan['id']}.pdf"
    sb.upload("reports", path, pdf, "application/pdf")
    sb.update("reports", f"id=eq.{rid}", {"pdf_path": path})
    return {"report_id": rid, "pdf_path": path, "url": sb.signed_url("reports", path, 300), "expires_in": 300}


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: UUID | None = None
    report_id: UUID | None = None


@app.post("/v1/chat")
@limiter.limit("20/minute")
def chat(request: Request, body: ChatRequest, user: User | None = Depends(optional_user),
         settings: Settings = Depends(get_settings)):
    sb = sb_required(request)
    subject = user.id if user else ip_subject(request)
    llm_allowed = within_cap(sb, subject, "chat", settings.chat_daily_cap_per_user) and \
        within_cap(sb, "global", "chat", settings.chat_daily_cap_global)

    history: list[dict] = []
    session_id = str(body.session_id) if body.session_id else None
    if user and session_id:
        history = sb.select("chat_messages", f"session_id=eq.{session_id}&select=role,content"
                                             f"&order=created_at.desc&limit=6", user.token)[::-1]
    report = None
    if user and body.report_id:
        report = sb.select_one("reports", f"id=eq.{body.report_id}&select=final_class,recommendation,"
                                          f"predictions!reports_ensemble_prediction_id_fkey(predicted_class,confidence)",
                               user.token)
        if report:
            report["prediction"] = report.pop("predictions", None)

    def retrieve(q: str) -> list[dict]:
        emb = chatbot.embed_query(q, settings.embed_model)
        return sb.rpc("match_kb_chunks", {"query_embedding": emb, "match_count": 4, "min_similarity": 0.3}) or []

    result = chatbot.answer(body.message, retrieve, settings, request.app.state.http, history, report, llm_allowed)

    if user:
        if not session_id:
            title = chatbot.scrub_pii(body.message)[:60]
            session_id = sb.insert("chat_sessions", {"user_id": user.id, "title": title,
                                                     "context_report_id": str(body.report_id) if body.report_id
                                                     else None})[0]["id"]
        sb.insert("chat_messages", [
            # PostgREST bulk inserts require identical keys in every row.
            {"session_id": session_id, "role": "user", "content": chatbot.scrub_pii(body.message),
             "citations": [], "llm_provider": None, "latency_ms": None},
            {"session_id": session_id, "role": "assistant", "content": result.answer,
             "citations": result.citations, "llm_provider": result.provider, "latency_ms": result.latency_ms},
        ])
    return {"answer": result.answer, "citations": result.citations, "provider": result.provider,
            "used_fallback": result.used_fallback, "session_id": session_id, "latency_ms": result.latency_ms}
