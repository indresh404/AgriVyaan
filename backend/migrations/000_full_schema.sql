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


-- ============================================================================
-- POTATO DISEASE KNOWLEDGE BASE (same as 006_potato_disease_kb.sql)
-- ============================================================================
create table if not exists public.crop_disease_knowledge (
  id                        uuid primary key default gen_random_uuid(),
  crop_name                 text not null,
  disease_name              text not null,
  slug                      text not null unique,
  scientific_name           text not null,
  disease_type              text not null default 'fungal_or_oomycete',
  short_description         text not null,
  symptoms                  jsonb not null default '[]'::jsonb,
  pathogen_survival_spread  jsonb not null default '[]'::jsonb,
  favourable_conditions     jsonb not null default '{}'::jsonb,
  prevention                jsonb not null default '[]'::jsonb,
  non_chemical_management   jsonb not null default '[]'::jsonb,
  chemical_management_notes jsonb not null default '{}'::jsonb,
  source_status             text not null default 'source_reported'
                              check (source_status in ('source_reported','needs_review','verified','outdated','not_available')),
  verification_status       text not null default 'needs_review'
                              check (verification_status in ('source_reported','needs_review','verified','outdated','not_available')),
  regional_applicability    text not null default 'Tamil Nadu / India (TNAU reference; verify locally)',
  created_at                timestamptz not null default now(),
  updated_at                timestamptz not null default now(),
  last_reviewed_at          timestamptz,
  unique (crop_name, disease_name)
);

create table if not exists public.crop_disease_sources (
  id                   uuid primary key default gen_random_uuid(),
  disease_knowledge_id uuid not null references public.crop_disease_knowledge(id) on delete cascade,
  organisation         text not null,
  source_title         text not null,
  source_url           text not null,
  source_type          text not null default 'university_extension',
  publication_date     date,
  retrieved_at         timestamptz not null default now(),
  verified_at          timestamptz,
  reliability_status   text not null default 'source_reported',
  is_current           boolean not null default true,
  regional_notes       text,
  notes                text,
  unique (disease_knowledge_id, source_url)
);

create table if not exists public.crop_disease_chemical_guidance (
  id                           uuid primary key default gen_random_uuid(),
  disease_knowledge_id         uuid not null references public.crop_disease_knowledge(id) on delete cascade,
  active_ingredient            text not null,
  formulation                  text,
  registered_crop              text not null default 'Potato',
  registered_disease_or_target text not null,
  approved_application_method  text,
  label_directions             text,
  pre_harvest_interval         text,
  re_entry_interval            text,
  safety_precautions           text,
  registration_reference       text,
  source_url                   text,
  verification_status          text not null default 'needs_verification',
  is_legacy_reference          boolean not null default true,
  last_verified_at             timestamptz,
  regional_applicability       text,
  notes                        text,
  created_at                   timestamptz not null default now(),
  unique (disease_knowledge_id, active_ingredient, is_legacy_reference)
);

alter table public.crop_disease_knowledge enable row level security;
alter table public.crop_disease_sources enable row level security;
alter table public.crop_disease_chemical_guidance enable row level security;

revoke all on table public.crop_disease_knowledge from anon, authenticated;
revoke all on table public.crop_disease_sources from anon, authenticated;
revoke all on table public.crop_disease_chemical_guidance from anon, authenticated;


-- ============================================================================
-- LEAF DISEASE CLASSIFICATIONS (same as 004_leaf_disease_classifications.sql)
-- ============================================================================
create table if not exists public.leaf_disease_classifications (
  id                  uuid primary key default gen_random_uuid(),
  field_id            bigint references public.fields(fieldid) on delete cascade,
  aoi_id              text,
  image_storage_path  text,
  crop_type           text not null default 'potato',
  model_id            text not null,
  model_revision      text,
  predicted_class     text,
  model_score         double precision,
  class_scores        jsonb not null default '[]'::jsonb,
  quality_status      text not null default 'passed',
  inference_status    text not null default 'not_performed',
  verification_status text not null default 'pending'
    check (verification_status in ('pending','verified','rejected','needs_further_inspection')),
  verified_by         uuid references public.users(fid),
  verified_at         timestamptz,
  verification_notes  text,
  capture_timestamp   timestamptz,
  latitude            double precision,
  longitude           double precision,
  created_at          timestamptz not null default now()
);

create index if not exists idx_leaf_disease_field on public.leaf_disease_classifications(field_id);
create index if not exists idx_leaf_disease_aoi on public.leaf_disease_classifications(aoi_id);

alter table public.leaf_disease_classifications enable row level security;
revoke all on table public.leaf_disease_classifications from anon, authenticated;

-- ============================================================================
-- POTATO DISEASE KB INDEXES & INITIAL SEED (TNAU Early Blight + Late Blight)
-- ============================================================================
create index if not exists idx_disease_kb_crop on public.crop_disease_knowledge(crop_name);
create index if not exists idx_disease_kb_slug on public.crop_disease_knowledge(slug);
create index if not exists idx_disease_sources_kb on public.crop_disease_sources(disease_knowledge_id);
create index if not exists idx_disease_chem_kb on public.crop_disease_chemical_guidance(disease_knowledge_id);

