-- AgriVyaan Seed Data (run once in Supabase SQL Editor after 000_full_schema.sql)
-- Idempotent: uses fixed UUIDs and ON CONFLICT DO NOTHING / DO UPDATE.

-- =========================
-- 1. USERS (Farmers, Operator, Admin)
-- =========================
insert into public.users (fid, name, phone_no, role, language, village, district, state)
values
  ('11111111-1111-1111-1111-111111111111', 'Monish Patil',   '9822048112', 'farmer',   'en', 'Ambegaon', 'Pune',   'Maharashtra'),
  ('22222222-2222-2222-2222-222222222222', 'Sunita Deshmukh','9765420831', 'farmer',   'mr', 'Sinnar',   'Nashik', 'Maharashtra'),
  ('33333333-3333-3333-3333-333333333333', 'Rajesh Kumar',   '9890177320', 'operator', 'hi', 'Manchar',  'Pune',   'Maharashtra'),
  ('44444444-4444-4444-4444-444444444444', 'Dr. Kavita Rao', '9422761149', 'admin',    'en', 'Pune',     'Pune',   'Maharashtra')
on conflict (phone_no) do nothing;

-- =========================
-- 2. FIELDS & CROPS
-- =========================
do $$
declare
  f1 bigint;
  f2 bigint;
  f3 bigint;
  f4 bigint;
  c1 uuid := 'aaaaaaaa-1111-1111-1111-111111111111';
  c2 uuid := 'aaaaaaaa-2222-2222-2222-222222222222';
  c3 uuid := 'aaaaaaaa-3333-3333-3333-333333333333';
  c4 uuid := 'aaaaaaaa-4444-4444-4444-444444444444';
  s1 uuid := 'bbbbbbbb-1111-1111-1111-111111111111';
  s2 uuid := 'bbbbbbbb-2222-2222-2222-222222222222';
  s3 uuid := 'bbbbbbbb-3333-3333-3333-333333333333';
  i1 uuid := 'cccccccc-1111-1111-1111-111111111111';
  i2 uuid := 'cccccccc-2222-2222-2222-222222222222';
  i3 uuid := 'cccccccc-3333-3333-3333-333333333333';
  i4 uuid := 'cccccccc-4444-4444-4444-444444444444';
  q1 uuid := 'dddddddd-1111-1111-1111-111111111111';
  q2 uuid := 'dddddddd-1111-1111-1111-111111111112';
  q3 uuid := 'dddddddd-1111-1111-1111-111111111113';
  q4 uuid := 'dddddddd-2222-2222-2222-222222222221';
  q5 uuid := 'dddddddd-2222-2222-2222-222222222222';
  q6 uuid := 'dddddddd-3333-3333-3333-333333333331';
  q7 uuid := 'dddddddd-3333-3333-3333-333333333332';
  q8 uuid := 'dddddddd-4444-4444-4444-444444444441';
