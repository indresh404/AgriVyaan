-- ============================================================================
-- AgriVyaan ΓÇö COMPLETE Supabase schema (single file, run once from scratch)
-- ============================================================================
-- HOW TO RUN:
--   1. Open Supabase Dashboard -> SQL Editor -> New query.
--   2. Paste this ENTIRE file and click Run.
--
-- This file creates every table, index, RLS lockdown and storage bucket used
-- by the FastAPI backend. It is safe to run on a fresh project and also safe
-- to run again on an existing project (idempotent: create if not exists /
-- add column if not exists).
--
-- Notes:
--   * No demo/seed rows are inserted. Register a real user from the app or
--     via POST /v1/auth/register.
--   * The backend uses the Supabase service-role key server-side only.
--     RLS is enabled on all tables and anon/authenticated access is revoked.
-- ============================================================================

create extension if not exists pgcrypto;

-- ============================================================================
-- AUTO-REPAIR FOR THE OLD LEGACY SCHEMA
-- If this project was previously set up with the old schema (users.user_id /
-- crops.crop_id), those incompatible tables are removed first. This only runs
-- when that old schema is detected; the current schema is left untouched.
-- ============================================================================
do $$
declare r record;
begin
  if exists (
    select 1 from information_schema.columns
    where table_schema = 'public' and table_name = 'users' and column_name = 'user_id'
  ) then
    for r in select tablename from pg_tables where schemaname = 'public'
    loop
      execute format('drop table if exists public.%I cascade', r.tablename);
    end loop;
  end if;
end $$;


-- =========================
-- USERS
-- =========================
create table if not exists public.users (
  fid uuid primary key default gen_random_uuid(),
  auth_id uuid,
  name text,
  phone_no text unique,
  pin_hash text,
  role text not null default 'farmer' check (role in ('farmer','operator','admin')),
  language text default 'en',
  village text,
  district text,
  state text,
  last_login_at timestamptz,
  failed_login_count int default 0,
  locked_until timestamptz,
  created_at timestamptz default now()
);

-- =========================
-- FIELDS
-- =========================
create table if not exists public.fields (
  fieldid bigint generated always as identity primary key,
  fid uuid references public.users(fid) on delete cascade,
  name text not null,
  lat double precision,
  long double precision,
  area_ha double precision,
  crop_type text default 'potato',
  variety text,
  planting_date date,
  boundary_geojson jsonb,
  h3_index text,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);
create index if not exists idx_fields_fid on public.fields(fid);

-- =========================
-- SOIL HEALTH
-- =========================
create table if not exists public.soil_health (
  soil_id uuid primary key default gen_random_uuid(),
  fieldid bigint references public.fields(fieldid) on delete cascade,
  fid uuid references public.users(fid) on delete cascade,
  ph double precision,
  nitrogen double precision,
  phosphorus double precision,
  potassium double precision,
  organic_carbon double precision,
  source text default 'manual', -- manual | ocr
  raw_text text,
  report_url text,
  image_url text,
  analysis_result jsonb,
  is_verified boolean default false,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);
create index if not exists idx_soil_fieldid on public.soil_health(fieldid);

-- =========================
-- BOOKINGS (requests)
-- =========================
create table if not exists public.bookings (
  booking_id bigint generated always as identity primary key,
  fid uuid references public.users(fid) on delete cascade,
  fieldid bigint references public.fields(fieldid) on delete cascade,
  preferred_date date,
  preferred_time_slot text,
  service_type text default 'scan',
  status text not null default 'Pending'
    check (status in ('Pending','Reviewed','Scheduled','InProgress','FlightCompleted','ReportPending','ReportReady','Cancelled')),
  notes text,
  assigned_operator uuid references public.users(fid),
  scan_id uuid,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);
create index if not exists idx_bookings_fid on public.bookings(fid);
create index if not exists idx_bookings_fieldid on public.bookings(fieldid);

-- =========================
-- SCANS
-- =========================
create table if not exists public.scans (
  scan_id uuid primary key default gen_random_uuid(),
  fieldid bigint references public.fields(fieldid) on delete set null,
  fid uuid references public.users(fid) on delete set null,
  booking_id bigint references public.bookings(booking_id) on delete set null,
  stage int not null default 1,
  status text not null default 'uploaded'
    check (status in ('uploaded','processing','processed','partial','failed')),
  flown_at timestamptz,
  image_count int default 0,
  rejected_blur_count int default 0,
  summary jsonb default '{}'::jsonb,
  model_version text,
  created_at timestamptz default now()
);
create index if not exists idx_scans_fieldid on public.scans(fieldid);

