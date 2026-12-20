-- NeuroScan AI — reference seed data (safe to re-run).
-- Demo users/patients are created by scripts/seed_demo.py (needs the Auth admin API).
--
-- Smoke-test model versions let the API run end-to-end before GPU training is done.
-- ml/scripts/publish.py inserts the real trained versions and flips `is_active`.

insert into public.model_versions
  (name, version, architecture, dataset_name, input_size, num_params, temperature, metrics, is_active)
values
  ('resnet18', '0.0.1-smoke', 'timm/resnet18 (4-class head)', 'smoke-subset', 224, 11178564, 1.0,
   '{"note": "smoke-test weights, not for evaluation"}', true),
  ('swin_tiny', '0.0.1-smoke', 'timm/swin_tiny_patch4_window7_224 (4-class head)', 'smoke-subset', 224, 27522430, 1.0,
   '{"note": "smoke-test weights, not for evaluation"}', true),
  ('ensemble', '0.0.1-smoke', 'weighted mean of calibrated softmax', 'smoke-subset', 224, null, 1.0,
   '{"note": "smoke-test weights, not for evaluation"}', true)
on conflict (name, version) do nothing;

update public.model_versions e
   set ensemble_weights = '{"resnet18": 0.5, "swin_tiny": 0.5}'::jsonb,
       component_version_ids = array(
         select id from public.model_versions
          where version = '0.0.1-smoke' and name in ('resnet18', 'swin_tiny') order by name)
 where e.name = 'ensemble' and e.version = '0.0.1-smoke';
