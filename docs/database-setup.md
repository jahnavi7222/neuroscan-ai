# Database setup (Supabase)

Time: ~15 minutes. Cost: free plan.

## 1. Create the project
1. Sign in at https://supabase.com/dashboard → **New project**.
2. Name `neuroscan-ai`, region **South Asia (Mumbai) `ap-south-1`**, generate a strong DB password and store it in a password manager.
3. Wait until the project shows *Healthy*.

## 2. Enable pgvector
Dashboard → **Database → Extensions** → search `vector` → enable it (schema `extensions`).
(`setup_all.sql` also runs `create extension if not exists vector`, so this is a safety step.)

## 3. Create all tables, security rules, storage buckets, seed data
1. Locally: `npm run db:bundle` (regenerates `supabase/setup_all.sql` from `supabase/migrations/`).
2. Dashboard → **SQL Editor → New query** → paste the whole `supabase/setup_all.sql` → **Run**.
   Expect "Success. No rows returned". Run it only once per project.
3. New query → paste `supabase/verify.sql` → Run → all 8 rows must show `ok = true`.

## 4. Auth settings
Dashboard → **Authentication → URL Configuration**
- Site URL: `http://localhost:3000` (change to the Vercel URL after deploying)
- Redirect URLs: `http://localhost:3000/auth/callback`, `https://<your-app>.vercel.app/auth/callback`

**Authentication → Sign In / Providers → Email**: keep *Confirm email* ON for production.
The free plan's built-in mailer is rate-limited (a few e-mails per hour); for a class demo, create accounts manually (next step).

## 5. Create accounts and roles
1. **Authentication → Users → Add user → Create new user**, tick *Auto Confirm User*. Create:
   - your admin account
   - 1–2 doctor accounts
   - 1 patient account (optional, use the same e-mail as a patient record a doctor creates)
2. SQL Editor → open `supabase/set_roles.sql`, replace the e-mails, Run.
   Every new user is a *patient* by default; only this SQL or the Admin page can change roles.

## 6. Copy the keys
Dashboard → **Project Settings → API Keys** (and **Data API** for the URL):

| Value | Where it goes |
|---|---|
| Project URL | `NEXT_PUBLIC_SUPABASE_URL` (web), `SUPABASE_URL` (api) |
| Publishable key `sb_publishable_…` | `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (web), `SUPABASE_PUBLISHABLE_KEY` (api) |
| Secret key `sb_secret_…` | `SUPABASE_SECRET_KEY` (api **only** — never in the web app or git) |

Older projects show *anon* / *service_role* keys instead — they work the same (`SUPABASE_ANON_KEY` / `SUPABASE_SERVICE_ROLE_KEY`).
If **Project Settings → JWT Keys** says your project still uses the *legacy JWT secret*, also set `SUPABASE_JWT_SECRET` in the api `.env`.

Create the env files:
- `apps/web/.env.local` from `apps/web/.env.example`
- `services/api/.env` from `services/api/.env.example`

## 7. Run locally against the real database
```bash
# terminal 1 — API (from services/api)
../../.venv/Scripts/python -m uvicorn app.main:app --port 8080 --env-file .env
# terminal 2 — web (from apps/web)
npm run dev
```
Open http://localhost:3000 → sign in as the doctor → Add patient → upload an MRI slice → review → finalize → download PDF.
`http://localhost:8080/health` must show `"database": true`.

## Re-running / changes
- Schema changes: add a new file in `supabase/migrations/` (never edit applied ones on a live project), run it in the SQL Editor.
- Reset a test project: **Project Settings → General → Pause/Delete**, or drop the `public` tables and re-run `setup_all.sql`.
- Free projects pause after 7 days without activity — the `keepalive` GitHub workflow prevents that; a paused project can be restored from the dashboard.
