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
