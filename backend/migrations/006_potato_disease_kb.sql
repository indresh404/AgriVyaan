-- AgriVyaan migration 006: Potato Disease Knowledge Base (Early Blight + Late Blight)
-- Idempotent. Safe to run more than once in the Supabase SQL editor.
--
-- Security model: RLS enabled, anon/authenticated revoked. All access is
-- mediated through the FastAPI backend using the Supabase service-role key.

-- =========================
-- 1. CROP DISEASE KNOWLEDGE
-- =========================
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

create index if not exists idx_disease_kb_crop on public.crop_disease_knowledge(crop_name);
create index if not exists idx_disease_kb_slug on public.crop_disease_knowledge(slug);

-- =========================
-- 2. CROP DISEASE SOURCES
-- =========================
create table if not exists public.crop_disease_sources (
  id                   uuid primary key default gen_random_uuid(),
  disease_knowledge_id uuid not null references public.crop_disease_knowledge(id) on delete cascade,
  organisation         text not null,
  source_title         text not null,
  source_url           text not null,
  source_type          text not null default 'university_extension'
                         check (source_type in ('university_extension','icar_cpri','cibrc','ppqs','state_au','other')),
  publication_date     date,
  retrieved_at         timestamptz not null default now(),
  verified_at          timestamptz,
  reliability_status   text not null default 'source_reported'
                         check (reliability_status in ('source_reported','needs_review','verified','outdated','not_available')),
  is_current           boolean not null default true,
  regional_notes       text,
  notes                text,
  unique (disease_knowledge_id, source_url)
);

create index if not exists idx_disease_sources_kb on public.crop_disease_sources(disease_knowledge_id);

-- =========================
-- 3. CROP DISEASE CHEMICAL GUIDANCE (STRICTLY SEPARATE APPROVAL)
-- =========================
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
  verification_status          text not null default 'needs_verification'
                                 check (verification_status in ('needs_verification','verified','outdated','rejected')),
  is_legacy_reference          boolean not null default true,
  last_verified_at             timestamptz,
  regional_applicability       text,
  notes                        text,
  created_at                   timestamptz not null default now(),
  unique (disease_knowledge_id, active_ingredient, is_legacy_reference)
);

create index if not exists idx_disease_chem_kb on public.crop_disease_chemical_guidance(disease_knowledge_id);

-- =========================
-- 4. RLS & PERMISSIONS
-- =========================
alter table public.crop_disease_knowledge enable row level security;
alter table public.crop_disease_sources enable row level security;
alter table public.crop_disease_chemical_guidance enable row level security;

do $$
declare r record;
begin
  for r in select schemaname, tablename, policyname from pg_policies
           where schemaname = 'public'
             and tablename in ('crop_disease_knowledge','crop_disease_sources','crop_disease_chemical_guidance')
  loop
    execute format('drop policy if exists %I on %I.%I', r.policyname, r.schemaname, r.tablename);
  end loop;
end $$;

revoke all on table public.crop_disease_knowledge from anon, authenticated;
revoke all on table public.crop_disease_sources from anon, authenticated;
revoke all on table public.crop_disease_chemical_guidance from anon, authenticated;

-- =========================
-- 5. IDEMPOTENT INITIAL SEED (TNAU ONLY — EARLY BLIGHT & LATE BLIGHT)
-- =========================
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
