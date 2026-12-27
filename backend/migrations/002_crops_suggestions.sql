-- AgriVyaan migration 002: crops, suggestions, soil report fields, updated_at
-- Safe to run more than once in the Supabase SQL editor.

-- =========================
-- FIELDS: updated_at support
-- =========================
alter table public.fields add column if not exists updated_at timestamptz default now();

-- =========================
-- SOIL HEALTH: report image + analysis result
-- =========================
alter table public.soil_health add column if not exists image_url text;
alter table public.soil_health add column if not exists analysis_result jsonb;
alter table public.soil_health add column if not exists updated_at timestamptz default now();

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
-- ROW LEVEL SECURITY
-- The backend uses the service-role key server-side and enforces ownership
-- in application code. Direct anon/authenticated table access stays blocked.
-- =========================
alter table public.crops enable row level security;
alter table public.suggestions enable row level security;

do $$
declare r record;
begin
  for r in select schemaname, tablename, policyname from pg_policies
           where schemaname='public' and tablename in ('crops','suggestions')
  loop
    execute format('drop policy if exists %I on %I.%I', r.policyname, r.schemaname, r.tablename);
  end loop;
end $$;

revoke all on table public.crops from anon, authenticated;
revoke all on table public.suggestions from anon, authenticated;
