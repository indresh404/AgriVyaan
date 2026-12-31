-- AgriVyaan migration 005: Field Inquiry Engine
-- Idempotent. Safe to run more than once in the Supabase SQL editor.
--
-- All access is routed through the FastAPI backend using the Supabase service-role
-- key (anon/authenticated are revoked, matching 000_full_schema.sql).
-- Audit logs are additionally protected by a database-level immutability trigger.

-- =========================
-- 1. FIELD INQUIRIES
-- =========================
create table if not exists public.field_inquiries (
  id                    uuid primary key default gen_random_uuid(),
  field_id              bigint not null references public.fields(fieldid) on delete cascade,
  crop_id               uuid references public.crops(id) on delete set null,
  zone_id               text not null,
  scan_id               uuid references public.scans(scan_id) on delete set null,
  inquiry_type          text not null check (inquiry_type in (
                          'low_model_confidence',
                          'conflicting_evidence',
                          'unexplained_growth_change',
                          'recurring_anomaly',
                          'human_verification_request'
                        )),
  title                 text not null,
  description           text not null,
  trigger_reason        text not null,
  priority              text not null default 'normal' check (priority in (
                          'critical','high','normal','low'
                        )),
  priority_explanation  jsonb not null default '{}'::jsonb,
  status                text not null default 'pending' check (status in (
                          'pending','assigned','in_progress','awaiting_verification',
                          'verified','resolved','rejected','cancelled','archived'
                        )),
  latitude              double precision,
  longitude             double precision,
  location_accuracy     double precision,
  location_source       text,
  location_captured_at  timestamptz,
  reasoning_trace       jsonb not null default '[]'::jsonb,
  reassessment_summary  jsonb,
  is_demo               boolean not null default false,
  created_by            uuid references public.users(fid) on delete set null,
  assigned_to           uuid references public.users(fid) on delete set null,
  created_at            timestamptz not null default now(),
  updated_at            timestamptz not null default now(),
  resolved_at           timestamptz,
  archived_at           timestamptz
);

create index if not exists idx_field_inquiries_field on public.field_inquiries(field_id);
create index if not exists idx_field_inquiries_status on public.field_inquiries(status);
create index if not exists idx_field_inquiries_assigned on public.field_inquiries(assigned_to);
create index if not exists idx_field_inquiries_zone on public.field_inquiries(field_id, zone_id);
create index if not exists idx_field_inquiries_demo on public.field_inquiries(is_demo);

-- Prevent duplicate open inquiries for the same field, zone, inquiry_type, and demo flag
create unique index if not exists ux_field_inquiries_open_zone_trigger
  on public.field_inquiries (field_id, zone_id, inquiry_type, is_demo)
  where status in ('pending', 'assigned', 'in_progress', 'awaiting_verification');

-- =========================
-- 2. FIELD INQUIRY EVIDENCE
-- =========================
create table if not exists public.field_inquiry_evidence (
  id               uuid primary key default gen_random_uuid(),
  inquiry_id       uuid not null references public.field_inquiries(id) on delete cascade,
  evidence_type    text not null check (evidence_type in (
                     'ai_prediction','camera_observation','soil_record',
                     'weather_data','historical_observation','human_verification'
                   )),
  source_scan_id   uuid references public.scans(scan_id) on delete set null,
  source_image_id  text,
  metric_name      text not null,
  previous_value   text,
  current_value    text,
  unit             text,
  confidence       double precision,
  data_source      text not null,
  observed_at      timestamptz,
  evidence_summary text not null,
  metadata         jsonb not null default '{}'::jsonb,
  created_at       timestamptz not null default now()
);

create index if not exists idx_inquiry_evidence_inquiry on public.field_inquiry_evidence(inquiry_id);

-- =========================
-- 3. FIELD INQUIRY QUESTIONS
-- =========================
create table if not exists public.field_inquiry_questions (
  id                   uuid primary key default gen_random_uuid(),
  inquiry_id           uuid not null references public.field_inquiries(id) on delete cascade,
  question_key         text not null,
  question_text        text not null,
  question_type        text not null default 'single_choice',
  question_order       int not null default 0,
  farmer_explanation   text not null,
  operator_explanation jsonb not null default '{}'::jsonb,
  answer_options       jsonb not null default '["Yes","No","Not sure","Not applicable"]'::jsonb,
  required             boolean not null default true,
  generation_source    text not null default 'deterministic_rules',
  question_version     int not null default 1,
  created_at           timestamptz not null default now()
);

create index if not exists idx_inquiry_questions_inquiry on public.field_inquiry_questions(inquiry_id, question_order);

-- =========================
-- 4. FIELD INQUIRY RESPONSES
-- =========================
create table if not exists public.field_inquiry_responses (
  id                   uuid primary key default gen_random_uuid(),
  inquiry_id           uuid not null references public.field_inquiries(id) on delete cascade,
  question_id          uuid not null references public.field_inquiry_questions(id) on delete cascade,
  submitted_by         uuid not null references public.users(fid) on delete cascade,
  submitted_by_role    text not null check (submitted_by_role in ('farmer','operator','admin')),
  selected_answer      text not null check (selected_answer in ('Yes','No','Not sure','Not applicable')),
  additional_notes     text,
  inspection_latitude  double precision,
  inspection_longitude double precision,
  device_metadata      jsonb not null default '{}'::jsonb,
  version              int not null default 1,
  is_latest            boolean not null default true,
  submitted_at         timestamptz not null default now()
);

