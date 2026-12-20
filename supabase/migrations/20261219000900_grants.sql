-- NeuroScan AI — 0009: explicit table/function privileges for the Data API roles.
--
-- Newer Supabase projects do NOT auto-grant privileges on new public tables to
-- anon / authenticated / service_role. Grants decide WHICH operations a role may attempt;
-- RLS policies (0006) then decide WHICH ROWS. Least privilege: nothing beyond what the
-- policies are designed for.

grant usage on schema public to anon, authenticated, service_role;

-- ---------------------------------------------------------------- service_role (API)
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
grant execute on all functions in schema public to service_role;
alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;
alter default privileges in schema public grant execute on functions to service_role;

-- ---------------------------------------------------------------- anon (not signed in)
grant select on public.model_versions, public.kb_documents, public.kb_chunks to anon;

-- ---------------------------------------------------------------- authenticated users
grant select on
  public.profiles, public.doctors, public.patients, public.doctor_patients, public.mri_scans,
  public.model_versions, public.predictions, public.reports, public.kb_documents, public.kb_chunks,
  public.chat_sessions, public.chat_messages, public.audit_logs
to authenticated;

-- profiles: only display fields are editable (role changes go through admin_set_role()).
grant update (full_name, phone, avatar_url) on public.profiles to authenticated;

grant insert, update, delete on public.doctors to authenticated;
grant insert, update on public.patients to authenticated;              -- soft delete via deleted_at
grant insert, update, delete on public.doctor_patients to authenticated;
grant insert, delete on public.mri_scans to authenticated;              -- status is written by the API
grant update on public.reports to authenticated;                        -- doctor review / finalize
grant insert, update, delete on public.chat_sessions to authenticated;

-- MRN default value on patient insert.
grant usage, select on sequence public.patient_mrn_seq to authenticated;

-- Functions evaluated with the caller's privileges (column defaults, storage policies, views).
grant execute on function public.next_mrn() to authenticated;
grant execute on function public.path_uuid(text, integer) to authenticated;
grant execute on function public.set_updated_at() to authenticated;

-- Views (also granted in 0008; repeated so this file alone repairs older setups).
grant select on public.v_scan_overview, public.v_patient_latest_result to authenticated;
