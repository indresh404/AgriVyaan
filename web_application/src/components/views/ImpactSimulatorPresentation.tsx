import React, { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Download,
  Droplets,
  Pause,
  Play,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react';

const API_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000/v1';

interface ScenarioRow {
  scenario_id: number;
  field_id: string;
  area_ha: number;
  spatial_pattern: string;
  primary_condition: string;
  is_healthy_only: boolean;
  weather_category: string;
  image_quality_category: string;
  initial_aoi_area_m2: number;
  merged_aoi_area_m2: number;
  aoi_reduction_pct: number;
  gt_affected_m2: number;
  fn_m2: number;
  area_recall: number | null;
  treatment_coverage_pct: number | null;
  pesticide_savings_pct: number | null;
  water_savings_pct: number | null;
  cost_savings_pct: number | null;
  energy_savings_pct: number | null;
  blanket_pesticide_l: number;
  targeted_pesticide_l: number;
  blanket_water_l: number;
  targeted_water_l: number;
  blanket_cost_inr: number;
  targeted_cost_inr: number;
  unnecessary_spraying_avoided_ha: number;
  false_positive_treatment_ha: number;
  recommendation: string;
}

interface SeriesSummary {
  valid_count: number;
  excluded_count: number;
  mean: number | null;
  median: number | null;
  p10: number | null;
  p90: number | null;
}

interface GroupBreakdown {
  group: string;
  count: number;
  median_pesticide_savings_pct: number | null;
  median_energy_savings_pct: number | null;
  median_recall: number | null;
  median_coverage_pct: number | null;
  mean_fn_m2: number | null;
}

interface ScenarioPreview {
  summary: ScenarioRow;
  rows: number;
  cols: number;
  width_m: number;
  height_m: number;
  observed_image_data_uri: string | null;
  ground_truth_grid: number[][];
  initial_aoi_mask: number[][];
  detected_mask: number[][];
  treatment_mask: number[][];
  route_points_m: [number, number][];
}

interface BundleData {
  run_id: string;
  completed_scenarios: number;
  failed_scenarios: number;
  elapsed_s: number;
  config: Record<string, any>;
  aggregate: {
    scenarios_evaluated: number;
    healthy_only_count: number;
    blanket_recommended_count: number;
    missions_within_budget_pct: number | null;
    drone_profile: string;
    pesticide_savings_pct: SeriesSummary;
    water_savings_pct: SeriesSummary;
    cost_savings_pct: SeriesSummary;
    energy_savings_pct: SeriesSummary;
    aoi_reduction_pct: SeriesSummary;
    area_recall: SeriesSummary;
    treatment_coverage_pct: SeriesSummary;
    missed_affected_m2: SeriesSummary;
    by_spatial_pattern: GroupBreakdown[];
    by_image_quality: GroupBreakdown[];
  };
  scenarios_sample?: ScenarioRow[];
  scenarios?: ScenarioRow[];
  previews?: Record<string, ScenarioPreview>;
}

const fmt = (v: number | null | undefined, d = 1, suf = '') =>
  v === null || v === undefined || Number.isNaN(v) ? 'N/A' : `${v.toFixed(d)}${suf}`;

function MiniGrid({
  title,
  subtitle,
  grid,
  colorMap,
  activeHighlight = false,
}: {
  title: string;
  subtitle: string;
  grid: number[][];
  colorMap: Record<number, string>;
  activeHighlight?: boolean;
}) {
  const rows = grid.length;
  const cols = grid[0]?.length || 1;
  return (
    <div
      className={`rounded-2xl border p-3 transition-all ${
        activeHighlight ? 'border-emerald-500 bg-emerald-50/40 ring-2 ring-emerald-200' : 'border-slate-200 bg-white'
      }`}
    >
      <div className="text-xs font-bold text-slate-900">{title}</div>
      <div className="mb-2 text-[11px] text-slate-500">{subtitle}</div>
      <svg viewBox={`0 0 ${cols} ${rows}`} className="w-full rounded-lg border border-slate-100" preserveAspectRatio="none">
        {grid.map((row, r) =>
          row.map((val, c) => (
            <rect key={`${r}-${c}`} x={c} y={r} width={1} height={1} fill={colorMap[val] || '#f1f5f9'} />
          ))
        )}
      </svg>
    </div>
  );
}

export const ImpactSimulatorPresentation: React.FC = () => {
  const [data, setData] = useState<BundleData | null>(null);
  const [activeKey, setActiveKey] = useState<'successful' | 'false_positive' | 'missed' | 'widespread_blanket'>('successful');
  const [animStep, setAnimStep] = useState(0); // 0=Before Blanket, 1=Initial AOIs, 2=Merged AOIs, 3=Verified Spray
  const [playing, setPlaying] = useState(true);

  // Live adjustable controls (runs on backend when connected)
  const [showControls, setShowControls] = useState(false);
  const [simCount, setSimCount] = useState(1000);
  const [droneProfile, setDroneProfile] = useState<'commercial_agri' | 'prototype_f450'>('commercial_agri');
  const [aoiThreshold, setAoiThreshold] = useState(0.42);
  const [bufferM, setBufferM] = useState(4);
  const [pesticideRate, setPesticideRate] = useState(1.5);
  const [running, setRunning] = useState(false);
  const [liveError, setLiveError] = useState<string | null>(null);

  useEffect(() => {
    fetch('/simulation_10000.json')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d) setData(d);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!playing) return;
    const t = window.setInterval(() => {
      setAnimStep((s) => (s + 1) % 4);
    }, 2200);
    return () => window.clearInterval(t);
  }, [playing]);

  const runLiveSimulation = async () => {
    setRunning(true);
    setLiveError(null);
    try {
      const startRes = await fetch(`${API_URL}/simulations/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scenario_count: simCount,
          seed: 42,
          aoi_threshold: aoiThreshold,
          drone: { profile: droneProfile },
          treatment: { buffer_m: bufferM, pesticide_rate_l_per_ha: pesticideRate },
        }),
      });
      if (!startRes.ok) throw new Error('Backend simulator unavailable');
      const { run_id } = await startRes.json();

      for (let i = 0; i < 120; i++) {
        await new Promise((r) => setTimeout(r, 500));
        const st = await fetch(`${API_URL}/simulations/${run_id}`).then((r) => r.json());
        if (st.status === 'completed') {
          const full: BundleData = await fetch(`${API_URL}/simulations/${run_id}/results`).then((r) => r.json());
          const sc = full.scenarios || [];
          const pick = (fn: (s: ScenarioRow) => boolean) => sc.find(fn)?.scenario_id ?? 0;
          const [p1, p2, p3, p4] = await Promise.all([
            fetch(`${API_URL}/simulations/${run_id}/scenarios/${pick((s) => !s.is_healthy_only && (s.pesticide_savings_pct ?? 0) > 40)}`).then((r) => r.json()),
            fetch(`${API_URL}/simulations/${run_id}/scenarios/${pick((s) => s.spatial_pattern === 'env_anomaly')}`).then((r) => r.json()),
            fetch(`${API_URL}/simulations/${run_id}/scenarios/${pick((s) => s.fn_m2 > 0)}`).then((r) => r.json()),
            fetch(`${API_URL}/simulations/${run_id}/scenarios/${pick((s) => s.recommendation === 'broader_or_blanket_spraying')}`).then((r) => r.json()),
          ]);
          setData({
            ...full,
            scenarios_sample: sc.slice(0, 400),
            previews: { successful: p1, false_positive: p2, missed: p3, widespread_blanket: p4 },
          });
          break;
        }
        if (st.status === 'failed' || st.status === 'cancelled') break;
      }
    } catch (e: any) {
      setLiveError(e?.message || 'Could not reach backend API; showing precomputed 10,000-scenario results.');
    } finally {
      setRunning(false);
    }
  };

  const sample = useMemo(() => data?.scenarios_sample || data?.scenarios || [], [data]);
  const preview = data?.previews?.[activeKey];

  const blanketAllOnes = useMemo(() => {
    if (!preview) return [[1]];
    return Array.from({ length: preview.rows }, () => Array.from({ length: preview.cols }, () => 1));
  }, [preview]);

  const meanBlanketCost = useMemo(() => (sample.length ? sample.reduce((a, b) => a + b.blanket_cost_inr, 0) / sample.length : 0), [sample]);
  const meanTargetedCost = useMemo(() => (sample.length ? sample.reduce((a, b) => a + b.targeted_cost_inr, 0) / sample.length : 0), [sample]);
  const meanBlanketPest = useMemo(() => (sample.length ? sample.reduce((a, b) => a + b.blanket_pesticide_l, 0) / sample.length : 0), [sample]);
  const meanTargetedPest = useMemo(() => (sample.length ? sample.reduce((a, b) => a + b.targeted_pesticide_l, 0) / sample.length : 0), [sample]);

  if (!data) {
    return (
      <div className="rounded-3xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Loading 10,000-scenario AgriVyaan Precision Impact Simulation…
      </div>
    );
  }

  const agg = data.aggregate;

  return (
    <div id="section-simulator" className="w-full space-y-10 rounded-3xl border border-emerald-200/80 bg-gradient-to-b from-emerald-50/40 via-white to-slate-50/60 p-6 sm:p-10 shadow-sm">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-3xl space-y-2">
          <div className="inline-flex items-center gap-2 rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-bold text-amber-900">
            <AlertTriangle className="h-3.5 w-3.5" />
            Synthetic simulation estimates — not validated real-world performance
          </div>
          <h3 className="text-2xl sm:text-3xl font-black text-slate-900">
            Conventional Blanket Spraying vs. AgriVyaan Precision Spraying
          </h3>
          <p className="text-sm sm:text-base text-slate-600">
            We tested <b>{agg.scenarios_evaluated.toLocaleString()} diverse potato field scenarios</b> (healthy fields, isolated outbreaks, scattered hotspots, clustered &amp; widespread infestations, mixed stress, and shadow lookalikes) to measure how much pesticide, water, cost, and drone energy targeted spraying can save—and where it misses patches or recommends full-field treatment instead.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setShowControls(!showControls)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <SlidersHorizontal className="h-4 w-4" /> Adjust Assumptions
          </button>
          <a
            href={`${API_URL}/simulations/${data.run_id}/export?format=csv`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-4 w-4" /> CSV
          </a>
          <a
            href={`${API_URL}/simulations/${data.run_id}/export?format=json`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-4 w-4" /> JSON
          </a>
        </div>
      </div>

      {/* Adjustable Controls */}
      {showControls && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
            <div>
              <label className="block text-xs font-semibold text-slate-600">Scenarios (1–10,000)</label>
              <input type="number" min={10} max={10000} value={simCount} onChange={(e) => setSimCount(Number(e.target.value) || 1000)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600">Drone Profile</label>
              <select value={droneProfile} onChange={(e) => setDroneProfile(e.target.value as any)} className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-1.5 text-sm">
                <option value="commercial_agri">Commercial Agri (6S 16Ah)</option>
                <option value="prototype_f450">Prototype F450 (3S 2.2Ah)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600">AOI Threshold</label>
              <input type="number" step="0.02" min={0.1} max={0.9} value={aoiThreshold} onChange={(e) => setAoiThreshold(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600">Safety Buffer (m)</label>
              <input type="number" min={0} max={15} value={bufferM} onChange={(e) => setBufferM(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600">Pesticide (L/ha)</label>
              <input type="number" step="0.1" min={0.2} value={pesticideRate} onChange={(e) => setPesticideRate(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
          </div>
          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={running}
              onClick={runLiveSimulation}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-700 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-800 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" /> {running ? 'Running simulation…' : 'Run Live Custom Simulation'}
            </button>
            {liveError && <span className="text-xs text-rose-600">{liveError}</span>}
          </div>
        </div>
      )}

      {/* Simple 6 KPI Cards */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium text-slate-500">Scenarios Simulated</div>
          <div className="mt-1 text-2xl font-black text-slate-900">{agg.scenarios_evaluated.toLocaleString()}</div>
          <div className="text-[11px] text-slate-500">{agg.drone_profile === 'commercial_agri' ? 'Commercial Drone' : 'F450 Prototype'}</div>
        </div>
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/50 p-4">
          <div className="text-xs font-medium text-emerald-800">Mean Pesticide Saved</div>
          <div className="mt-1 text-2xl font-black text-emerald-700">{fmt(agg.pesticide_savings_pct.mean, 1, '%')}</div>
          <div className="text-[11px] text-emerald-700/80">Median: {fmt(agg.pesticide_savings_pct.median, 1, '%')}</div>
        </div>
        <div className="rounded-2xl border border-sky-200 bg-sky-50/50 p-4">
          <div className="text-xs font-medium text-sky-800">Mean Water Saved</div>
          <div className="mt-1 text-2xl font-black text-sky-700">{fmt(agg.water_savings_pct.mean, 1, '%')}</div>
          <div className="text-[11px] text-sky-700/80">Median: {fmt(agg.water_savings_pct.median, 1, '%')}</div>
        </div>
        <div className="rounded-2xl border border-violet-200 bg-violet-50/50 p-4">
          <div className="text-xs font-medium text-violet-800">Mean Cost Saved</div>
          <div className="mt-1 text-2xl font-black text-violet-700">{fmt(agg.cost_savings_pct.mean, 1, '%')}</div>
          <div className="text-[11px] text-violet-700/80">vs. blanket spraying</div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium text-slate-500">Pest Detection Recall</div>
          <div className="mt-1 text-2xl font-black text-slate-900">
            {agg.area_recall.mean !== null ? `${(agg.area_recall.mean * 100).toFixed(1)}%` : 'N/A'}
          </div>
          <div className="text-[11px] text-slate-500">Coverage: {fmt(agg.treatment_coverage_pct.mean, 1, '%')}</div>
        </div>
        <div className="rounded-2xl border border-amber-200 bg-amber-50/50 p-4">
          <div className="text-xs font-medium text-amber-800">AOI Noise Reduced</div>
          <div className="mt-1 text-2xl font-black text-amber-700">{fmt(agg.aoi_reduction_pct.mean, 1, '%')}</div>
          <div className="text-[11px] text-amber-700/80">Blanket rec: {agg.blanket_recommended_count}</div>
        </div>
      </div>

      {/* Animated Before vs After Visual Pipeline */}
      {preview && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h4 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-emerald-600" />
                How AgriVyaan Works: Before (Blanket) → Detect → Merge → Verified Spray
              </h4>
              <p className="text-xs text-slate-500">
                Scenario #{preview.summary.scenario_id} ({preview.summary.area_ha} ha · {preview.summary.spatial_pattern.replace('_', ' ')} · {preview.summary.recommendation.replace(/_/g, ' ')})
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {(['successful', 'false_positive', 'missed', 'widespread_blanket'] as const).map((k) => (
                <button
                  key={k}
                  type="button"
                  onClick={() => setActiveKey(k)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-all ${
                    activeKey === k ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                  }`}
                >
                  {k === 'successful' ? 'Targeted Success' : k === 'false_positive' ? 'Shadow Lookalike' : k === 'missed' ? 'Missed Patch' : 'Widespread → Blanket'}
                </button>
              ))}
              <button
                type="button"
                onClick={() => setPlaying(!playing)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700"
              >
                {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                {playing ? 'Pause' : 'Animate'}
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <MiniGrid
              title="0. Ground Truth (Hidden)"
              subtitle={`${preview.summary.gt_affected_m2} m² actual stress`}
              grid={preview.ground_truth_grid}
              colorMap={{ 0: '#dcfce7', 1: '#f59e0b', 2: '#dc2626', 3: '#3b82f6' }}
            />
            <MiniGrid
              title="Before: Blanket Spray"
              subtitle={`100% field (${preview.summary.blanket_water_l} L)`}
              grid={blanketAllOnes}
              colorMap={{ 1: '#ef4444' }}
              activeHighlight={animStep === 0}
            />
            <MiniGrid
              title="1. Initial AOIs"
              subtitle={`${preview.summary.initial_aoi_area_m2} m² raw flags`}
              grid={preview.initial_aoi_mask}
              colorMap={{ 0: '#f1f5f9', 1: '#f59e0b' }}
              activeHighlight={animStep === 1}
            />
            <MiniGrid
              title="2. Merged AOIs"
              subtitle={`${preview.summary.merged_aoi_area_m2} m² (-${preview.summary.aoi_reduction_pct}%)`}
              grid={preview.detected_mask}
              colorMap={{ 0: '#f1f5f9', 1: '#0284c7' }}
              activeHighlight={animStep === 2}
            />
            <MiniGrid
              title="3. Verified Spray Zones"
              subtitle={`${preview.summary.targeted_water_l} L (-${fmt(preview.summary.water_savings_pct, 0, '%')})`}
              grid={preview.treatment_mask}
              colorMap={{ 0: '#f1f5f9', 1: '#059669' }}
              activeHighlight={animStep === 3}
            />
          </div>
        </div>
      )}

      {/* Simple Conventional vs AgriVyaan Comparison + Scenario Breakdown */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
          <h4 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Droplets className="h-4 w-4 text-sky-600" />
            Average Resource Use Per Field (Sampled Across {agg.scenarios_evaluated.toLocaleString()} Runs)
          </h4>
          {[
            { label: 'Pesticide Used (L)', conv: meanBlanketPest, ag: meanTargetedPest, unit: 'L' },
            { label: 'Estimated Cost (₹)', conv: meanBlanketCost, ag: meanTargetedCost, unit: '₹' },
          ].map((row) => {
            const pct = row.conv > 0 ? ((row.conv - row.ag) / row.conv) * 100 : 0;
            return (
              <div key={row.label} className="space-y-1.5">
                <div className="flex justify-between text-xs font-semibold text-slate-700">
                  <span>{row.label}</span>
                  <span className="text-emerald-700">~{pct.toFixed(1)}% saved</span>
                </div>
                <div className="space-y-1">
                  <div className="flex items-center gap-2 text-[11px]">
                    <span className="w-24 text-slate-500">Conventional</span>
                    <div className="h-3 flex-1 rounded-full bg-rose-100">
                      <div className="h-full w-full rounded-full bg-rose-500" />
                    </div>
                    <span className="w-20 text-right font-semibold">{row.conv.toFixed(1)} {row.unit}</span>
                  </div>
                  <div className="flex items-center gap-2 text-[11px]">
                    <span className="w-24 text-slate-500">AgriVyaan</span>
                    <div className="h-3 flex-1 rounded-full bg-emerald-100">
                      <div className="h-full rounded-full bg-emerald-600" style={{ width: `${Math.max(4, (row.ag / Math.max(1e-6, row.conv)) * 100)}%` }} />
                    </div>
                    <span className="w-20 text-right font-semibold">{row.ag.toFixed(1)} {row.unit}</span>
                  </div>
                </div>
              </div>
            );
          })}
          <p className="text-[11px] text-slate-500">
            Note: On widespread outbreaks (≥65% field affected), AgriVyaan automatically recommends broader/blanket spraying ({agg.blanket_recommended_count} of {agg.scenarios_evaluated.toLocaleString()} scenarios) so no savings are forced when spot spraying is not beneficial.
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
          <h4 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Activity className="h-4 w-4 text-emerald-600" />
            Performance Across All 8 Scenario Types (Including Failures)
          </h4>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-2">Scenario Type</th>
                  <th className="py-2 pr-2">Count</th>
                  <th className="py-2 pr-2">Pesticide Saved</th>
                  <th className="py-2 pr-2">Recall</th>
                  <th className="py-2">Missed (m²)</th>
                </tr>
              </thead>
              <tbody>
                {agg.by_spatial_pattern.map((g) => (
                  <tr key={g.group} className="border-b border-slate-100">
                    <td className="py-1.5 pr-2 font-medium text-slate-800">{g.group.replace(/_/g, ' ')}</td>
                    <td className="py-1.5 pr-2 text-slate-600">{g.count}</td>
                    <td className="py-1.5 pr-2 font-semibold text-emerald-700">{fmt(g.median_pesticide_savings_pct, 1, '%')}</td>
                    <td className="py-1.5 pr-2">{g.median_recall !== null ? `${(g.median_recall * 100).toFixed(0)}%` : 'N/A'}</td>
                    <td className="py-1.5 text-amber-700">{fmt(g.mean_fn_m2, 0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center gap-2 rounded-xl bg-slate-50 p-2.5 text-[11px] text-slate-600">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
            <span>
              Missed or untreated pest areas are NEVER counted as savings. Healthy-only and environmental anomaly fields exclude undefined recall as <b>N/A</b>.
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};