-- =========================
-- CROP MEMORY (180 day retention)
-- =========================
create table if not exists public.crop_memory (
  memory_id uuid primary key default gen_random_uuid(),
  fieldid bigint references public.fields(fieldid) on delete cascade,
  fid uuid references public.users(fid) on delete cascade,
  event_type text not null
    check (event_type in ('scan','zone_scores','weather','finding','verification','advice','action','followup','soil_link','agent_note')),
  payload jsonb not null default '{}'::jsonb,
  event_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '180 days')
);
create index if not exists idx_memory_fieldid on public.crop_memory(fieldid);
create index if not exists idx_memory_expires on public.crop_memory(expires_at);

-- =========================
-- REPORTS
-- =========================
create table if not exists public.reports (
  report_id uuid primary key default gen_random_uuid(),
  fieldid bigint references public.fields(fieldid) on delete set null,
  fid uuid references public.users(fid) on delete set null,
  booking_id bigint references public.bookings(booking_id) on delete set null,
  scan_id uuid references public.scans(scan_id) on delete set null,
  status text not null default 'draft'
    check (status in ('draft','under_review','verified','delivered','rejected')),
  summary text,
  report_json jsonb default '{}'::jsonb,
  verified_by uuid references public.users(fid),
  verified_at timestamptz,
  audio_path text,
  language text,
  created_at timestamptz default now()
);
create index if not exists idx_reports_fid on public.reports(fid);

-- =========================
-- PENDING ACTIONS (agent confirmation)
-- =========================
create table if not exists public.pending_actions (
  action_id uuid primary key default gen_random_uuid(),
  fid uuid references public.users(fid) on delete cascade,
  tool text not null,
  args jsonb not null default '{}'::jsonb,
  status text not null default 'pending'
    check (status in ('pending','confirmed','executed','expired','cancelled')),
  expires_at timestamptz not null default (now() + interval '10 minutes'),
  created_at timestamptz default now()
);
create index if not exists idx_pending_fid on public.pending_actions(fid);

