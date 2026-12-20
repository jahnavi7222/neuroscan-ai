"""Supabase JWT verification.

New Supabase projects sign access tokens with asymmetric keys (ES256/RS256) published at
/auth/v1/.well-known/jwks.json; legacy projects use an HS256 shared secret.
"""

from __future__ import annotations

from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Request, status

from app.config import Settings, get_settings

_jwks_clients: dict[str, jwt.PyJWKClient] = {}


@dataclass
class User:
    id: str
    email: str | None
    token: str


def _jwks(settings: Settings) -> jwt.PyJWKClient:
    url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    if url not in _jwks_clients:
        _jwks_clients[url] = jwt.PyJWKClient(url, cache_keys=True, lifespan=3600)
    return _jwks_clients[url]


def verify_token(token: str, settings: Settings) -> dict:
    issuer = f"{settings.supabase_url.rstrip('/')}/auth/v1"
    opts = {"require": ["exp", "sub"]}
    header = jwt.get_unverified_header(token)
    alg = header.get("alg", "")
    if alg == "HS256":
        if not settings.supabase_jwt_secret:
            raise jwt.InvalidTokenError("HS256 token but SUPABASE_JWT_SECRET is not configured")
        key = settings.supabase_jwt_secret
    elif alg in ("ES256", "RS256", "EdDSA"):
        key = _jwks(settings).get_signing_key_from_jwt(token).key
    else:
        raise jwt.InvalidTokenError(f"unsupported alg {alg!r}")
    return jwt.decode(token, key, algorithms=[alg], audience="authenticated", issuer=issuer, options=opts)


def _bearer(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    return auth[7:].strip() if auth.lower().startswith("bearer ") else None


def current_user(request: Request, settings: Settings = Depends(get_settings)) -> User:
    token = _bearer(request)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    try:
        claims = verify_token(token, settings)
    except jwt.PyJWTError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"invalid token: {e}") from e
    if claims.get("role") != "authenticated":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "not an authenticated user token")
    return User(id=claims["sub"], email=claims.get("email"), token=token)


def optional_user(request: Request, settings: Settings = Depends(get_settings)) -> User | None:
    if not _bearer(request):
        return None
    return current_user(request, settings)


def client_ip(request: Request) -> str:
    # Cloud Run / Vercel put the client first in X-Forwarded-For.
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
