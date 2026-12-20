-- NeuroScan AI — give accounts their roles (run in the SQL Editor as the project owner).
-- 1. First create the users: Dashboard -> Authentication -> Users -> "Add user"
--    (tick "Auto Confirm User"), or let people sign up on the website.
-- 2. Replace the e-mails below and run. Re-running is safe.

-- Make yourself ADMIN:
update public.profiles set role = 'admin'
where email = lower('your.email@example.com');

-- Make DOCTOR accounts (role + doctor profile row):
with d as (
  update public.profiles set role = 'doctor'
  where email in (lower('doctor1@example.com'), lower('doctor2@example.com'))
  returning id
)
insert into public.doctors (profile_id, specialization, hospital)
select id, 'Neurology', 'CVR Demo Hospital' from d
on conflict (profile_id) do nothing;

-- Check:
select email, role from public.profiles order by role, email;
