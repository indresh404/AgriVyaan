-- AgriVyaan Backend - Full Schema (single file, run as-is)
-- Simple schema. Creates tables from scratch.
-- Run in Supabase SQL editor (as postgres/service role).

create extension if not exists pgcrypto;

-- Drop old tables if you want a clean reset (uncomment if needed)
-- drop table if exists public.pending_actions cascade;
-- drop table if exists public.reports cascade;
-- drop table if exists public.crop_memory cascade;
-- drop table if exists public.scans cascade;
-- drop table if exists public.soil_health cascade;
-- drop table if exists public.bookings cascade;
-- drop table if exists public.fields cascade;
-- drop table if exists public.users cascade;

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
  created_at timestamptz default now()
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
  is_verified boolean default false,
  created_at timestamptz default now()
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

-- drop any existing permissive policies
do $$
declare r record;
begin
  for r in select schemaname, tablename, policyname from pg_policies
           where schemaname='public' and tablename in ('users','fields','soil_health','bookings','scans','crop_memory','reports','pending_actions')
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

-- =========================
-- SEED DATA (1-2 users, field, soil health card)
-- Password/PIN for all demo users: 1234
-- pin_hash below is bcrypt hash for "1234" (cost 12). Replace if you want.
-- =========================
insert into public.users (fid, name, phone_no, pin_hash, role, language, village, district, state)
values
  ('11111111-1111-1111-1111-111111111111', 'Demo Farmer', '9000000001', '$2b$12$In7x6dYFhQSEMQvLsg7cUOTkrudhOZiv6G0UmdmCy2b8awPPO7ueu', 'farmer', 'mr', 'Junnar', 'Pune', 'Maharashtra'),
  ('22222222-2222-2222-2222-222222222222', 'Demo Operator', '9000000002', '$2b$12$In7x6dYFhQSEMQvLsg7cUOTkrudhOZiv6G0UmdmCy2b8awPPO7ueu', 'operator', 'en', 'Pune', 'Pune', 'Maharashtra')
on conflict (phone_no) do nothing;

insert into public.fields (fid, name, lat, long, area_ha, crop_type, variety, planting_date, h3_index)
values
  ('11111111-1111-1111-1111-111111111111', 'North Potato Plot', 18.5204, 73.8567, 1.2, 'potato', 'Kufri Jyoti', '2026-11-01', null),
  ('11111111-1111-1111-1111-111111111111', 'East Potato Plot', 18.5304, 73.8667, 0.8, 'potato', 'Kufri Pukhraj', '2026-11-10', null)
on conflict do nothing;

insert into public.soil_health (fieldid, fid, ph, nitrogen, phosphorus, potassium, organic_carbon, source, raw_text, is_verified)
select 1, '11111111-1111-1111-1111-111111111111', 6.5, 120, 45, 80, 0.6, 'manual', 'Demo soil health card', true
where exists (select 1 from public.fields where fieldid=1);

insert into public.bookings (fid, fieldid, preferred_date, preferred_time_slot, service_type, status, notes)
select '11111111-1111-1111-1111-111111111111', 1, current_date + interval '2 day', 'morning', 'scan', 'Pending', 'Demo booking'
where exists (select 1 from public.fields where fieldid=1);

