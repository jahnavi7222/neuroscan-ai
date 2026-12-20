-- NeuroScan AI — 0007: storage buckets + policies
--
-- Layout (first folder is always patient_id so policies can authorise by path):
--   mri-scans/{patient_id}/{scan_id}.png
--   derived/{patient_id}/{scan_id}/{preprocessed|cam_resnet18|cam_swin_tiny|cam_ensemble}.png
--   reports/{patient_id}/{scan_id}.pdf
-- `derived` and `reports` are written only by the API (service role bypasses RLS).

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values
  ('mri-scans', 'mri-scans', false, 10485760, array['image/png', 'image/jpeg']),
  ('derived',   'derived',   false, 5242880,  array['image/png']),
  ('reports',   'reports',   false, 10485760, array['application/pdf'])
on conflict (id) do nothing;

create policy "mri-scans read" on storage.objects for select to authenticated
  using (bucket_id = 'mri-scans' and public.has_patient_access(public.path_uuid(name, 1)));

create policy "mri-scans upload" on storage.objects for insert to authenticated
  with check (
    bucket_id = 'mri-scans'
    and public.path_uuid(name, 2) is not null
    and public.is_care_team(public.path_uuid(name, 1))
  );

create policy "mri-scans delete" on storage.objects for delete to authenticated
  using (bucket_id = 'mri-scans' and public.is_care_team(public.path_uuid(name, 1)));

-- Derived images and PDFs: same rule as predictions (patient sees them only once finalized).
create policy "derived read" on storage.objects for select to authenticated
  using (
    bucket_id = 'derived'
    and public.scan_patient_id(public.path_uuid(name, 2)) = public.path_uuid(name, 1)
    and public.can_view_scan_results(public.path_uuid(name, 2))
  );

create policy "reports read" on storage.objects for select to authenticated
  using (
    bucket_id = 'reports'
    and public.scan_patient_id(public.path_uuid(name, 2)) = public.path_uuid(name, 1)
    and public.can_view_scan_results(public.path_uuid(name, 2))
  );