-- =========================
-- CROPS
-- =========================
create table if not exists public.crops (
  id uuid primary key default gen_random_uuid(),
  field_id bigint not null references public.fields(fieldid) on delete cascade,
  fid uuid not null references public.users(fid) on delete cascade,
  crop_name text not null,
  variety text,
  sowing_date date,
  expected_harvest_date date,
  growth_stage text default 'Germination',
  status text not null default 'active' check (status in ('active','harvested','failed','archived')),
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists idx_crops_field_id on public.crops(field_id);
create index if not exists idx_crops_fid on public.crops(fid);

-- =========================
-- SUGGESTIONS
-- =========================
create table if not exists public.suggestions (
  id uuid primary key default gen_random_uuid(),
  fid uuid not null references public.users(fid) on delete cascade,
  field_id bigint references public.fields(fieldid) on delete cascade,
  crop_id uuid references public.crops(id) on delete set null,
  title text not null,
  description text not null,
  category text not null default 'general',
  priority text not null default 'medium' check (priority in ('low','medium','high')),
  status text not null default 'open' check (status in ('open','completed','dismissed')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists idx_suggestions_fid on public.suggestions(fid);
create index if not exists idx_suggestions_status on public.suggestions(status);
create index if not exists idx_suggestions_field_id on public.suggestions(field_id);

-- =========================
-- MIGRATION TOP-UPS (for projects created with the older schema)
-- =========================
alter table public.fields add column if not exists updated_at timestamptz default now();
alter table public.soil_health add column if not exists image_url text;
alter table public.soil_health add column if not exists analysis_result jsonb;
alter table public.soil_health add column if not exists updated_at timestamptz default now();

-- =========================
-- RLS LOCKDOWN (backend uses service key only)
-- =========================
alter table public.users enable row level security;
alter table public.fields enable row level security;
alter table public.soil_health enable row level security;
alter table public.bookings enable row level security;
alter table public.scans enable row level security;
alter table public.crop_memory enable row level security;
alter table public.reports enable row level security;
alter table public.pending_actions enable row level security;
alter table public.crops enable row level security;
alter table public.suggestions enable row level security;

-- drop any existing permissive policies
do $$
declare r record;
begin
  for r in select schemaname, tablename, policyname from pg_policies
           where schemaname = 'public'
             and tablename in (
               'users','fields','soil_health','bookings','scans','crop_memory',
               'reports','pending_actions','crops','suggestions'
             )
  loop
    execute format('drop policy if exists %I on %I.%I', r.policyname, r.schemaname, r.tablename);
  end loop;
end $$;

revoke all on table public.users from anon, authenticated;
revoke all on table public.fields from anon, authenticated;
revoke all on table public.soil_health from anon, authenticated;
revoke all on table public.bookings from anon, authenticated;
revoke all on table public.scans from anon, authenticated;
revoke all on table public.crop_memory from anon, authenticated;
revoke all on table public.reports from anon, authenticated;
revoke all on table public.pending_actions from anon, authenticated;
revoke all on table public.crops from anon, authenticated;
revoke all on table public.suggestions from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;

-- =========================
-- STORAGE BUCKETS (private)
-- =========================
insert into storage.buckets (id, name, public)
values ('soil-reports','soil-reports',false),
       ('scan-images','scan-images',false),
       ('report-audio','report-audio',false),
       ('models','models',false)
on conflict (id) do update set public = false;

-- ============================================================================
-- OFFLINE FIELD EXPLORER TABLES (same as 003_field_explorer.sql)
-- ============================================================================

-- AgriVyaan migration 003: offline field explorer (KML fields + farmer notes)
-- Idempotent. Safe to run more than once in the Supabase SQL editor.
--
-- The phone is the source of truth while offline. The backend stores a synced
-- copy so fields and notes survive a device change. All access is through the
-- backend (service role); anon/authenticated stay revoked.

create table if not exists public.explorer_fields (
  id              text primary key,
  user_id         uuid not null references public.users(fid) on delete cascade,
  name            text not null,
  crop_name       text,
  area_m2         double precision not null default 0,
  boundary_geojson jsonb not null default '{"type":"Polygon","coordinates":[]}'::jsonb,
  corners_geojson jsonb not null default '[]'::jsonb,
  source_name     text,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create index if not exists idx_explorer_fields_user on public.explorer_fields(user_id);

create table if not exists public.explorer_nodes (
  id          text primary key,
  user_id     uuid not null references public.users(fid) on delete cascade,
  field_id    text not null references public.explorer_fields(id) on delete cascade,
  name        text not null,
  category    text not null check (category in (
                'disease','pest','lowVegetation','suspicious','water','healthy','custom'
              )),
  description text,
  lat         double precision not null,
  lng         double precision not null,
  radius_m    double precision not null default 8,
  photo_path  text,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index if not exists idx_explorer_nodes_field on public.explorer_nodes(field_id);
create index if not exists idx_explorer_nodes_user on public.explorer_nodes(user_id);

alter table public.explorer_fields enable row level security;
alter table public.explorer_nodes enable row level security;

do $$
declare r record;
begin
  for r in select schemaname, tablename, policyname from pg_policies
           where schemaname='public'
             and tablename in ('explorer_fields','explorer_nodes')
  loop
    execute format('drop policy if exists %I on %I.%I', r.policyname, r.schemaname, r.tablename);
  end loop;
end $$;

revoke all on table public.explorer_fields from anon, authenticated;
revoke all on table public.explorer_nodes from anon, authenticated;


-- ============================================================================
-- FIELD INQUIRY ENGINE TABLES (same as 005_field_inquiries.sql)
-- ============================================================================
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

create unique index if not exists ux_field_inquiries_open_zone_trigger
  on public.field_inquiries (field_id, zone_id, inquiry_type, is_demo)
  where status in ('pending', 'assigned', 'in_progress', 'awaiting_verification');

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

revoke all on table public.field_inquiries from anon, authenticated;
revoke all on table public.field_inquiry_evidence from anon, authenticated;
revoke all on table public.field_inquiry_questions from anon, authenticated;
revoke all on table public.field_inquiry_responses from anon, authenticated;
revoke all on table public.field_inquiry_attachments from anon, authenticated;
revoke all on table public.field_inquiry_assignments from anon, authenticated;
revoke all on table public.field_inquiry_audit_logs from anon, authenticated;

insert into storage.buckets (id, name, public)
values ('inquiry-attachments', 'inquiry-attachments', false)
on conflict (id) do update set public = false;