with eb as (
  insert into public.crop_disease_knowledge (
    crop_name, disease_name, slug, scientific_name, disease_type, short_description,
    symptoms, pathogen_survival_spread, favourable_conditions,
    prevention, non_chemical_management, chemical_management_notes,
    source_status, verification_status, regional_applicability, last_reviewed_at
  ) values (
    'Potato',
    'Early Blight',
    'potato-early-blight',
    'Alternaria solani',
    'fungal',
    'Fungal leaf spot disease characterised by brown-black angular or oval lesions with concentric rings.',
    '[
      {"text": "Brown-black necrotic spots on leaves.", "status": "source_reported", "requires_review": false},
      {"text": "Angular or oval lesions.", "status": "source_reported", "requires_review": false},
      {"text": "Concentric rings within lesions.", "status": "source_reported", "requires_review": false},
      {"text": "Multiple spots may merge and spread across leaves.", "status": "source_reported", "requires_review": false},
      {"text": "Shot holes in tubers (source-reported observation; flagged for review, not a definitive diagnostic feature).", "status": "needs_review", "requires_review": true}
    ]'::jsonb,
    '[
      {"text": "Conidia and mycelium may survive in infected soil and crop debris."},
      {"text": "Infected crop debris may act as a source of primary infection."},
      {"text": "Wind can spread conidia."},
      {"text": "Rain and insects may contribute to local spread."}
    ]'::jsonb,
    '{
      "weather_summary": "Dry and warm weather with intermittent rainfall.",
      "temperature_c": {"min": 25, "max": 30, "unit": "°C", "source": "TNAU", "note": "Source-reported favourable range; not proof of infection."},
      "crop_factors": ["Poor plant vigour", "Poorly manured crops (mentioned in TNAU source)"],
      "disclaimer": "These conditions can favour disease development. They do not confirm that the disease is present."
    }'::jsonb,
    '[
      {"text": "Use disease-free seed tubers.", "status": "source_reported"},
      {"text": "Remove and destroy infected plant debris.", "status": "source_reported"}
    ]'::jsonb,
    '[
      {"text": "Field sanitation: remove and destroy infected plant debris after harvest.", "status": "source_reported"},
      {"text": "Maintain balanced crop nutrition and plant vigour.", "status": "source_reported"},
      {"text": "Resistant variety Kufri Sindhuri (source-specific to TNAU; requires current regional verification).", "status": "needs_review"}
    ]'::jsonb,
    '{
      "status": "needs_verification",
      "message": "Chemical recommendations are currently unavailable. Historical TNAU mentions require current CIBRC/ICAR-CPRI registration verification before use."
    }'::jsonb,
    'source_reported',
    'needs_review',
    'TNAU Agritech Portal (verify regionally with State AU / ICAR-CPRI)',
    now()
  )
  on conflict (crop_name, disease_name) do update set
    scientific_name = excluded.scientific_name,
    short_description = excluded.short_description,
    symptoms = excluded.symptoms,
    pathogen_survival_spread = excluded.pathogen_survival_spread,
    favourable_conditions = excluded.favourable_conditions,
    prevention = excluded.prevention,
    non_chemical_management = excluded.non_chemical_management,
    chemical_management_notes = excluded.chemical_management_notes,
    updated_at = now()
  returning id
),
lb as (
  insert into public.crop_disease_knowledge (
    crop_name, disease_name, slug, scientific_name, disease_type, short_description,
    symptoms, pathogen_survival_spread, favourable_conditions,
    prevention, non_chemical_management, chemical_management_notes,
    source_status, verification_status, regional_applicability, last_reviewed_at
  ) values (
    'Potato',
    'Late Blight',
    'potato-late-blight',
    'Phytophthora infestans',
    'oomycete',
    'Fast-spreading oomycete disease causing water-soaked leaf lesions, dark stem collapse, and tuber rot.',
    '[
      {"text": "Water-soaked spots on leaves.", "status": "source_reported", "requires_review": false},
      {"text": "Spots enlarge and become purple-brown and eventually dark or black.", "status": "source_reported", "requires_review": false},
      {"text": "White growth may appear on the underside of leaves.", "status": "source_reported", "requires_review": false},
      {"text": "Infection may spread to petioles, rachis and stems.", "status": "source_reported", "requires_review": false},
      {"text": "Stem infection may cause breakage and plant collapse.", "status": "source_reported", "requires_review": false},
      {"text": "Tubers may develop purplish-brown spots.", "status": "source_reported", "requires_review": false},
      {"text": "Internal tuber tissue may show rusty-brown necrosis.", "status": "source_reported", "requires_review": false}
    ]'::jsonb,
    '[
      {"text": "Infected tubers and infected soil may contribute to primary infection."},
      {"text": "Infected tubers can carry infection between crop cycles."},
      {"text": "Airborne sporangia contribute to disease spread."}
    ]'::jsonb,
    '{
      "weather_summary": "Cloudiness before rainfall, rainfall and subsequent wet conditions.",
      "relative_humidity_pct": {"min": 90, "unit": "%", "source": "TNAU", "note": "Source-reported observation; not a universal diagnostic threshold."},
      "temperature_c": {"min": 10, "max": 25, "night_c": 10, "unit": "°C", "source": "TNAU", "note": "Source-reported favourable range; not proof of infection."},
      "disclaimer": "These conditions can favour disease development. They do not confirm that the disease is present."
    }'::jsonb,
    '[
      {"text": "Use disease-free planting material.", "status": "source_reported"},
      {"text": "Avoid tuber injuries during harvesting.", "status": "source_reported"},
      {"text": "Avoid storing visibly infected tubers.", "status": "source_reported"}
    ]'::jsonb,
    '[
      {"text": "Use certified disease-free seed tubers and rogue volunteer plants.", "status": "source_reported"},
      {"text": "Avoid harvesting in wet conditions and discard visibly infected tubers before storage.", "status": "source_reported"},
      {"text": "Historical resistant variety recommendations from TNAU require current regional verification.", "status": "needs_review"}
    ]'::jsonb,
    '{
      "status": "needs_verification",
      "message": "Chemical recommendations are currently unavailable. Historical TNAU mentions require current CIBRC/ICAR-CPRI registration verification before use."
    }'::jsonb,
    'source_reported',
    'needs_review',
    'TNAU Agritech Portal (verify regionally with State AU / ICAR-CPRI)',
    now()
  )
  on conflict (crop_name, disease_name) do update set
    scientific_name = excluded.scientific_name,
    short_description = excluded.short_description,
    symptoms = excluded.symptoms,
    pathogen_survival_spread = excluded.pathogen_survival_spread,
    favourable_conditions = excluded.favourable_conditions,
    prevention = excluded.prevention,
    non_chemical_management = excluded.non_chemical_management,
    chemical_management_notes = excluded.chemical_management_notes,
    updated_at = now()
  returning id
),
src_eb as (
  insert into public.crop_disease_sources (
    disease_knowledge_id, organisation, source_title, source_url, source_type,
    reliability_status, is_current, regional_notes, notes
  )
  select id,
    'Tamil Nadu Agricultural University (TNAU)',
    'Crop Protection :: Diseases of Potato',
    'https://agritech.tnau.ac.in/crop_protection/potato/potato_1.html',
    'university_extension',
    'source_reported',
    true,
    'Reference material from TNAU Agritech Portal; regional recommendations should be cross-checked with ICAR-CPRI / local State AU.',
    'Initial structured extraction. Variety (Kufri Sindhuri) and legacy fungicide mentions preserved separately as unverified.'
  from eb
  on conflict (disease_knowledge_id, source_url) do nothing
),
src_lb as (
  insert into public.crop_disease_sources (
    disease_knowledge_id, organisation, source_title, source_url, source_type,
    reliability_status, is_current, regional_notes, notes
  )
  select id,
    'Tamil Nadu Agricultural University (TNAU)',
    'Crop Protection :: Diseases of Potato',
    'https://agritech.tnau.ac.in/crop_protection/potato/potato_1.html',
    'university_extension',
    'source_reported',
    true,
    'Reference material from TNAU Agritech Portal; regional recommendations should be cross-checked with ICAR-CPRI / local State AU.',
    'Initial structured extraction. Legacy chemical mentions preserved separately as unverified.'
  from lb
  on conflict (disease_knowledge_id, source_url) do nothing
),
chem_eb as (
  insert into public.crop_disease_chemical_guidance (
    disease_knowledge_id, active_ingredient, registered_crop, registered_disease_or_target,
    source_url, verification_status, is_legacy_reference, notes
  )
  select id, ai, 'Potato', 'Early Blight (legacy TNAU mention)',
    'https://agritech.tnau.ac.in/crop_protection/potato/potato_1.html',
    'needs_verification', true,
    'Historical reference only — Needs verification against CIBRC/PPQS/ICAR-CPRI before recommending for application.'
  from eb, unnest(array['Zineb','Captan','Mancozeb']) as ai
  on conflict (disease_knowledge_id, active_ingredient, is_legacy_reference) do nothing
)
insert into public.crop_disease_chemical_guidance (
  disease_knowledge_id, active_ingredient, registered_crop, registered_disease_or_target,
  source_url, verification_status, is_legacy_reference, notes
)
select id, ai, 'Potato', 'Late Blight (legacy TNAU mention)',
  'https://agritech.tnau.ac.in/crop_protection/potato/potato_1.html',
  'needs_verification', true,
  'Historical reference only — Needs verification against CIBRC/PPQS/ICAR-CPRI before recommending for application.'
from lb, unnest(array['Zineb','Mancozeb']) as ai
on conflict (disease_knowledge_id, active_ingredient, is_legacy_reference) do nothing;
