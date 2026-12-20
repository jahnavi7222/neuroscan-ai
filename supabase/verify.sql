-- NeuroScan AI — post-setup verification. Paste into the SQL Editor after setup_all.sql.
-- Every row should show ok = true.

select 'tables exist' as check_name,
       count(*) = 13 as ok,
       count(*)::text as detail
from information_schema.tables
where table_schema = 'public'
  and table_name in ('profiles','doctors','patients','doctor_patients','mri_scans','model_versions',
                     'predictions','reports','kb_documents','kb_chunks','chat_sessions','chat_messages',
                     'usage_counters')
union all
select 'RLS enabled on all app tables',
       bool_and(c.relrowsecurity),
       string_agg(c.relname, ', ') filter (where not c.relrowsecurity)
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relkind = 'r'
union all
select 'pgvector installed', count(*) = 1, max(extversion)
from pg_extension where extname = 'vector'
union all
select 'storage buckets (3, private)',
       count(*) = 3 and bool_and(not public),
       string_agg(id, ', ')
from storage.buckets where id in ('mri-scans','derived','reports')
union all
select 'storage policies', count(*) >= 5, count(*)::text
from pg_policies where schemaname = 'storage' and tablename = 'objects'
union all
select 'sign-up trigger on auth.users', count(*) = 1, max(tgname)
from pg_trigger where tgname = 'on_auth_user_created'
union all
select 'active model versions (seed)', count(*) = 3, string_agg(name || '@' || version, ', ')
from public.model_versions where is_active
union all
select 'helper functions', count(*) >= 8, count(*)::text
from pg_proc p join pg_namespace n on n.oid = p.pronamespace
where n.nspname = 'public'
  and p.proname in ('is_admin','is_doctor','is_care_team','has_patient_access','can_view_scan_results',
                    'match_kb_chunks','bump_usage','admin_set_role','claim_patient_record','admin_stats');
