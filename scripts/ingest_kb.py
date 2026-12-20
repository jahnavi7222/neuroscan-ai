"""Load data/kb/knowledge_base.md into Supabase (kb_documents + kb_chunks with embeddings).

Idempotent: unchanged articles (same content hash + embedding model) are skipped; changed
ones are re-chunked and re-embedded; articles removed from the file are deleted.

  .venv/Scripts/python scripts/ingest_kb.py            # uses services/api/.env
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

import httpx

try:  # OS certificate store (corporate TLS proxies)
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services/api"))
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
MAX_CHARS = 900


def env() -> dict[str, str]:
    out = {}
    for line in (ROOT / "services/api/.env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def parse(path: Path) -> list[dict]:
    text = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S)
    docs = []
    for block in re.split(r"^=== ", text, flags=re.M)[1:]:
        header, rest = block.split("\n", 1)
        slug, category, title = [p.strip() for p in header.split("|", 2)]
        src_line, body = rest.strip().split("\n", 1)
        source_name, source_url = [p.strip() for p in src_line.removeprefix("source:").rsplit("|", 1)]
        body = body.strip()
        docs.append({"slug": slug, "category": category, "title": title, "source_name": source_name,
                     "source_url": source_url, "content": body,
                     "content_sha256": hashlib.sha256((title + body + EMBED_MODEL).encode()).hexdigest()})
    return docs


def chunk(title: str, body: str) -> list[str]:
    """Paragraph-packed chunks (≤ MAX_CHARS), each prefixed with the title for retrieval context."""
    chunks, cur = [], ""
    for para in [p.strip() for p in body.split("\n\n") if p.strip()]:
        if cur and len(cur) + len(para) > MAX_CHARS:
            chunks.append(cur)
            cur = ""
        cur = f"{cur}\n\n{para}".strip()
    if cur:
        chunks.append(cur)
    return [f"{title}. {c}" for c in chunks]


def main() -> None:
    from app.chat import embed_passages

    e = env()
    url = e["SUPABASE_URL"].rstrip("/") + "/rest/v1"
    key = e.get("SUPABASE_SECRET_KEY") or e["SUPABASE_SERVICE_ROLE_KEY"]
    h = httpx.Client(timeout=60, headers={"apikey": key, "Authorization": f"Bearer {key}",
                                          "Content-Type": "application/json"})
    docs = parse(ROOT / "data/kb/knowledge_base.md")
    existing = {d["slug"]: d for d in h.get(f"{url}/kb_documents?select=id,slug,content_sha256").json()}
    added = skipped = 0
    for d in docs:
        old = existing.get(d["slug"])
        if old and old["content_sha256"] == d["content_sha256"]:
            skipped += 1
            continue
        r = h.post(f"{url}/kb_documents?on_conflict=slug", json=d,
                   headers={"Prefer": "resolution=merge-duplicates,return=representation"})
        r.raise_for_status()
        doc_id = r.json()[0]["id"]
        h.delete(f"{url}/kb_chunks?document_id=eq.{doc_id}").raise_for_status()
        texts = chunk(d["title"], d["content"])
        vecs = embed_passages(texts, EMBED_MODEL)
        rows = [{"document_id": doc_id, "chunk_index": i, "content": t,
                 "embedding": "[" + ",".join(f"{x:.6f}" for x in v) + "]", "embedding_model": EMBED_MODEL}
                for i, (t, v) in enumerate(zip(texts, vecs))]
        h.post(f"{url}/kb_chunks", json=rows).raise_for_status()
        added += 1
        print(f"  ingested {d['slug']} ({len(rows)} chunks)")
    stale = set(existing) - {d["slug"] for d in docs}
    for slug in stale:
        h.delete(f"{url}/kb_documents?slug=eq.{slug}").raise_for_status()
    total = h.get(f"{url}/kb_chunks?select=id", headers={"Prefer": "count=exact", "Range": "0-0"})
    print(f"{added} updated, {skipped} unchanged, {len(stale)} removed; "
          f"chunks in database: {total.headers.get('content-range', '?').split('/')[-1]}")


if __name__ == "__main__":
    main()
