"""PDF report generation (reportlab)."""

from __future__ import annotations

import io
from datetime import date, datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from alzmri.constants import CLASS_DISPLAY, CLASSES

DISCLAIMER = (
    "NeuroScan AI is an academic research and educational tool (CVR College of Engineering, B.Tech AI&DS "
    "Major Project). It is not a medical device and does not provide a diagnosis. Predictions come from "
    "models trained on OASIS-derived research data and may be wrong. Grad-CAM heatmaps show regions that "
    "influenced the model, not anatomical findings. Clinical decisions must be made by qualified professionals."
)

BRAND = colors.HexColor("#3b4cca")


def _age(dob: str | None) -> str:
    if not dob:
        return "—"
    d = date.fromisoformat(dob[:10])
    today = date.today()
    return str(today.year - d.year - ((today.month, today.day) < (d.month, d.day)))


def _fmt_dt(v: str | None) -> str:
    if not v:
        return "—"
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")).strftime("%d %b %Y, %H:%M UTC")
    except ValueError:
        return v


def _img(data: bytes | None, size_mm: float) -> Image | Paragraph:
    if not data:
        return Paragraph("(image unavailable)", getSampleStyleSheet()["Normal"])
    return Image(io.BytesIO(data), width=size_mm * mm, height=size_mm * mm)


def build_report_pdf(ctx: dict, images: dict[str, bytes]) -> bytes:
    """ctx keys: patient, scan, report, predictions {resnet18, swin_tiny, ensemble}, doctor_name, model_version."""
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], textColor=BRAND, fontSize=18, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=BRAND, fontSize=12, spaceBefore=8, spaceAfter=4)
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9.5, leading=13)
    small = ParagraphStyle("small", parent=styles["Normal"], fontSize=7.5, leading=10, textColor=colors.grey)

    p, s, r, preds = ctx["patient"], ctx["scan"], ctx["report"], ctx["predictions"]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=14 * mm, bottomMargin=14 * mm,
                            title=f"NeuroScan AI report {p.get('mrn', '')}", author="NeuroScan AI")
    grid = TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d0d4e4")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef0fb")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ])
    story = [
        Paragraph("NeuroScan AI — Brain MRI Analysis Report", h1),
        Paragraph("Alzheimer's disease stage prediction · Research use only · Not a diagnosis", small),
        Spacer(1, 6),
    ]

    info = [
        ["Patient", p.get("full_name", "—"), "MRN", p.get("mrn", "—")],
        ["Age / Sex", f"{_age(p.get('date_of_birth'))} / {p.get('sex') or '—'}",
         "MMSE / CDR", f"{p.get('mmse_score') if p.get('mmse_score') is not None else '—'} / "
                       f"{p.get('cdr_score') if p.get('cdr_score') is not None else '—'}"],
        ["Scan ID", s["id"][:8] + "…", "Uploaded", _fmt_dt(s.get("created_at"))],
        ["Report status", r.get("status", "draft").replace("_", " ").title(), "Model version",
         ctx.get("model_version", "—")],
    ]
    t = Table(info, colWidths=[28 * mm, 60 * mm, 28 * mm, 62 * mm])
    t.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.grey),
        ("TEXTCOLOR", (2, 0), (2, -1), colors.grey),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story += [t, Paragraph("Images", h2)]

    cells = [_img(images.get("preprocessed"), 40), _img(images.get("overlay_ensemble"), 40),
             _img(images.get("overlay_resnet18"), 40), _img(images.get("overlay_swin_tiny"), 40)]
    captions = ["Preprocessed slice", "Ensemble Grad-CAM", "ResNet18 Grad-CAM", "Swin-Tiny Grad-CAM"]
    it = Table([cells, [Paragraph(c, small) for c in captions]], colWidths=[44 * mm] * 4)
    it.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    story += [it, Paragraph("Model predictions (calibrated probabilities)", h2)]

    header = ["Class"] + ["ResNet18", "Swin-Tiny", "Ensemble"]
    rows = [header]
    for c in CLASSES:
        rows.append([CLASS_DISPLAY[c]] + [
            f"{float(preds[m]['probabilities'].get(c, 0)) * 100:.1f}%" if m in preds else "—"
            for m in ("resnet18", "swin_tiny", "ensemble")
        ])
    pt = Table(rows, colWidths=[52 * mm, 42 * mm, 42 * mm, 42 * mm])
    pt.setStyle(grid)
    ens_cls = preds.get("ensemble", {}).get("predicted_class")
    if ens_cls in CLASSES:
        row = 1 + CLASSES.index(ens_cls)
        pt.setStyle(TableStyle([("BACKGROUND", (0, row), (-1, row), colors.HexColor("#fff4d6")),
                                ("FONTNAME", (0, row), (-1, row), "Helvetica-Bold")]))
    story += [pt, Paragraph("AI summary", h2), Paragraph(r.get("ai_summary") or "—", body)]

    story.append(Paragraph("Clinician review", h2))
    final = r.get("final_class")
    review = [
        ["Final classification", CLASS_DISPLAY.get(final, "Pending review") if final else "Pending review"],
        ["Agrees with AI", {True: "Yes", False: "No", None: "—"}[r.get("doctor_agrees")]],
        ["Findings", Paragraph(r.get("doctor_findings") or "—", body)],
        ["Recommendation", Paragraph(r.get("recommendation") or "—", body)],
        ["Reviewed by", ctx.get("doctor_name") or "—"],
        ["Finalized", _fmt_dt(r.get("finalized_at"))],
    ]
    rt = Table(review, colWidths=[40 * mm, 138 * mm])
    rt.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("TEXTCOLOR", (0, 0), (0, -1), colors.grey),
                            ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.HexColor("#e3e6f0"))]))
    story += [rt, Spacer(1, 10), Paragraph(DISCLAIMER, small),
              Paragraph(f"Generated {datetime.utcnow().strftime('%d %b %Y %H:%M UTC')} by NeuroScan AI.", small)]
    doc.build(story)
    return buf.getvalue()
