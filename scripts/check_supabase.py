"""Check that services/api/.env (and apps/web/.env.local) are filled in correctly and that
the Supabase project is set up (setup_all.sql applied). Prints no secret values.

  .venv/Scripts/python scripts/check_supabase.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import httpx

try:  # trust the OS certificate store (corporate TLS proxies such as Zscaler)
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parents[1]
OK, BAD, WARN = "  [ok]  ", "  [FAIL]", "  [warn]"
failures = 0


def load_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def report(ok: bool, msg: str, warn: bool = False) -> None:
    global failures
    print((OK if ok else WARN if warn else BAD), msg)
    if not ok and not warn:
        failures += 1


api = load_env(ROOT / "services/api/.env")
web = load_env(ROOT / "apps/web/.env.local")
print("Environment files")
url = api.get("SUPABASE_URL", "")
pub = api.get("SUPABASE_PUBLISHABLE_KEY") or api.get("SUPABASE_ANON_KEY", "")
sec = api.get("SUPABASE_SECRET_KEY") or api.get("SUPABASE_SERVICE_ROLE_KEY", "")
url_ok = bool(re.fullmatch(r"https://[a-z0-9]{20}\.supabase\.co", url))
report(url_ok, f"services/api/.env SUPABASE_URL looks like https://<20-char-ref>.supabase.co"
       + ("" if url_ok else f"  (got: {url or 'empty'})"))
report(pub.startswith("sb_publishable_") or pub.startswith("eyJ"), "SUPABASE_PUBLISHABLE_KEY present")
report(sec.startswith("sb_secret_") or sec.startswith("eyJ"), "SUPABASE_SECRET_KEY present")
report(web.get("NEXT_PUBLIC_SUPABASE_URL") == url, "web NEXT_PUBLIC_SUPABASE_URL matches the API's SUPABASE_URL")
report(web.get("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY") == pub, "web publishable key matches the API's")
report("sb_secret_" not in "".join(web.values()), "no secret key in the web env file")
report(bool(api.get("GROQ_API_KEY")) or api.get("LLM_PROVIDER") == "none",
       "chatbot LLM key set (or LLM_PROVIDER=none)", warn=True)
if not url_ok:
    print("\nFill in SUPABASE_URL first, then re-run.")
    sys.exit(1)

print("\nSupabase project")
h = httpx.Client(timeout=15)
pub_h = {"apikey": pub, "Authorization": f"Bearer {pub}"} if pub.startswith("eyJ") else {"apikey": pub}
sec_h = {"apikey": sec, "Authorization": f"Bearer {sec}"}
try:
    r = h.get(f"{url}/auth/v1/settings", headers=pub_h)
    report(r.status_code == 200, f"project reachable, publishable key accepted (auth settings: HTTP {r.status_code})")
    if r.status_code == 200:
        email = r.json().get("external", {}).get("email")
        report(bool(email), "email sign-in enabled")
    r = h.get(f"{url}/auth/v1/.well-known/jwks.json")
    keys = r.json().get("keys", []) if r.status_code == 200 else []
    report(bool(keys) or bool(api.get("SUPABASE_JWT_SECRET")),
           f"JWT verification possible ({len(keys)} asymmetric signing key(s)"
           + (", legacy secret set)" if api.get("SUPABASE_JWT_SECRET") else ")"))

    r = h.get(f"{url}/rest/v1/model_versions?select=name,version&is_active=is.true", headers=pub_h)
    report(r.status_code == 200 and len(r.json()) == 3,
           f"setup_all.sql applied: 3 active model versions readable (HTTP {r.status_code}"
           + (f", {len(r.json())} rows)" if r.status_code == 200 else f": {r.text[:120]})"))
    r = h.get(f"{url}/rest/v1/patients?select=id&limit=1", headers=pub_h)
    report(r.status_code in (401, 403) or (r.status_code == 200 and r.json() == []),
           f"RLS: anonymous users cannot read patients (HTTP {r.status_code})")
    r = h.get(f"{url}/rest/v1/usage_counters?select=day&limit=1", headers=sec_h)
    report(r.status_code == 200, f"secret key works (service access, HTTP {r.status_code})")
    r = h.get(f"{url}/storage/v1/bucket", headers=sec_h)
    names = sorted(b["id"] for b in r.json()) if r.status_code == 200 else []
    report({"mri-scans", "derived", "reports"} <= set(names), f"storage buckets: {names}")
    r = h.post(f"{url}/rest/v1/rpc/bump_usage", headers=sec_h,
               json={"p_subject": "setup-check", "p_kind": "chat", "p_cap": 1000})
    report(r.status_code == 200, f"RPC functions callable (bump_usage HTTP {r.status_code})")
    r = h.get(f"{url}/rest/v1/profiles?select=role", headers=sec_h)
    roles = [p["role"] for p in r.json()] if r.status_code == 200 else []
    report("admin" in roles, f"an admin account exists (roles: { {x: roles.count(x) for x in set(roles)} })", warn=True)
    report("doctor" in roles, "at least one doctor account exists", warn=True)
except httpx.HTTPError as e:
    report(False, f"network error: {e}")

print(f"\n{'All required checks passed.' if failures == 0 else f'{failures} required check(s) failed.'}")
sys.exit(1 if failures else 0)
