-- NeuroScan AI — 0002: people (profiles, doctors, patients, assignments)

create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- One row per auth user. Created by trigger public.handle_new_user().
create table public.profiles (
  id          uuid primary key references auth.users (id) on delete cascade,
  role        public.user_role not null default 'patient',
  full_name   text not null default '' check (char_length(full_name) <= 120),
  email       text,
  phone       text check (phone is null or phone ~ '^[0-9+() -]{6,20}$'),
  avatar_url  text,
  is_active   boolean not null default true,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index profiles_role_idx on public.profiles (role);
create trigger profiles_updated_at before update on public.profiles
  for each row execute function public.set_updated_at();

create table public.doctors (
  profile_id      uuid primary key references public.profiles (id) on delete cascade,
  specialization  text not null default 'Neurology' check (char_length(specialization) <= 80),
  license_number  text unique check (char_length(license_number) <= 40),
  hospital        text check (char_length(hospital) <= 120),
  created_at      timestamptz not null default now()
);

create sequence public.patient_mrn_seq start 1;

create or replace function public.next_mrn()
returns text
language sql
volatile
set search_path = ''
as $$
  select 'PT-' || lpad(nextval('public.patient_mrn_seq')::text, 6, '0');
$$;

-- Clinical record. A patient may exist without a login (profile_id null) and
-- later claim it by signing up with invite_email.
create table public.patients (
  id               uuid primary key default gen_random_uuid(),
  profile_id       uuid unique references public.profiles (id) on delete set null,
  invite_email     text check (invite_email is null or invite_email = lower(invite_email)),
  mrn              text not null unique default public.next_mrn(),
  full_name        text not null check (char_length(full_name) between 1 and 120),
  date_of_birth    date check (date_of_birth > date '1900-01-01'),
  sex              text check (sex in ('M', 'F', 'O')),
  education_years  smallint check (education_years between 0 and 30),
  mmse_score       smallint check (mmse_score between 0 and 30),
  cdr_score        numeric(2, 1) check (cdr_score in (0, 0.5, 1, 2, 3)),
  family_history   boolean,
  notes            text check (char_length(notes) <= 4000),
  created_by       uuid references public.profiles (id) on delete set null,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  deleted_at       timestamptz
);
create index patients_created_by_idx on public.patients (created_by);
create index patients_invite_email_idx on public.patients (invite_email)
  where profile_id is null and deleted_at is null;
create index patients_name_idx on public.patients (lower(full_name));
create trigger patients_updated_at before update on public.patients
  for each row execute function public.set_updated_at();

create table public.doctor_patients (
  doctor_id    uuid not null references public.doctors (profile_id) on delete cascade,
  patient_id   uuid not null references public.patients (id) on delete cascade,
  is_primary   boolean not null default false,
  assigned_at  timestamptz not null default now(),
  primary key (doctor_id, patient_id)
);
create index doctor_patients_patient_idx on public.doctor_patients (patient_id);