begin
  select fieldid into f1 from public.fields where fid = '11111111-1111-1111-1111-111111111111' and name = 'North Potato Plot' limit 1;
  if f1 is null then
    insert into public.fields (fid, name, lat, long, area_ha, crop_type, variety, planting_date)
    values ('11111111-1111-1111-1111-111111111111', 'North Potato Plot', 19.0762, 73.9514, 1.8, 'Potato', 'Kufri Jyoti', current_date - 42)
    returning fieldid into f1;
  end if;

  select fieldid into f2 from public.fields where fid = '11111111-1111-1111-1111-111111111111' and name = 'South Potato Ridge' limit 1;
  if f2 is null then
    insert into public.fields (fid, name, lat, long, area_ha, crop_type, variety, planting_date)
    values ('11111111-1111-1111-1111-111111111111', 'South Potato Ridge', 19.0748, 73.9531, 1.4, 'Potato', 'Kufri Pukhraj', current_date - 35)
    returning fieldid into f2;
  end if;

  select fieldid into f3 from public.fields where fid = '11111111-1111-1111-1111-111111111111' and name = 'East Terrace Block' limit 1;
  if f3 is null then
    insert into public.fields (fid, name, lat, long, area_ha, crop_type, variety, planting_date)
    values ('11111111-1111-1111-1111-111111111111', 'East Terrace Block', 19.0780, 73.9550, 2.1, 'Potato', 'Kufri Sindhuri', current_date - 50)
    returning fieldid into f3;
  end if;

  select fieldid into f4 from public.fields where fid = '22222222-2222-2222-2222-222222222222' and name = 'Riverbend Potato Plot' limit 1;
  if f4 is null then
    insert into public.fields (fid, name, lat, long, area_ha, crop_type, variety, planting_date)
    values ('22222222-2222-2222-2222-222222222222', 'Riverbend Potato Plot', 19.8452, 73.9981, 1.6, 'Potato', 'Kufri Jyoti', current_date - 38)
    returning fieldid into f4;
  end if;

  -- Crops
  insert into public.crops (id, field_id, fid, crop_name, variety, sowing_date, growth_stage, status)
  values
    (c1, f1, '11111111-1111-1111-1111-111111111111', 'Potato', 'Kufri Jyoti', current_date - 42, 'Tuber Initiation', 'active'),
    (c2, f2, '11111111-1111-1111-1111-111111111111', 'Potato', 'Kufri Pukhraj', current_date - 35, 'Vegetative', 'active'),
    (c3, f3, '11111111-1111-1111-1111-111111111111', 'Potato', 'Kufri Sindhuri', current_date - 50, 'Tuber Bulking', 'active'),
    (c4, f4, '22222222-2222-2222-2222-222222222222', 'Potato', 'Kufri Jyoti', current_date - 38, 'Tuber Initiation', 'active')
  on conflict (id) do nothing;

  -- Soil Health Cards
  insert into public.soil_health (soil_id, fieldid, fid, ph, nitrogen, phosphorus, potassium, organic_carbon, source, is_verified)
  values
    ('eeeeeeee-1111-1111-1111-111111111111', f1, '11111111-1111-1111-1111-111111111111', 6.4, 210, 28, 195, 0.58, 'ocr', true),
    ('eeeeeeee-2222-2222-2222-222222222222', f2, '11111111-1111-1111-1111-111111111111', 6.7, 185, 24, 180, 0.51, 'manual', true),
    ('eeeeeeee-3333-3333-3333-333333333333', f3, '11111111-1111-1111-1111-111111111111', 6.2, 165, 22, 172, 0.46, 'ocr', true)
  on conflict (soil_id) do nothing;

  -- Scans
  insert into public.scans (scan_id, fieldid, fid, stage, status, flown_at, image_count, rejected_blur_count, model_version, summary)
  values
    (s1, f1, '11111111-1111-1111-1111-111111111111', 1, 'processed', now() - interval '3 hours', 18, 1, 'convnext_small_v1',
     '{"zones":[{"zone_id":"B5","anomaly_score":0.72,"canopy_cover":0.54}],"zone_priorities":[{"zone_id":"B5","priority":0.72,"band":"escalate"}]}'::jsonb),
    (s2, f2, '11111111-1111-1111-1111-111111111111', 1, 'processed', now() - interval '1 day', 14, 0, 'convnext_small_v1',
     '{"zones":[{"zone_id":"A3","anomaly_score":0.58,"canopy_cover":0.59}],"zone_priorities":[{"zone_id":"A3","priority":0.58,"band":"review"}]}'::jsonb),
    (s3, f3, '11111111-1111-1111-1111-111111111111', 2, 'processed', now() - interval '2 days', 22, 2, 'convnext_small_v1',
     '{"zones":[{"zone_id":"C2","anomaly_score":0.66,"canopy_cover":0.61}],"zone_priorities":[{"zone_id":"C2","priority":0.66,"band":"review"}]}'::jsonb)
  on conflict (scan_id) do nothing;

  -- Crop Memory (measured scans)
  insert into public.crop_memory (memory_id, fieldid, fid, event_type, payload, event_at)
  values
    ('ffffffff-1111-1111-1111-111111111111', f1, '11111111-1111-1111-1111-111111111111', 'zone_scores',
     '{"origin":"captured","zone_priorities":[{"zone_id":"B5","priority":0.61,"band":"review"}]}'::jsonb, now() - interval '7 days'),
    ('ffffffff-2222-2222-2222-222222222222', f3, '11111111-1111-1111-1111-111111111111', 'zone_scores',
     '{"origin":"captured","zone_priorities":[{"zone_id":"C2","priority":0.64,"band":"review"}]}'::jsonb, now() - interval '10 days')
  on conflict (memory_id) do nothing;

  -- Leaf Disease Classifications
  insert into public.leaf_disease_classifications (
    id, field_id, aoi_id, crop_type, model_id, predicted_class, model_score,
    class_scores, quality_status, inference_status, verification_status, latitude, longitude
  ) values
    ('12121212-1111-1111-1111-111111111111', f1, 'B5', 'potato', 'ixrbhii/potato-disease-convnext', 'Early Blight', 0.41,
     '[{"label":"Early Blight","score":0.41},{"label":"Healthy","score":0.34},{"label":"Late Blight","score":0.25}]'::jsonb,
     'passed', 'uncertain', 'pending', 19.0764, 73.9516),
    ('12121212-2222-2222-2222-111111111111', f3, 'C2', 'potato', 'ixrbhii/potato-disease-convnext', 'Late Blight', 0.44,
     '[{"label":"Late Blight","score":0.44},{"label":"Early Blight","score":0.31},{"label":"Healthy","score":0.25}]'::jsonb,
     'passed', 'uncertain', 'pending', 19.0782, 73.9553)
  on conflict (id) do nothing;

  -- =========================
  -- 3. FIELD INQUIRIES (4 Realistic Cases)
  -- =========================
  insert into public.field_inquiries (
    id, field_id, crop_id, zone_id, scan_id, inquiry_type, title, description, trigger_reason,
    priority, priority_explanation, status, latitude, longitude, location_accuracy, location_source,
    reasoning_trace, is_demo, created_by, assigned_to, created_at, updated_at
  ) values
  (
    i1, f1, c1, 'B5', s1, 'conflicting_evidence',
    'Conflicting crop & soil signals in Zone B5',
    'Vegetation vigour in Zone B5 is declining while soil baseline and weather remain normal.',
    'Declining vegetation detected in Zone B5, while soil and weather records do not fully explain the change.',
    'high',
    '{"score":0.68,"level":"high","summary":"Priority high (0.68) from aerial anomaly (0.72) and model uncertainty (0.59)."}'::jsonb,
    'awaiting_verification', 19.07642, 73.95165, 4.5, 'drone_gps',
    '[{"step":1,"stage":"Aerial analysis","status":"completed","detail":"Zone B5 anomaly score 0.72, canopy cover 0.54.","source":"stage1_aerial"},{"step":2,"stage":"Close-up analysis","status":"uncertain","detail":"Early Blight predicted at 41.0% confidence.","source":"ixrbhii/potato-disease-convnext"},{"step":3,"stage":"Soil/weather analysis","status":"completed","detail":"Soil pH 6.4 and recent weather do not explain stress.","source":"environmental_fusion"}]'::jsonb,
    false, '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333333',
    now() - interval '3 hours', now() - interval '1 hour'
  ),
  (
    i2, f2, c2, 'A3', s2, 'unexplained_growth_change',
    'Unexplained growth decline in Zone A3',
    'Canopy cover dropped from 0.78 to 0.59 across measured drone scans.',
    'Vegetation coverage in Zone A3 decreased by 19% without an identified cause.',
    'normal',
    '{"score":0.52,"level":"normal","summary":"Priority normal (0.52) based on canopy drop and missing close-up image."}'::jsonb,
    'pending', 19.07495, 73.95328, 5.2, 'drone_gps',
    '[{"step":1,"stage":"Aerial analysis","status":"completed","detail":"Zone A3 canopy cover 0.59 (down from 0.78).","source":"stage1_aerial"},{"step":2,"stage":"System decision","status":"inquiry_created","detail":"Ground inspection requested for irrigation and leaf check.","source":"field_inquiry_engine"}]'::jsonb,
    false, '11111111-1111-1111-1111-111111111111', null,
    now() - interval '1 day', now() - interval '1 day'
  ),
  (
    i3, f3, c3, 'C2', s3, 'low_model_confidence',
    'Possible Late Blight check in Zone C2',
    'Close-up leaf analysis flagged possible Late Blight below confidence threshold.',
    'Close-up classifier predicted Late Blight (44%) in Zone C2; ground symptom verification needed.',
    'high',
    '{"score":0.71,"level":"high","summary":"Priority high (0.71) due to Late Blight symptom risk and recurrence."}'::jsonb,
    'in_progress', 19.07821, 73.95534, 4.0, 'drone_gps',
    '[{"step":1,"stage":"Aerial analysis","status":"completed","detail":"Zone C2 anomaly score 0.66.","source":"stage1_aerial"},{"step":2,"stage":"Close-up analysis","status":"uncertain","detail":"Late Blight predicted at 44.0% confidence.","source":"ixrbhii/potato-disease-convnext"}]'::jsonb,
    false, '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333333',
    now() - interval '2 days', now() - interval '6 hours'
  ),
  (
    i4, f4, c4, 'D1', null, 'recurring_anomaly',
    'Recurring canopy stress in Zone D1',
    'Zone D1 showed unusual canopy weakness across two consecutive scans.',
    'Recurring anomaly observed in Zone D1 across multiple measured scans.',
    'normal',
    '{"score":0.48,"level":"normal","summary":"Priority normal (0.48) from recurring scan pattern."}'::jsonb,
    'resolved', 19.84540, 73.99835, 6.5, 'drone_gps',
    '[{"step":1,"stage":"Historical analysis","status":"completed","detail":"2 prior measured scans flagged Zone D1.","source":"crop_memory"}]'::jsonb,
    false, '22222222-2222-2222-2222-222222222222', '33333333-3333-3333-3333-333333333333',
    now() - interval '5 days', now() - interval '2 days'
  )
  on conflict (id) do nothing;

  -- Evidence
  insert into public.field_inquiry_evidence (
    id, inquiry_id, evidence_type, source_scan_id, metric_name, previous_value, current_value, unit, confidence, data_source, evidence_summary
  ) values
    ('e1e1e1e1-1111-1111-1111-111111111111', i1, 'camera_observation', s1, 'Aerial anomaly score', '0.21', '0.72', '0-1 index', null, 'Stage 1 aerial vision', 'Aerial anomaly score rose from 0.21 to 0.72.'),
    ('e1e1e1e1-1111-1111-1111-111111111112', i1, 'ai_prediction', s1, 'Close-up disease classifier', null, 'Early Blight', 'class label', 0.41, 'ixrbhii/potato-disease-convnext', 'Predicted Early Blight at 41.0% confidence (uncertain).'),
    ('e1e1e1e1-1111-1111-1111-111111111113', i1, 'soil_record', null, 'Soil Health Card', null, 'pH=6.4, N=210, P=28, K=195', 'pH / kg/ha', null, 'soil_health', 'Soil parameters are within normal baseline.'),
    ('e1e1e1e1-2222-2222-2222-111111111111', i2, 'historical_observation', s2, 'Vegetation canopy cover', '0.78', '0.59', 'fraction (0-1)', null, 'crop_memory', 'Canopy cover dropped by 0.19 since prior scan.'),
    ('e1e1e1e1-3333-3333-3333-111111111111', i3, 'ai_prediction', s3, 'Close-up disease classifier', null, 'Late Blight', 'class label', 0.44, 'ixrbhii/potato-disease-convnext', 'Predicted Late Blight at 44.0% confidence (uncertain).')
  on conflict (id) do nothing;

  -- Questions
  insert into public.field_inquiry_questions (
    id, inquiry_id, question_key, question_text, question_order, farmer_explanation, operator_explanation
  ) values
    (q1, i1, 'eb_brown_spots', 'Are there brown-black spots on the leaves?', 1,
     'Brown-black spots on leaves help check if Early Blight is starting in Zone B5.',
     '{"why_generated":"TNAU Early Blight foliar lesion check.","evidence_values":[{"label":"Aerial anomaly","value":0.72,"unit":"0-1","origin":"measured","source":"Stage 1"}]}'::jsonb),
    (q2, i1, 'eb_concentric_rings', 'Do the spots have circular or concentric rings inside them?', 2,
     'Ring patterns inside spots are a key sign of Early Blight in Zone B5.',
     '{"why_generated":"TNAU Early Blight concentric ring check.","evidence_values":[{"label":"Close-up model","value":"Early Blight (41%)","origin":"model_predicted","source":"ConvNeXt-Small"}]}'::jsonb),
    (q3, i1, 'insects_or_pests', 'Have you noticed insects or animals damaging the plants?', 3,
     'Insects can also weaken plants in Zone B5 when soil looks normal.',
     '{"why_generated":"Biotic pest check since soil baseline does not explain stress.","evidence_values":[{"label":"Soil pH","value":6.4,"origin":"fetched","source":"soil_health"}]}'::jsonb),
    (q4, i2, 'water_reaching', 'Is water reaching this area properly?', 1,
     'Blocked drip lines or uneven watering can reduce crop growth in Zone A3.',
     '{"why_generated":"Irrigation check for unexplained canopy drop in Zone A3.","evidence_values":[{"label":"Canopy cover","value":0.59,"origin":"measured","source":"Stage 1"}]}'::jsonb),
    (q5, i2, 'soil_dry_or_wet', 'Does the soil in this area feel unusually dry or waterlogged?', 2,
     'Checking soil moisture by hand helps confirm water stress in Zone A3.',
     '{"why_generated":"Direct root-zone moisture verification.","evidence_values":[]}'::jsonb),
    (q6, i3, 'lb_water_soaked', 'Are there water-soaked spots on the leaves?', 1,
     'Wet-looking spots on leaves are an early sign of Late Blight in Zone C2.',
     '{"why_generated":"TNAU Late Blight water-soaked lesion check.","evidence_values":[{"label":"Close-up model","value":"Late Blight (44%)","origin":"model_predicted","source":"ConvNeXt-Small"}]}'::jsonb),
    (q7, i3, 'lb_white_underside', 'Is there white growth underneath the leaves?', 2,
     'White fuzzy growth under leaves is an important sign to check in Zone C2.',
     '{"why_generated":"TNAU Late Blight abaxial sporulation check.","evidence_values":[]}'::jsonb),
    (q8, i4, 'nearby_comparison', 'Is the crop growing normally in nearby areas around this zone?', 1,
     'Comparing Zone D1 with nearby plants shows if the issue is spreading.',
     '{"why_generated":"Spatial boundary check for recurring anomaly.","evidence_values":[]}'::jsonb)
  on conflict (id) do nothing;

  -- Responses (showing Farmer vs Operator conflict on q3)
  insert into public.field_inquiry_responses (
    id, inquiry_id, question_id, submitted_by, submitted_by_role, selected_answer, additional_notes, submitted_at
  ) values
    ('91919191-1111-1111-1111-111111111111', i1, q1, '11111111-1111-1111-1111-111111111111', 'farmer', 'Yes', 'Small dark spots on lower leaves', now() - interval '2 hours'),
    ('91919191-1111-1111-1111-111111111112', i1, q1, '33333333-3333-3333-3333-333333333333', 'operator', 'Yes', 'Confirmed necrotic spots on 4 plants', now() - interval '1 hour'),
    ('91919191-1111-1111-1111-111111111113', i1, q3, '11111111-1111-1111-1111-111111111111', 'farmer', 'No', null, now() - interval '2 hours'),
    ('91919191-1111-1111-1111-111111111114', i1, q3, '33333333-3333-3333-3333-333333333333', 'operator', 'Yes', 'Aphids observed on leaf undersides', now() - interval '1 hour')
  on conflict (id) do nothing;

  -- Audit Logs
  insert into public.field_inquiry_audit_logs (
    id, inquiry_id, actor_id, actor_role, action_type, event_source, reason, created_at
  ) values
    ('a1a1a1a1-1111-1111-1111-111111111111', i1, '11111111-1111-1111-1111-111111111111', 'ai', 'inquiry_created', 'ai', 'Conflicting vegetation and soil signals detected in Zone B5.', now() - interval '3 hours'),
    ('a1a1a1a1-1111-1111-1111-111111111112', i1, '11111111-1111-1111-1111-111111111111', 'farmer', 'farmer_response_submitted', 'farmer', 'Farmer submitted checklist answers.', now() - interval '2 hours'),
    ('a1a1a1a1-1111-1111-1111-111111111113', i1, '33333333-3333-3333-3333-333333333333', 'operator', 'conflict_detected', 'system', 'Farmer and operator responses differ on insect presence in Zone B5.', now() - interval '1 hour'),
    ('a1a1a1a1-2222-2222-2222-111111111111', i2, '11111111-1111-1111-1111-111111111111', 'ai', 'inquiry_created', 'ai', 'Unexplained canopy decline detected in Zone A3.', now() - interval '1 day'),
    ('a1a1a1a1-3333-3333-3333-111111111111', i3, '11111111-1111-1111-1111-111111111111', 'ai', 'inquiry_created', 'ai', 'Low-confidence Late Blight prediction in Zone C2.', now() - interval '2 days')
  on conflict (id) do nothing;
end $$;
