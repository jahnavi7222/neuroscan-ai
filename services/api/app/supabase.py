"""Minimal Supabase REST + Storage client (httpx).

Two modes:
  * service  — secret/service-role key; bypasses RLS. Used for writes the API owns.
  * as_user  — the caller's JWT; RLS decides what they may read. Used for authorisation.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

import httpx


class SupabaseError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"Supabase {status}: {message}")
        self.status = status


class Supabase:
    def __init__(self, url: str, service_key: str, anon_key: str = "", client: httpx.Client | None = None):
        self.url = url.rstrip("/")
        self.service_key = service_key
        # Public (publishable/anon) key: sent as `apikey` on user-scoped requests so the
        # gateway treats them as normal client calls and RLS applies to the user's JWT.
        self.anon_key = anon_key or service_key
        self.http = client or httpx.Client(timeout=20.0)

    # ------------------------------------------------------------------ helpers
    def _headers(self, user_jwt: str | None, extra: dict | None = None) -> dict[str, str]:
        if user_jwt:
            h = {"apikey": self.anon_key, "Authorization": f"Bearer {user_jwt}"}
        else:
            h = {"apikey": self.service_key, "Authorization": f"Bearer {self.service_key}"}
        if extra:
            h.update(extra)
        return h

    def _check(self, r: httpx.Response) -> Any:
        if r.status_code >= 400:
            try:
                msg = r.json().get("message") or r.text
            except Exception:
                msg = r.text
            raise SupabaseError(r.status_code, msg[:300])
        if not r.content:
            return None
        ctype = r.headers.get("content-type", "")
        return r.json() if "json" in ctype else r.content

    # --------------------------------------------------------------------- REST
    def select(self, table: str, query: str, user_jwt: str | None = None) -> list[dict]:
        r = self.http.get(f"{self.url}/rest/v1/{table}?{query}", headers=self._headers(user_jwt))
        return self._check(r) or []

    def select_one(self, table: str, query: str, user_jwt: str | None = None) -> dict | None:
        rows = self.select(table, query + "&limit=1", user_jwt)
        return rows[0] if rows else None

    def insert(self, table: str, rows: dict | list[dict], upsert_on: str | None = None) -> list[dict]:
        prefer = "return=representation"
        path = f"{self.url}/rest/v1/{table}"
        if upsert_on:
            prefer += ",resolution=merge-duplicates"
            path += f"?on_conflict={upsert_on}"
        r = self.http.post(path, json=rows, headers=self._headers(None, {"Prefer": prefer}))
        return self._check(r) or []

    def update(self, table: str, query: str, values: dict, user_jwt: str | None = None) -> list[dict]:
        r = self.http.patch(f"{self.url}/rest/v1/{table}?{query}", json=values,
                            headers=self._headers(user_jwt, {"Prefer": "return=representation"}))
        return self._check(r) or []

    def delete(self, table: str, query: str) -> None:
        self._check(self.http.delete(f"{self.url}/rest/v1/{table}?{query}", headers=self._headers(None)))

    def rpc(self, fn: str, args: dict | None = None, user_jwt: str | None = None) -> Any:
        r = self.http.post(f"{self.url}/rest/v1/rpc/{fn}", json=args or {}, headers=self._headers(user_jwt))
        return self._check(r)

    # ------------------------------------------------------------------ Storage
    def download(self, bucket: str, path: str) -> bytes:
        r = self.http.get(f"{self.url}/storage/v1/object/{bucket}/{quote(path)}", headers=self._headers(None))
        return self._check(r)

    def upload(self, bucket: str, path: str, data: bytes, content_type: str) -> None:
        r = self.http.post(
            f"{self.url}/storage/v1/object/{bucket}/{quote(path)}",
            content=data,
            headers=self._headers(None, {"Content-Type": content_type, "x-upsert": "true",
                                         "Cache-Control": "max-age=3600"}),
        )
        self._check(r)

    def signed_url(self, bucket: str, path: str, expires_in: int = 300) -> str:
        r = self.http.post(f"{self.url}/storage/v1/object/sign/{bucket}/{quote(path)}",
                           json={"expiresIn": expires_in}, headers=self._headers(None))
        data = self._check(r)
        return f"{self.url}/storage/v1{data['signedURL']}"
