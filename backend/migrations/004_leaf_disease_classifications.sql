-- AgriVyaan migration 004: close-up leaf disease classifications
-- Idempotent. Safe to run more than once in the Supabase SQL editor.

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

do $$
declare r record;
begin
  for r in select schemaname, tablename, policyname from pg_policies
           where schemaname = 'public'
             and tablename = 'leaf_disease_classifications'
  loop
    execute format('drop policy if exists %I on %I.%I', r.policyname, r.schemaname, r.tablename);
  end loop;
end $$;

revoke all on table public.leaf_disease_classifications from anon, authenticated;
