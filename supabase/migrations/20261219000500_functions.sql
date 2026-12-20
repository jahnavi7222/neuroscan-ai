-- NeuroScan AI — 0005: helper functions, auth triggers, audit triggers, RPCs
--
-- Access helpers are SECURITY DEFINER (owner bypasses RLS) with an empty
-- search_path. This avoids infinite RLS recursion when policies on `profiles`
-- or `patients` need to look up the caller's role.

-- ---------------------------------------------------------------- role helpers
create or replace function public.current_app_role()
returns public.user_role
language sql
stable
security definer
set search_path = ''
as $$
  select p.role from public.profiles p where p.id = auth.uid() and p.is_active;
$$;

create or replace function public.is_admin()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select coalesce(public.current_app_role() = 'admin', false);
$$;

create or replace function public.is_doctor()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select coalesce(public.current_app_role() = 'doctor', false);
$$;

-- Admin, or a doctor assigned to the patient (may write clinical data).
create or replace function public.is_care_team(p_patient_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select public.is_admin()
      or exists (
        select 1
        from public.doctor_patients dp
        join public.patients pt on pt.id = dp.patient_id
        where dp.patient_id = p_patient_id
          and dp.doctor_id = auth.uid()
          and pt.deleted_at is null
          and public.is_doctor()
      );
$$;

-- Care team, or the patient themself (read access).
create or replace function public.has_patient_access(p_patient_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select public.is_care_team(p_patient_id)
      or exists (
        select 1 from public.patients pt
        where pt.id = p_patient_id
          and pt.profile_id = auth.uid()
          and pt.deleted_at is null
      );
$$;

create or replace function public.scan_patient_id(p_scan_id uuid)
returns uuid
language sql
stable
security definer
set search_path = ''
as $$
  select s.patient_id from public.mri_scans s where s.id = p_scan_id;
$$;

-- Predictions / reports / derived images: care team always; the patient only
-- once a doctor has finalized the report for that scan.
create or replace function public.can_view_scan_results(p_scan_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select public.is_care_team(public.scan_patient_id(p_scan_id))
      or exists (
        select 1
        from public.mri_scans s
        join public.patients pt on pt.id = s.patient_id
        join public.reports r on r.scan_id = s.id
        where s.id = p_scan_id
          and pt.profile_id = auth.uid()
          and pt.deleted_at is null
          and r.status = 'finalized'
      );
$$;

-- Parse a UUID path segment safely (storage object names are user-controlled).
create or replace function public.path_uuid(p_name text, p_index integer)
returns uuid
language plpgsql
immutable
set search_path = ''
as $$
declare
  seg text := split_part(p_name, '/', p_index);
begin
  seg := split_part(seg, '.', 1);
  if seg ~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' then
    return seg::uuid;
  end if;
  return null;
end;
$$;

-- ----------------------------------------------------------- sign-up handling
-- Every new auth user becomes a patient profile (role metadata is ignored, so
-- nobody can self-register as doctor/admin). If a doctor already created a
-- patient record with a matching invite_email, link it.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, full_name, email, role)
  values (
    new.id,
    left(coalesce(new.raw_user_meta_data ->> 'full_name', ''), 120),
    lower(new.email),
    'patient'
  )
  on conflict (id) do nothing;

  if new.email is not null then
    update public.patients
       set profile_id = new.id
     where invite_email = lower(new.email)
       and profile_id is null
       and deleted_at is null;
  end if;
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- Callable after login: link any record a doctor created later for my email.
create or replace function public.claim_patient_record()
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
  my_email text;
  n integer;
begin
  select lower(email) into my_email from public.profiles where id = auth.uid();
  if my_email is null then
    return 0;
  end if;
  update public.patients
     set profile_id = auth.uid()
   where invite_email = my_email
     and profile_id is null
     and deleted_at is null
     and not exists (select 1 from public.patients p2 where p2.profile_id = auth.uid());
  get diagnostics n = row_count;
  return n;
end;
$$;

-- ---------------------------------------------------- privilege-escalation guard
-- Clients (anon/authenticated) can never change `role`; admins go through
-- admin_set_role() which runs as the function owner.
create or replace function public.guard_profile_role()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.role is distinct from old.role and current_user in ('anon', 'authenticated') then
    raise exception 'role can only be changed by an administrator via admin_set_role()'
      using errcode = '42501';
  end if;
  return new;
end;
$$;

create trigger profiles_guard_role before update on public.profiles
  for each row execute function public.guard_profile_role();

create or replace function public.admin_set_role(p_user_id uuid, p_role public.user_role)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not public.is_admin() then
    raise exception 'admin only' using errcode = '42501';
  end if;
  if p_user_id = auth.uid() and p_role <> 'admin' then
    raise exception 'admins cannot demote themselves' using errcode = '42501';
  end if;
  update public.profiles set role = p_role where id = p_user_id;
  if p_role = 'doctor' then
    insert into public.doctors (profile_id) values (p_user_id) on conflict do nothing;
  end if;
end;
$$;

-- A doctor who creates a patient is automatically assigned as primary doctor.
create or replace function public.assign_creator_doctor()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if new.created_by is not null
     and exists (select 1 from public.doctors d where d.profile_id = new.created_by) then
    insert into public.doctor_patients (doctor_id, patient_id, is_primary)
    values (new.created_by, new.id, true)
    on conflict do nothing;
  end if;
  return new;
end;
$$;

create trigger patients_assign_creator
  after insert on public.patients
  for each row execute function public.assign_creator_doctor();

-- ------------------------------------------------------------ report integrity
-- Finalized reports are immutable for clients (service role may still attach the PDF).
create or replace function public.guard_report_update()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if old.status = 'finalized' and current_user in ('anon', 'authenticated') then
    raise exception 'finalized reports cannot be modified' using errcode = '42501';
  end if;
  if new.status = 'finalized' and old.status <> 'finalized' then
    new.finalized_at := coalesce(new.finalized_at, now());
    new.reviewed_at := coalesce(new.reviewed_at, now());
  end if;
  -- Clients cannot rewrite AI output or re-point the report.
  if current_user in ('anon', 'authenticated') then
    new.scan_id := old.scan_id;
    new.ensemble_prediction_id := old.ensemble_prediction_id;
    new.ai_summary := old.ai_summary;
    new.analysis := old.analysis;
    new.pdf_path := old.pdf_path;
  end if;
  return new;
end;
$$;

create trigger reports_guard before update on public.reports
  for each row execute function public.guard_report_update();

-- ----------------------------------------------------------------- audit trail
create or replace function public.audit_row()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if tg_table_name = 'profiles' then
    if new.role is distinct from old.role then
      insert into public.audit_logs (actor_id, action, entity_type, entity_id, metadata)
      values (auth.uid(), 'role_changed', 'profile', new.id::text,
              jsonb_build_object('from', old.role, 'to', new.role));
    end if;
  elsif tg_table_name = 'reports' then
    if new.status = 'finalized' and old.status is distinct from 'finalized' then
      insert into public.audit_logs (actor_id, action, entity_type, entity_id, metadata)
      values (auth.uid(), 'report_finalized', 'report', new.id::text,
              jsonb_build_object('final_class', new.final_class, 'doctor_agrees', new.doctor_agrees));
    end if;
  elsif tg_table_name = 'predictions' then
    insert into public.audit_logs (actor_id, action, entity_type, entity_id, metadata)
    values (auth.uid(), 'prediction_created', 'scan', new.scan_id::text,
            jsonb_build_object('model_version_id', new.model_version_id,
                               'predicted_class', new.predicted_class,
                               'confidence', new.confidence));
  end if;
  return new;
end;
$$;

create trigger profiles_audit after update on public.profiles
  for each row execute function public.audit_row();
create trigger reports_audit after update on public.reports
  for each row execute function public.audit_row();
create trigger predictions_audit after insert on public.predictions
  for each row execute function public.audit_row();

-- ------------------------------------------------------------------- RPCs
-- Atomically increments a daily counter; returns false when the cap is exceeded.
create or replace function public.bump_usage(p_subject text, p_kind text, p_cap integer)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
  c integer;
begin
  insert into public.usage_counters (day, subject, kind, count)
  values (current_date, p_subject, p_kind, 1)
  on conflict (day, subject, kind) do update set count = public.usage_counters.count + 1
  returning count into c;
  return c <= p_cap;
end;
$$;

-- Cosine-similarity search over the knowledge base.
create or replace function public.match_kb_chunks(
  query_embedding extensions.vector(384),
  match_count integer default 5,
  min_similarity double precision default 0.25
)
returns table (
  chunk_id bigint,
  document_id uuid,
  slug text,
  title text,
  source_name text,
  source_url text,
  content text,
  similarity double precision
)
language sql
stable
set search_path = public, extensions
as $$
  select c.id, d.id, d.slug, d.title, d.source_name, d.source_url, c.content,
         1 - (c.embedding <=> query_embedding) as similarity
  from public.kb_chunks c
  join public.kb_documents d on d.id = c.document_id
  where 1 - (c.embedding <=> query_embedding) >= min_similarity
  order by c.embedding <=> query_embedding
  limit least(greatest(match_count, 1), 20);
$$;

create or replace function public.admin_stats()
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  if not public.is_admin() then
    raise exception 'admin only' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'users', (select count(*) from public.profiles),
    'doctors', (select count(*) from public.profiles where role = 'doctor'),
    'patients', (select count(*) from public.patients where deleted_at is null),
    'scans', (select count(*) from public.mri_scans),
    'scans_last_30d', (select count(*) from public.mri_scans where created_at > now() - interval '30 days'),
    'reports_finalized', (select count(*) from public.reports where status = 'finalized'),
    'reports_pending', (select count(*) from public.reports where status <> 'finalized'),
    'doctor_agreement_rate', (
      select round(avg(case when doctor_agrees then 1.0 else 0.0 end), 4)
      from public.reports where doctor_agrees is not null),
    'class_distribution', coalesce((
      select jsonb_object_agg(predicted_class, n)
      from (select predicted_class, count(*) n from public.predictions
            where is_ensemble group by predicted_class) t), '{}'::jsonb),
    'chat_messages_today', coalesce((
      select sum(count) from public.usage_counters where day = current_date and kind = 'chat'), 0)
  );
end;
$$;

-- --------------------------------------------------------------- privileges
-- Helpers are for authenticated users / policies only.
revoke execute on function
  public.current_app_role(), public.is_admin(), public.is_doctor(),
  public.is_care_team(uuid), public.has_patient_access(uuid),
  public.scan_patient_id(uuid), public.can_view_scan_results(uuid),
  public.claim_patient_record(), public.admin_set_role(uuid, public.user_role),
  public.admin_stats()
from public, anon;
grant execute on function
  public.current_app_role(), public.is_admin(), public.is_doctor(),
  public.is_care_team(uuid), public.has_patient_access(uuid),
  public.scan_patient_id(uuid), public.can_view_scan_results(uuid),
  public.claim_patient_record(), public.admin_set_role(uuid, public.user_role),
  public.admin_stats()
to authenticated, service_role;

-- Usage counters are server-side only.
revoke execute on function public.bump_usage(text, text, integer) from public, anon, authenticated;
grant execute on function public.bump_usage(text, text, integer) to service_role;

-- KB search is public (the chatbot answers general questions).
grant execute on function public.match_kb_chunks(extensions.vector, integer, double precision)
  to anon, authenticated, service_role;
