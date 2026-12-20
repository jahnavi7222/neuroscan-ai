-- NeuroScan AI — 0001: extensions and enum types
-- Apply in order (Supabase SQL Editor or `npx supabase db push`).

create schema if not exists extensions;
create extension if not exists pgcrypto with schema extensions;
create extension if not exists vector with schema extensions;

create type public.user_role as enum ('patient', 'doctor', 'admin');

-- Class names match the dataset folder names / model output order.
create type public.ad_class as enum (
  'NonDemented',
  'VeryMildDemented',
  'MildDemented',
  'ModerateDemented'
);

create type public.scan_status as enum ('uploaded', 'processing', 'completed', 'rejected', 'failed');
create type public.report_status as enum ('draft', 'pending_review', 'finalized');
create type public.chat_role as enum ('user', 'assistant', 'system');
