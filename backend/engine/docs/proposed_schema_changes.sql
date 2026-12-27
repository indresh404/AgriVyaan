-- Proposed Supabase Postgres schema changes for AgriVyaan engine sync,
-- human verification, and tamper-evident audit trail.
-- Per project rules, backend/migrations/ is NOT modified without approval.

-- 1. Extend users role check to allow 'expert' / 'lab' roles
-- alter table public.users drop constraint if exists users_role_check;
-- alter table public.users add constraint users_role_check
--   check (role in ('farmer','operator','expert','lab','admin'));

-- 2. Findings table (mirrors local SQLite findings + verification columns)
create table if not exists public.findings (
  finding_id uuid primary key default gen_random_uuid(),
  scan_id uuid references public.scans(scan_id) on delete cascade,
  crop_id uuid references public.crops(id) on delete cascade,
  zone_id text,
  area_id text,
  kind text not null,
  label text,
  score double precision,
  lng double precision,
  lat double precision,
  geometry jsonb,
  evidence jsonb default '{}'::jsonb,
  operator_status text not null default 'pending'
    check (operator_status in ('pending','accepted_possible','rejected','needs_expert','expert_confirmed')),
  reject_reason text
    check (reject_reason is null or reject_reason in ('shadow','soil','healthy leaf','water','path or object','other')),
  origin text not null default 'captured',
  created_at timestamptz not null default now()
);
create index if not exists idx_findings_scan on public.findings(scan_id);

-- 3. Append-only verification decisions
create table if not exists public.verifications (
  verification_id uuid primary key default gen_random_uuid(),
  scan_id uuid references public.scans(scan_id) on delete cascade,
  finding_id uuid references public.findings(finding_id) on delete set null,
  target_type text not null check (target_type in ('spot','closeup')),
  target_id text not null,
  operator_status text not null
    check (operator_status in ('pending','accepted_possible','rejected','needs_expert','expert_confirmed')),
  reject_reason text
    check (reject_reason is null or reject_reason in ('shadow','soil','healthy leaf','water','path or object','other')),
  note text,
  actor_name text,
  actor_role text not null check (actor_role in ('operator','expert','lab','admin')),
  actor_user_id uuid references public.users(fid),
  created_at timestamptz not null default now()
);
create index if not exists idx_verifications_scan on public.verifications(scan_id, target_type, target_id);

-- 4. Append-only hash-chained audit events
create table if not exists public.audit_events (
  event_id uuid primary key,
  ts timestamptz not null,
  actor_name text,
  actor_role text,
  actor_user_id uuid references public.users(fid),
  action text not null,
  entity text not null,
  entity_id text not null,
  details_json jsonb not null default '{}'::jsonb,
  prev_hash text not null,
  hash text not null
);

-- 5. Private storage buckets (add proofs, soil-cards, report-files if missing)
insert into storage.buckets (id, name, public)
values ('proofs','proofs',false),
       ('soil-cards','soil-cards',false),
       ('report-files','report-files',false)
on conflict (id) do update set public = false;