create index if not exists idx_inquiry_responses_inquiry on public.field_inquiry_responses(inquiry_id);
create index if not exists idx_inquiry_responses_question on public.field_inquiry_responses(question_id, submitted_by_role);

-- =========================
-- 5. FIELD INQUIRY ATTACHMENTS
-- =========================
create table if not exists public.field_inquiry_attachments (
  id             uuid primary key default gen_random_uuid(),
  inquiry_id     uuid not null references public.field_inquiries(id) on delete cascade,
  response_id    uuid references public.field_inquiry_responses(id) on delete set null,
  uploaded_by    uuid not null references public.users(fid) on delete cascade,
  storage_bucket text not null default 'inquiry-attachments',
  storage_path   text not null,
  file_type      text not null default 'image',
  caption        text,
  metadata       jsonb not null default '{}'::jsonb,
  created_at     timestamptz not null default now()
);

create index if not exists idx_inquiry_attachments_inquiry on public.field_inquiry_attachments(inquiry_id);

-- =========================
-- 6. FIELD INQUIRY ASSIGNMENTS
-- =========================
create table if not exists public.field_inquiry_assignments (
  id                uuid primary key default gen_random_uuid(),
  inquiry_id        uuid not null references public.field_inquiries(id) on delete cascade,
  assigned_user_id  uuid not null references public.users(fid) on delete cascade,
  assigned_by       uuid references public.users(fid) on delete set null,
  assigned_at       timestamptz not null default now(),
  assignment_status text not null default 'active' check (assignment_status in (
                      'active','reassigned','completed','cancelled'
                    ))
);

create index if not exists idx_inquiry_assignments_inquiry on public.field_inquiry_assignments(inquiry_id);
create index if not exists idx_inquiry_assignments_user on public.field_inquiry_assignments(assigned_user_id);

-- =========================
-- 7. FIELD INQUIRY AUDIT LOGS (IMMUTABLE)
-- =========================
create table if not exists public.field_inquiry_audit_logs (
  id                uuid primary key default gen_random_uuid(),
  inquiry_id        uuid not null references public.field_inquiries(id) on delete cascade,
  actor_id          uuid references public.users(fid) on delete set null,
  actor_role        text not null,
  action_type       text not null,
  old_value         jsonb,
  new_value         jsonb,
  event_source      text not null check (event_source in ('ai','farmer','operator','admin','system')),
  related_entity_id text,
  reason            text,
  request_id        text,
  created_at        timestamptz not null default now()
);

create index if not exists idx_inquiry_audit_inquiry on public.field_inquiry_audit_logs(inquiry_id, created_at);

create or replace function public.prevent_inquiry_audit_mutation()
returns trigger
language plpgsql
as $$
begin
  raise exception 'field_inquiry_audit_logs is immutable and cannot be updated or deleted';
end;
$$;

drop trigger if exists trg_prevent_inquiry_audit_update_delete on public.field_inquiry_audit_logs;
create trigger trg_prevent_inquiry_audit_update_delete
  before update or delete on public.field_inquiry_audit_logs
  for each row execute function public.prevent_inquiry_audit_mutation();

-- =========================
-- 8. UPDATED_AT TRIGGER & RLS
-- =========================
create or replace function public.touch_field_inquiry_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists trg_touch_field_inquiries on public.field_inquiries;
create trigger trg_touch_field_inquiries
  before update on public.field_inquiries
  for each row execute function public.touch_field_inquiry_updated_at();

alter table public.field_inquiries enable row level security;
alter table public.field_inquiry_evidence enable row level security;
alter table public.field_inquiry_questions enable row level security;
alter table public.field_inquiry_responses enable row level security;
alter table public.field_inquiry_attachments enable row level security;
alter table public.field_inquiry_assignments enable row level security;
alter table public.field_inquiry_audit_logs enable row level security;

do $$
declare r record;
begin
  for r in select schemaname, tablename, policyname from pg_policies
           where schemaname = 'public'
             and tablename in (
               'field_inquiries','field_inquiry_evidence','field_inquiry_questions',
               'field_inquiry_responses','field_inquiry_attachments',
               'field_inquiry_assignments','field_inquiry_audit_logs'
             )
  loop
    execute format('drop policy if exists %I on %I.%I', r.policyname, r.schemaname, r.tablename);
  end loop;
end $$;

revoke all on table public.field_inquiries from anon, authenticated;
revoke all on table public.field_inquiry_evidence from anon, authenticated;
revoke all on table public.field_inquiry_questions from anon, authenticated;
revoke all on table public.field_inquiry_responses from anon, authenticated;
revoke all on table public.field_inquiry_attachments from anon, authenticated;
revoke all on table public.field_inquiry_assignments from anon, authenticated;
revoke all on table public.field_inquiry_audit_logs from anon, authenticated;

-- Private storage bucket for inquiry inspection photos/attachments
insert into storage.buckets (id, name, public)
values ('inquiry-attachments', 'inquiry-attachments', false)
on conflict (id) do update set public = false;
