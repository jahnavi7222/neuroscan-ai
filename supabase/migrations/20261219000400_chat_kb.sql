-- NeuroScan AI — 0004: chatbot knowledge base, chat history, usage caps, audit log

create table public.kb_documents (
  id              uuid primary key default gen_random_uuid(),
  slug            text not null unique check (slug ~ '^[a-z0-9-]+$'),
  title           text not null,
  category        text not null check (category in (
                    'disease', 'stages', 'mri', 'risk', 'diagnosis', 'care',
                    'support', 'app', 'model', 'privacy')),
  source_name     text not null,
  source_url      text not null,
  content         text not null,
  content_sha256  text not null,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create trigger kb_documents_updated_at before update on public.kb_documents
  for each row execute function public.set_updated_at();

-- ~2k chunks expected: exact (sequential) cosine search is fast enough, no ANN index.
create table public.kb_chunks (
  id               bigint generated always as identity primary key,
  document_id      uuid not null references public.kb_documents (id) on delete cascade,
  chunk_index      integer not null check (chunk_index >= 0),
  content          text not null,
  embedding        extensions.vector(384) not null,
  embedding_model  text not null,
  unique (document_id, chunk_index)
);

create table public.chat_sessions (
  id                 uuid primary key default gen_random_uuid(),
  user_id            uuid not null references public.profiles (id) on delete cascade,
  title              text not null default 'New conversation' check (char_length(title) <= 120),
  context_report_id  uuid references public.reports (id) on delete set null,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now()
);
create index chat_sessions_user_idx on public.chat_sessions (user_id, updated_at desc);
create index chat_sessions_report_idx on public.chat_sessions (context_report_id);
create trigger chat_sessions_updated_at before update on public.chat_sessions
  for each row execute function public.set_updated_at();

create table public.chat_messages (
  id            bigint generated always as identity primary key,
  session_id    uuid not null references public.chat_sessions (id) on delete cascade,
  role          public.chat_role not null,
  content       text not null check (char_length(content) <= 8000),
  citations     jsonb not null default '[]'::jsonb,
  llm_provider  text,
  latency_ms    integer,
  created_at    timestamptz not null default now()
);
create index chat_messages_session_idx on public.chat_messages (session_id, created_at);

-- Daily caps protect free LLM quota and the demo endpoint across API restarts.
-- subject = user uuid, or 'ip:' || sha256(ip) for anonymous demo calls.
create table public.usage_counters (
  day      date not null default current_date,
  subject  text not null,
  kind     text not null check (kind in ('chat', 'demo_predict', 'analyze')),
  count    integer not null default 0,
  primary key (day, subject, kind)
);

create table public.audit_logs (
  id           bigint generated always as identity primary key,
  actor_id     uuid,
  action       text not null,
  entity_type  text not null,
  entity_id    text,
  metadata     jsonb not null default '{}'::jsonb,
  created_at   timestamptz not null default now()
);
create index audit_logs_entity_idx on public.audit_logs (entity_type, entity_id);
create index audit_logs_created_idx on public.audit_logs (created_at desc);
