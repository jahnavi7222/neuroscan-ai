"""Retrieval-augmented chatbot with safety rules and a no-LLM fallback."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from functools import lru_cache

import httpx

from alzmri.constants import CLASS_DISPLAY
from app.config import Settings

SYSTEM_PROMPT = """You are NeuroScan Assistant, the educational chatbot of NeuroScan AI — an academic \
research project that classifies brain MRI slices into four Alzheimer's stages (Non-Demented, Very Mild, \
Mild, Moderate Dementia) with ResNet18 + Swin-Tiny models and Grad-CAM explanations.

Rules:
1. Answer ONLY from the numbered CONTEXT passages. Cite them like [1], [2]. If the context does not cover \
the question, say you don't know and suggest asking a doctor.
2. You are not a doctor. Never diagnose, never say whether the user has Alzheimer's, never interpret \
symptoms as a diagnosis, never recommend, start, stop or dose medication. For such requests, explain you \
cannot help with that and recommend a neurologist or physician.
3. When discussing the user's report, stress that AI output is a research prediction that a clinician \
must confirm.
4. If the user mentions self-harm, an emergency, or sudden severe symptoms (stroke signs, confusion with \
fever, fall with head injury), tell them to contact emergency services immediately (India: 112).
5. Be warm, clear and concise (under 180 words). Use simple language suitable for patients and caregivers."""

FALLBACK_INTRO = "I can't reach the language model right now, so here is what my knowledge base says:"

_PII_PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (re.compile(r"\bPT-\d{6}\b", re.I), "[mrn]"),
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "[id]"),
    (re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b"), "[id-number]"),           # Aadhaar-like
    (re.compile(r"(?<!\d)(?:\+?\d[\d\s-]{8,}\d)(?!\d)"), "[phone]"),
    # Only the lead-in phrase is case-insensitive; the name itself must be Capitalised.
    (re.compile(r"\b((?i:my name is|i am|i'm|this is|patient name is))\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})"),
     r"\1 [name]"),
]


def scrub_pii(text: str) -> str:
    for pat, repl in _PII_PATTERNS:
        text = pat.sub(repl, text)
    return text


@dataclass
class ChatResult:
    answer: str
    citations: list[dict]
    provider: str
    latency_ms: int
    used_fallback: bool = False
    context_chunks: list[dict] = field(default_factory=list)


@lru_cache(maxsize=1)
def _embedder(model_name: str):
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=model_name)


def embed_query(text: str, model_name: str) -> list[float]:
    vec = next(iter(_embedder(model_name).query_embed([text])))
    return [round(float(x), 6) for x in vec]


def embed_passages(texts: list[str], model_name: str) -> list[list[float]]:
    return [[round(float(x), 6) for x in v] for v in _embedder(model_name).passage_embed(texts)]


def report_context(report: dict | None) -> str:
    if not report:
        return ""
    lines = ["The user is asking about their own MRI analysis report:"]
    pred = report.get("prediction") or {}
    if pred:
        lines.append(f"- AI ensemble prediction: {CLASS_DISPLAY.get(pred.get('predicted_class'), '?')} "
                     f"({float(pred.get('confidence', 0)) * 100:.0f}% calibrated confidence)")
    if report.get("final_class"):
        lines.append(f"- Doctor's final classification: {CLASS_DISPLAY.get(report['final_class'])}")
    if report.get("recommendation"):
        lines.append(f"- Doctor's recommendation: {scrub_pii(report['recommendation'])[:400]}")
    return "\n".join(lines)


def build_messages(question: str, chunks: list[dict], history: list[dict], report_ctx: str) -> list[dict]:
    ctx = "\n\n".join(f"[{i + 1}] {c['title']}: {c['content']}" for i, c in enumerate(chunks)) or "(no passages)"
    system = SYSTEM_PROMPT + f"\n\nCONTEXT:\n{ctx}"
    if report_ctx:
        system += f"\n\n{report_ctx}"
    msgs = [{"role": "system", "content": system}]
    for h in history[-6:]:
        if h.get("role") in ("user", "assistant"):
            msgs.append({"role": h["role"], "content": scrub_pii(h["content"])[:1500]})
    msgs.append({"role": "user", "content": question})
    return msgs


def call_llm(messages: list[dict], settings: Settings, http: httpx.Client) -> tuple[str, str]:
    provider = settings.llm_provider.lower()
    if provider == "groq" and settings.groq_api_key:
        r = http.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.groq_api_key}"},
            json={"model": settings.groq_model, "messages": messages, "temperature": 0.2, "max_tokens": 600},
            timeout=30,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip(), f"groq:{settings.groq_model}"
    if provider == "gemini" and settings.gemini_api_key:
        system = messages[0]["content"]
        contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                    for m in messages[1:]]
        r = http.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent",
            headers={"x-goog-api-key": settings.gemini_api_key},
            json={"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                  "generationConfig": {"temperature": 0.2, "maxOutputTokens": 600}},
            timeout=30,
        )
        r.raise_for_status()
        parts = r.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts).strip(), f"gemini:{settings.gemini_model}"
    raise RuntimeError("no LLM provider configured")


def fallback_answer(chunks: list[dict]) -> str:
    if not chunks:
        return ("I don't have information about that in my knowledge base. For medical questions, please "
                "consult a neurologist or physician.")
    parts = [FALLBACK_INTRO]
    for i, c in enumerate(chunks[:2]):
        text = c["content"].strip()
        parts.append(f"[{i + 1}] {text[:600]}{'…' if len(text) > 600 else ''}")
    parts.append("This is general educational information, not medical advice.")
    return "\n\n".join(parts)


def answer(question: str, retrieve, settings: Settings, http: httpx.Client, history: list[dict] | None = None,
           report: dict | None = None, llm_allowed: bool = True) -> ChatResult:
    """`retrieve(text) -> list[chunk]` is injected so tests can avoid the embedder/database."""
    t0 = time.perf_counter()
    clean = scrub_pii(question.strip())[:2000]
    chunks = retrieve(clean)
    citations = [{"n": i + 1, "title": c["title"], "url": c["source_url"], "source": c["source_name"]}
                 for i, c in enumerate(chunks)]
    provider, used_fallback = "kb-only", True
    text = None
    if llm_allowed:
        try:
            text, provider = call_llm(build_messages(clean, chunks, history or [], report_context(report)),
                                      settings, http)
            used_fallback = False
        except Exception:
            text = None
    if not text:
        text = fallback_answer(chunks)
        citations = citations[:2]
    return ChatResult(text, citations, provider, int((time.perf_counter() - t0) * 1000), used_fallback, chunks)
