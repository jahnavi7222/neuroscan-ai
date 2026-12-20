-- NeuroScan AI — 0008: convenience views (security_invoker => caller's RLS applies)

create view public.v_scan_overview
with (security_invoker = true) as
select
  s.id                as scan_id,
  s.patient_id,
  pt.mrn,
  pt.full_name        as patient_name,
  s.status,
  s.rejection_reason,
  s.source,
  s.created_at        as uploaded_at,
  s.processed_at,
  p.predicted_class   as ai_class,
  p.confidence        as ai_confidence,
  r.id                as report_id,
  r.status            as report_status,
  r.final_class,
  r.doctor_agrees,
  r.finalized_at
from public.mri_scans s
join public.patients pt on pt.id = s.patient_id
left join public.reports r on r.scan_id = s.id
left join public.predictions p on p.id = r.ensemble_prediction_id;

create view public.v_patient_latest_result
with (security_invoker = true) as
select distinct on (o.patient_id) o.*
from public.v_scan_overview o
where o.status = 'completed'
order by o.patient_id, o.uploaded_at desc;

revoke all on public.v_scan_overview, public.v_patient_latest_result from anon;
grant select on public.v_scan_overview, public.v_patient_latest_result to authenticated;
