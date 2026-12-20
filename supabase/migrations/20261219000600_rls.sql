-- NeuroScan AI — 0006: row level security
-- Roles: anon (not logged in), authenticated (patients/doctors/admins), service_role (API, bypasses RLS).

alter table public.profiles        enable row level security;
alter table public.doctors         enable row level security;
alter table public.patients        enable row level security;
alter table public.doctor_patients enable row level security;
alter table public.mri_scans       enable row level security;
alter table public.model_versions  enable row level security;
alter table public.predictions     enable row level security;
alter table public.reports         enable row level security;
alter table public.kb_documents    enable row level security;
alter table public.kb_chunks       enable row level security;
alter table public.chat_sessions   enable row level security;
alter table public.chat_messages   enable row level security;
alter table public.usage_counters  enable row level security;
alter table public.audit_logs      enable row level security;

-- Nothing in the clinical schema is readable without logging in.
revoke all on public.profiles, public.doctors, public.patients, public.doctor_patients,
  public.mri_scans, public.predictions, public.reports, public.chat_sessions,
  public.chat_messages, public.usage_counters, public.audit_logs
from anon;

-- profiles: users edit only their own display fields; role changes go through admin_set_role().
revoke update on public.profiles from authenticated;
grant update (full_name, phone, avatar_url) on public.profiles to authenticated;

create policy profiles_select on public.profiles for select to authenticated
  using (id = auth.uid() or public.is_admin() or role in ('doctor', 'admin'));
create policy profiles_update_self on public.profiles for update to authenticated
  using (id = auth.uid()) with check (id = auth.uid());

-- doctors
create policy doctors_select on public.doctors for select to authenticated using (true);
create policy doctors_update on public.doctors for update to authenticated
  using (profile_id = auth.uid() or public.is_admin())
  with check (profile_id = auth.uid() or public.is_admin());
create policy doctors_admin_insert on public.doctors for insert to authenticated
  with check (public.is_admin());
create policy doctors_admin_delete on public.doctors for delete to authenticated
  using (public.is_admin());

-- patients
create policy patients_select on public.patients for select to authenticated
  using (
    deleted_at is null
    and (public.has_patient_access(id) or (created_by = auth.uid() and public.is_doctor()))
  );
create policy patients_insert on public.patients for insert to authenticated
  with check ((public.is_doctor() or public.is_admin()) and created_by = auth.uid());
-- Care team may edit (including soft delete via deleted_at).
create policy patients_update on public.patients for update to authenticated
  using (public.is_care_team(id))
  with check (public.is_doctor() or public.is_admin());

-- doctor_patients
create policy doctor_patients_select on public.doctor_patients for select to authenticated
  using (doctor_id = auth.uid() or public.has_patient_access(patient_id));
create policy doctor_patients_admin_insert on public.doctor_patients for insert to authenticated
  with check (public.is_admin());
create policy doctor_patients_admin_update on public.doctor_patients for update to authenticated
  using (public.is_admin()) with check (public.is_admin());
create policy doctor_patients_admin_delete on public.doctor_patients for delete to authenticated
  using (public.is_admin());

-- mri_scans: patients see their own scans; only the care team uploads.
create policy mri_scans_select on public.mri_scans for select to authenticated
  using (public.has_patient_access(patient_id));
create policy mri_scans_insert on public.mri_scans for insert to authenticated
  with check (public.is_care_team(patient_id) and uploaded_by = auth.uid() and status = 'uploaded');
create policy mri_scans_delete on public.mri_scans for delete to authenticated
  using (public.is_care_team(patient_id));
-- Status/paths are updated by the API with the service role; no client update policy.

-- model_versions: public, read-only.
create policy model_versions_read on public.model_versions for select to anon, authenticated
  using (true);

-- predictions: written by API only.
create policy predictions_select on public.predictions for select to authenticated
  using (public.can_view_scan_results(scan_id));

-- reports: created by API; doctors review/finalize; patients read finalized only.
create policy reports_select on public.reports for select to authenticated
  using (public.can_view_scan_results(scan_id));
create policy reports_update on public.reports for update to authenticated
  using (
    (public.is_doctor() or public.is_admin())
    and public.is_care_team(public.scan_patient_id(scan_id))
  )
  with check (
    (public.is_doctor() or public.is_admin())
    and (doctor_id is null or doctor_id = auth.uid() or public.is_admin())
  );

-- knowledge base: public read.
create policy kb_documents_read on public.kb_documents for select to anon, authenticated using (true);
create policy kb_chunks_read on public.kb_chunks for select to anon, authenticated using (true);

-- chat: owners only. Messages are written by the API (service role).
create policy chat_sessions_all on public.chat_sessions for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy chat_messages_select on public.chat_messages for select to authenticated
  using (exists (select 1 from public.chat_sessions s where s.id = session_id and s.user_id = auth.uid()));

-- audit log: admins read.
create policy audit_logs_admin_read on public.audit_logs for select to authenticated
  using (public.is_admin());

-- usage_counters: no policies => service role only.
