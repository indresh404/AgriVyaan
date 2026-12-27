import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Download,
  Play,
  SlidersHorizontal,
  Square,
} from 'lucide-react';

const API_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000/v1';

interface ScenarioRow {
  scenario_id: number;
  scenario_seed: number;
  field_id: string;
  area_m2: number;
  area_ha: number;
  spatial_pattern: string;
  primary_condition: string;
  is_healthy_only: boolean;
  weather_category: string;
  image_quality_category: string;
  quality_passed: boolean;
  aois_flagged: number;
  aois_visited: number;
  aois_unvisited: number;
  gt_affected_m2: number;
  predicted_aoi_m2: number;
  tp_m2: number;
  fp_m2: number;
  fn_m2: number;
  inspected_affected_m2: number;
  area_precision: number | null;
  area_recall: number | null;
  full_total_wh: number;
  targeted_total_wh: number;
  energy_savings_pct: number | null;
  mission_status: string;
  targeted_fits_budget: boolean;
  baseline_spray_l: number;
  targeted_spray_l: number;
  spray_savings_pct: number | null;
  treatment_eligible_ha: number;
  effective_treatment_ha: number;
  treatment_eligible_missed_ha: number;
}

interface SeriesSummary {
  valid_count: number;
  excluded_count: number;
  mean: number | null;
  median: number | null;
  p10: number | null;
  p90: number | null;
  min: number | null;
  max: number | null;
}

interface GroupBreakdown {
  group: string;
  count: number;
  median_energy_savings_pct: number | null;
  median_spray_savings_pct: number | null;
  median_recall: number | null;
  mean_fn_m2: number | null;
}

interface SimulationResults {
  run_id: string;
  status: string;
  elapsed_s: number;
  completed_scenarios: number;
  failed_scenarios: number;
  total_scenarios: number;
  config: Record<string, any>;
  aggregate: {
    scenarios_evaluated: number;
    healthy_only_count: number;
    missions_within_budget_count: number;
    missions_within_budget_pct: number | null;
    spray_savings_pct: SeriesSummary;
    energy_savings_pct: SeriesSummary;
    area_recall: SeriesSummary;
    area_precision: SeriesSummary;
    missed_affected_m2: SeriesSummary;
    pct_positive_energy_savings: number | null;
    pct_negative_energy_savings: number | null;
    by_spatial_pattern: GroupBreakdown[];
    by_image_quality: GroupBreakdown[];
    by_weather: GroupBreakdown[];
  };
  scenarios: ScenarioRow[];
}

interface ScenarioPreview {
  run_id: string;
  summary: ScenarioRow;
  rows: number;
  cols: number;
  cell_size_m: number;
  width_m: number;
  height_m: number;
  observed_image_data_uri: string | null;
  ground_truth_grid: number[][];
  detected_mask: number[][];
  overlay_grid: number[][];
  treatment_mask: number[][];
  route_points_m: [number, number][];
  aois: {
    aoi_id: string;
    center_x_m: number;
    center_y_m: number;
    area_m2: number;
    priority_score: number;
    visited: boolean;
  }[];
}

function fmtNum(v: number | null | undefined, digits = 1, suffix = ''): string {
  if (v === null || v === undefined || Number.isNaN(v)) return 'N/A';
  return `${v.toFixed(digits)}${suffix}`;
}

function HistogramChart({
  title,
  values,
  unit,
  color,
  zeroLine = false,
}: {
  title: string;
  values: number[];
  unit: string;
  color: string;
  zeroLine?: boolean;
}) {
  const W = 440;
  const H = 200;
  const pL = 42;
  const pR = 14;
  const pT = 18;
  const pB = 34;
  const pw = W - pL - pR;
  const ph = H - pT - pB;

  if (values.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <div className="text-sm font-semibold text-slate-800">{title}</div>
        <div className="mt-6 text-xs text-slate-500">No valid scenarios for this metric.</div>
      </div>
    );
  }

  const minV = Math.min(...values);
  const maxV = Math.max(...values);
  const span = Math.max(1e-3, maxV - minV);
  const bins = 16;
  const counts = new Array(bins).fill(0);
  for (const v of values) {
    const idx = Math.min(bins - 1, Math.max(0, Math.floor(((v - minV) / span) * bins)));
    counts[idx] += 1;
  }
  const maxC = Math.max(1, ...counts);
  const bw = pw / bins;
  const zeroX = pL + ((0 - minV) / span) * pw;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
        <span className="text-xs text-slate-500">n = {values.length}</span>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 w-full">
        <line x1={pL} y1={pT + ph} x2={W - pR} y2={pT + ph} stroke="#cbd5e1" />
        <line x1={pL} y1={pT} x2={pL} y2={pT + ph} stroke="#cbd5e1" />
        {counts.map((c, i) => {
          const bh = (c / maxC) * ph;
          const x = pL + i * bw;
          const y = pT + ph - bh;
          const binMid = minV + ((i + 0.5) / bins) * span;
          const fill = zeroLine && binMid < 0 ? '#dc2626' : color;
          return <rect key={i} x={x + 1} y={y} width={Math.max(1, bw - 2)} height={bh} fill={fill} rx={2} opacity={0.85} />;
        })}
        {zeroLine && minV < 0 && maxV > 0 && (
          <line x1={zeroX} y1={pT} x2={zeroX} y2={pT + ph} stroke="#0f172a" strokeDasharray="3 3" strokeWidth={1.2} />
        )}
        <text x={pL} y={H - 10} fontSize={10} fill="#64748b">{minV.toFixed(1)}{unit}</text>
        <text x={W - pR} y={H - 10} fontSize={10} fill="#64748b" textAnchor="end">{maxV.toFixed(1)}{unit}</text>
        <text x={pL - 6} y={pT + 8} fontSize={10} fill="#64748b" textAnchor="end">{maxC}</text>
      </svg>
    </div>
  );
}

function ScatterPlot({
  title,
  points,
  xLabel,
  yLabel,
  color,
  onSelectScenario,
}: {
  title: string;
  points: { x: number; y: number; id: number }[];
  xLabel: string;
  yLabel: string;
  color: string;
  onSelectScenario?: (id: number) => void;
}) {
  const W = 440;
  const H = 200;
  const pL = 44;
  const pR = 14;
  const pT = 16;
  const pB = 34;
  const pw = W - pL - pR;
  const ph = H - pT - pB;

  if (points.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <div className="text-sm font-semibold text-slate-800">{title}</div>
        <div className="mt-6 text-xs text-slate-500">No valid points to display.</div>
      </div>
    );
  }

  const xs = points.map((p) => p.x);
  const ys = points.map((p) => p.y);
  const minX = Math.min(0, ...xs);
  const maxX = Math.max(1e-3, ...xs);
  const minY = Math.min(0, ...ys);
  const maxY = Math.max(1e-3, ...ys);

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
        <span className="text-xs text-slate-500">n = {points.length} {onSelectScenario ? '· click point' : ''}</span>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 w-full">
        <line x1={pL} y1={pT + ph} x2={W - pR} y2={pT + ph} stroke="#cbd5e1" />
        <line x1={pL} y1={pT} x2={pL} y2={pT + ph} stroke="#cbd5e1" />
        {points.slice(0, 500).map((pt) => {
          const cx = pL + ((pt.x - minX) / Math.max(1e-6, maxX - minX)) * pw;
          const cy = pT + ph - ((pt.y - minY) / Math.max(1e-6, maxY - minY)) * ph;
          return (
            <circle
              key={pt.id}
              cx={cx}
              cy={cy}
              r={3}
              fill={color}
              opacity={0.55}
              style={{ cursor: onSelectScenario ? 'pointer' : 'default' }}
              onClick={() => onSelectScenario?.(pt.id)}
            >
              <title>Scenario #{pt.id}: ({pt.x.toFixed(2)}, {pt.y.toFixed(2)})</title>
            </circle>
          );
        })}
        <text x={W / 2} y={H - 8} fontSize={10} fill="#64748b" textAnchor="middle">{xLabel}</text>
        <text x={pL - 6} y={pT + 8} fontSize={10} fill="#64748b" textAnchor="end">{maxY.toFixed(1)}</text>
        <text x={pL - 6} y={pT + ph} fontSize={10} fill="#64748b" textAnchor="end">{minY.toFixed(1)}</text>
        <text x={pL + 4} y={pT + 10} fontSize={9} fill="#64748b">{yLabel}</text>
      </svg>
    </div>
  );
}

function GroupBarChart({
  title,
  items,
  metricKey,
  unit,
  color,
}: {
  title: string;
  items: GroupBreakdown[];
  metricKey: keyof GroupBreakdown;
  unit: string;
  color: string;
}) {
  const W = 440;
  const H = 200;
  const pL = 44;
  const pR = 14;
  const pT = 18;
  const pB = 46;
  const pw = W - pL - pR;
  const ph = H - pT - pB;

  const vals = items.map((it) => Number(it[metricKey] ?? 0));
  const maxV = Math.max(1, ...vals);
  const bw = items.length ? pw / items.length : pw;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
        <span className="text-xs text-slate-500">{items.reduce((a, b) => a + b.count, 0)} scenarios</span>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 w-full">
        <line x1={pL} y1={pT + ph} x2={W - pR} y2={pT + ph} stroke="#cbd5e1" />
        <line x1={pL} y1={pT} x2={pL} y2={pT + ph} stroke="#cbd5e1" />
        {items.map((it, i) => {
          const val = Number(it[metricKey] ?? 0);
          const bh = Math.max(0, (val / maxV) * ph);
          const x = pL + i * bw + bw * 0.18;
          const w = bw * 0.64;
          const y = pT + ph - bh;
          return (
            <g key={it.group}>
              <rect x={x} y={y} width={w} height={bh} fill={color} rx={3} opacity={0.88} />
              <text x={x + w / 2} y={y - 4} fontSize={9} fill="#334155" textAnchor="middle">
                {val.toFixed(1)}{unit}
              </text>
              <text x={x + w / 2} y={pT + ph + 14} fontSize={9} fill="#475569" textAnchor="middle">
                {it.group.replace('_', ' ')}
              </text>
              <text x={x + w / 2} y={pT + ph + 26} fontSize={8} fill="#94a3b8" textAnchor="middle">
                (n={it.count})
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function GridView({
  title,
  grid,
  colorMap,
  legend,
}: {
  title: string;
  grid: number[][];
  colorMap: Record<number, string>;
  legend: { label: string; color: string }[];
}) {
  const rows = grid.length;
  const cols = grid[0]?.length || 1;
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3">
      <div className="mb-2 text-xs font-semibold text-slate-700">{title}</div>
      <svg viewBox={`0 0 ${cols} ${rows}`} className="w-full rounded border border-slate-100" preserveAspectRatio="none">
        {grid.map((row, r) =>
          row.map((val, c) => (
            <rect key={`${r}-${c}`} x={c} y={r} width={1} height={1} fill={colorMap[val] || '#e2e8f0'} />
          ))
        )}
      </svg>
      <div className="mt-2 flex flex-wrap gap-2">
        {legend.map((l) => (
          <span key={l.label} className="inline-flex items-center gap-1 text-[10px] text-slate-600">
            <span className="inline-block h-2.5 w-2.5 rounded-xs" style={{ backgroundColor: l.color }} />
            {l.label}
          </span>
        ))}
      </div>
    </div>
  );
}

export const SimulationLabView: React.FC = () => {
  const [scenarioCount, setScenarioCount] = useState(1000);
  const [seed, setSeed] = useState(42);
  const [preset, setPreset] = useState('balanced');
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [aoiThreshold, setAoiThreshold] = useState(0.42);
  const [appRate, setAppRate] = useState(200);
  const [bufferM, setBufferM] = useState(4);
  const [batteryMah, setBatteryMah] = useState(2200);

  const [runId, setRunId] = useState<string | null>(null);
  const [status, setStatus] = useState<string>('idle');
  const [progress, setProgress] = useState({ completed: 0, total: 0, elapsed_s: 0 });
  const [results, setResults] = useState<SimulationResults | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savedRuns, setSavedRuns] = useState<{ run_id: string; completed_scenarios: number; seed: number; preset: string }[]>([]);

  const [selectedScenarioId, setSelectedScenarioId] = useState<number>(0);
  const [preview, setPreview] = useState<ScenarioPreview | null>(null);
  const pollRef = useRef<number | null>(null);

  const loadSavedRuns = async () => {
    try {
      const r = await fetch(`${API_URL}/simulations`);
      if (!r.ok) return;
      const d = await r.json();
      setSavedRuns(d.runs || []);
      if (!results && d.runs?.length > 0) {
        await loadRunResults(d.runs[0].run_id);
      }
    } catch {
      // backend might be offline
    }
  };

  const loadRunResults = async (id: string) => {
    try {
      const r = await fetch(`${API_URL}/simulations/${id}/results`);
      if (!r.ok) return;
      const d: SimulationResults = await r.json();
      setRunId(d.run_id);
      setStatus(d.status);
      setResults(d);
      if (d.scenarios?.length > 0) {
        loadScenarioPreview(d.run_id, d.scenarios[0].scenario_id);
      }
    } catch {
      // ignore
    }
  };

  const loadScenarioPreview = async (id: string, sid: number) => {
    setSelectedScenarioId(sid);
    try {
      const r = await fetch(`${API_URL}/simulations/${id}/scenarios/${sid}`);
      if (!r.ok) return;
      setPreview(await r.json());
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadSavedRuns();
    return () => {
      if (pollRef.current) window.clearInterval(pollRef.current);
    };
  }, []);

  const startSimulation = async () => {
    setError(null);
    setStatus('starting');
    try {
      const res = await fetch(`${API_URL}/simulations/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scenario_count: scenarioCount,
          seed,
          preset,
          aoi_threshold: aoiThreshold,
          drone: { battery_capacity_mah: batteryMah },
          treatment: { application_rate_l_per_ha: appRate, buffer_m: bufferM },
        }),
      });
      if (!res.ok) throw new Error(`Failed to start simulation (${res.status})`);
      const data = await res.json();
      setRunId(data.run_id);
      setStatus(data.status);
      setProgress({ completed: 0, total: data.total, elapsed_s: 0 });

      if (pollRef.current) window.clearInterval(pollRef.current);
      pollRef.current = window.setInterval(async () => {
        const stRes = await fetch(`${API_URL}/simulations/${data.run_id}`);
        if (!stRes.ok) return;
        const st = await stRes.json();
        setStatus(st.status);
        setProgress({ completed: st.completed, total: st.total, elapsed_s: st.elapsed_s });
        if (st.status === 'completed' || st.status === 'cancelled' || st.status === 'failed') {
          if (pollRef.current) window.clearInterval(pollRef.current);
          await loadRunResults(data.run_id);
          await loadSavedRuns();
        }
      }, 600);
    } catch (e: any) {
      setError(e?.message || 'Could not start simulation. Ensure FastAPI backend is running.');
      setStatus('failed');
    }
  };

  const cancelSimulation = async () => {
    if (!runId) return;
    await fetch(`${API_URL}/simulations/${runId}/cancel`, { method: 'POST' });
  };

  const exportFile = (fmt: 'csv' | 'json') => {
    if (!runId) return;
    window.open(`${API_URL}/simulations/${runId}/export?format=${fmt}`, '_blank');
  };

  // Derived chart series from saved run
  const chartData = useMemo(() => {
    const sc = results?.scenarios || [];
    const sprayVals = sc.map((s) => s.spray_savings_pct).filter((v): v is number => v !== null);
    const energyVals = sc.map((s) => s.energy_savings_pct).filter((v): v is number => v !== null);
    const tradeOffPts = sc
      .filter((s) => s.spray_savings_pct !== null && s.area_recall !== null)
      .map((s) => ({ x: s.area_recall! * 100, y: s.spray_savings_pct!, id: s.scenario_id }));
    const treatVsSprayPts = sc
      .filter((s) => s.spray_savings_pct !== null)
      .map((s) => ({ x: s.treatment_eligible_ha, y: s.spray_savings_pct!, id: s.scenario_id }));

    const meanFullWh = sc.length ? sc.reduce((a, b) => a + b.full_total_wh, 0) / sc.length : 0;
    const meanTargWh = sc.length ? sc.reduce((a, b) => a + b.targeted_total_wh, 0) / sc.length : 0;
    const meanFullCov = sc.length ? sc.reduce((a, b) => a + b.area_m2, 0) / sc.length : 0;
    const meanTargCov = sc.length ? sc.reduce((a, b) => a + b.predicted_aoi_m2, 0) / sc.length : 0;
    const meanAffectedFound = sc.length ? sc.reduce((a, b) => a + b.inspected_affected_m2, 0) / sc.length : 0;

    // Quick-jump scenario IDs
    const successId = sc.find((s) => !s.is_healthy_only && (s.area_recall ?? 0) >= 0.7 && (s.energy_savings_pct ?? 0) > 20)?.scenario_id;
    const fpId = sc.find((s) => s.is_healthy_only && s.fp_m2 > 0)?.scenario_id ?? sc.find((s) => s.fp_m2 > 0)?.scenario_id;
    const missedId = sc.find((s) => s.fn_m2 > 0 && (s.area_recall ?? 1) < 0.5)?.scenario_id;
    const negEnergyId = sc.find((s) => (s.energy_savings_pct ?? 0) < 0)?.scenario_id;

    return {
      sprayVals,
      energyVals,
      tradeOffPts,
      treatVsSprayPts,
      meanFullWh,
      meanTargWh,
      meanFullCov,
      meanTargCov,
      meanAffectedFound,
      quickIds: { successId, fpId, missedId, negEnergyId },
    };
  }, [results]);

  return (
    <div className="mx-auto max-w-7xl space-y-6 p-6">
      {/* Header & Disclaimer */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-amber-200 bg-amber-50/80 p-4">
        <div>
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-emerald-700" />
            <h1 className="text-xl font-bold text-slate-900">Simulation &amp; Evaluation Lab</h1>
            <span className="rounded-full bg-amber-200/80 px-2.5 py-0.5 text-xs font-semibold text-amber-900">
              Synthetic simulation — estimated, not field-validated
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-600">
            Evaluates AgriVyaan targeted inspection vs. full-field baseline across seeded synthetic potato fields using ExG/VARI/HSV anomaly scoring and F450 3S 2200mAh estimates.
          </p>
        </div>
        {savedRuns.length > 0 && (
          <select
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-700"
            value={runId || ''}
            onChange={(e) => loadRunResults(e.target.value)}
          >
            {savedRuns.map((r) => (
              <option key={r.run_id} value={r.run_id}>
                {r.run_id} ({r.completed_scenarios} scenarios · seed {r.seed})
              </option>
            ))}
          </select>
        )}
      </div>

      {/* Top Controls */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-600">Scenarios</label>
            <input
              type="number"
              min={1}
              max={5000}
              value={scenarioCount}
              onChange={(e) => setScenarioCount(Number(e.target.value) || 1000)}
              className="mt-1 w-28 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600">Random Seed</label>
            <input
              type="number"
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value) || 42)}
              className="mt-1 w-24 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600">Preset</label>
            <select
              value={preset}
              onChange={(e) => setPreset(e.target.value)}
              className="mt-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="balanced">Balanced</option>
              <option value="high_disease_pressure">High Disease Pressure</option>
              <option value="smallholder_conservative">Smallholder Conservative</option>
              <option value="low_quality_stress">Low Quality Stress</option>
            </select>
          </div>
          <button
            type="button"
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-50"
          >
            <SlidersHorizontal className="h-4 w-4" /> Advanced assumptions
          </button>
          <button
            type="button"
            disabled={status === 'running' || status === 'starting'}
            onClick={startSimulation}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-4 py-1.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
          >
            <Play className="h-4 w-4" /> Run simulation
          </button>
          {(status === 'running' || status === 'queued') && (
            <button
              type="button"
              onClick={cancelSimulation}
              className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-rose-700"
            >
              <Square className="h-4 w-4" /> Cancel
            </button>
          )}
          {results && (
            <div className="ml-auto flex gap-2">
              <button
                type="button"
                onClick={() => exportFile('csv')}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" /> Export CSV
              </button>
              <button
                type="button"
                onClick={() => exportFile('json')}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" /> Export JSON
              </button>
            </div>
          )}
        </div>

        {showAdvanced && (
          <div className="mt-4 grid grid-cols-2 gap-4 border-t border-slate-100 pt-4 sm:grid-cols-4">
            <div>
              <label className="block text-xs text-slate-600">AOI Threshold (0.05–0.95)</label>
              <input type="number" step="0.02" value={aoiThreshold} onChange={(e) => setAoiThreshold(Number(e.target.value))} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </div>
            <div>
              <label className="block text-xs text-slate-600">Spray Rate (L/ha)</label>
              <input type="number" value={appRate} onChange={(e) => setAppRate(Number(e.target.value))} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </div>
            <div>
              <label className="block text-xs text-slate-600">Treatment Buffer (m)</label>
              <input type="number" value={bufferM} onChange={(e) => setBufferM(Number(e.target.value))} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </div>
            <div>
              <label className="block text-xs text-slate-600">Battery Capacity (mAh)</label>
              <input type="number" value={batteryMah} onChange={(e) => setBatteryMah(Number(e.target.value))} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </div>
          </div>
        )}

        {(status === 'running' || status === 'queued') && (
          <div className="mt-4">
            <div className="flex justify-between text-xs text-slate-600">
              <span>Status: {status} — {progress.completed} / {progress.total} scenarios</span>
              <span>Elapsed: {progress.elapsed_s.toFixed(1)} s</span>
            </div>
            <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full bg-emerald-600 transition-all"
                style={{ width: `${progress.total ? (progress.completed / progress.total) * 100 : 0}%` }}
              />
            </div>
          </div>
        )}

        {error && (
          <div className="mt-3 flex items-center gap-2 rounded-lg bg-rose-50 p-3 text-xs text-rose-700">
            <AlertTriangle className="h-4 w-4" /> {error}
          </div>
        )}
      </div>

      {!results ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          No simulation run loaded yet. Click <b>Run simulation</b> to execute 1,000 synthetic field scenarios.
        </div>
      ) : (
        <>
          {/* KPI Cards */}
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Scenarios evaluated</div>
              <div className="mt-1 text-2xl font-bold text-slate-900">{results.aggregate.scenarios_evaluated}</div>
              <div className="text-[11px] text-slate-500">{results.elapsed_s.toFixed(1)}s · {results.aggregate.healthy_only_count} healthy-only</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Median est. spray savings</div>
              <div className="mt-1 text-2xl font-bold text-emerald-700">{fmtNum(results.aggregate.spray_savings_pct.median, 1, '%')}</div>
              <div className="text-[11px] text-slate-500">p10–p90: {fmtNum(results.aggregate.spray_savings_pct.p10, 1)}%–{fmtNum(results.aggregate.spray_savings_pct.p90, 1)}%</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Median est. energy savings</div>
              <div className="mt-1 text-2xl font-bold text-sky-700">{fmtNum(results.aggregate.energy_savings_pct.median, 1, '%')}</div>
              <div className="text-[11px] text-slate-500">Negative in {fmtNum(results.aggregate.pct_negative_energy_savings, 1, '%')}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Affected-area recall</div>
              <div className="mt-1 text-2xl font-bold text-slate-900">
                {results.aggregate.area_recall.median !== null ? `${(results.aggregate.area_recall.median * 100).toFixed(1)}%` : 'N/A'}
              </div>
              <div className="text-[11px] text-slate-500">n = {results.aggregate.area_recall.valid_count} valid</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Mean missed affected area</div>
              <div className="mt-1 text-2xl font-bold text-amber-700">{fmtNum(results.aggregate.missed_affected_m2.mean, 0, ' m²')}</div>
              <div className="text-[11px] text-slate-500">Median: {fmtNum(results.aggregate.missed_affected_m2.median, 0, ' m²')}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Within battery budget</div>
              <div className="mt-1 text-2xl font-bold text-slate-900">{fmtNum(results.aggregate.missions_within_budget_pct, 1, '%')}</div>
              <div className="text-[11px] text-slate-500">{results.aggregate.missions_within_budget_count} / {results.aggregate.scenarios_evaluated}</div>
            </div>
          </div>

          {/* 9 Charts (A - I) */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            <HistogramChart title="A. Spray savings distribution (%)" values={chartData.sprayVals} unit="%" color="#059669" zeroLine />
            <HistogramChart title="B. Battery energy savings distribution (%)" values={chartData.energyVals} unit="%" color="#0284c7" zeroLine />
            <ScatterPlot
              title="C. Spray savings vs. affected-area recall"
              points={chartData.tradeOffPts}
              xLabel="Affected-area recall (%)"
              yLabel="Spray savings (%)"
              color="#059669"
              onSelectScenario={(sid) => runId && loadScenarioPreview(runId, sid)}
            />
            <GroupBarChart
              title="D. Energy use: Full-field vs. Targeted (mean Wh)"
              items={[
                { group: 'Full-field', count: results.scenarios.length, median_energy_savings_pct: chartData.meanFullWh, median_spray_savings_pct: null, median_recall: null, mean_fn_m2: null },
                { group: 'Targeted', count: results.scenarios.length, median_energy_savings_pct: chartData.meanTargWh, median_spray_savings_pct: null, median_recall: null, mean_fn_m2: null },
              ]}
              metricKey="median_energy_savings_pct"
              unit=" Wh"
              color="#0284c7"
            />
            <GroupBarChart
              title="E. Patch distribution vs. median energy savings"
              items={results.aggregate.by_spatial_pattern}
              metricKey="median_energy_savings_pct"
              unit="%"
              color="#6366f1"
            />
            <GroupBarChart
              title="F. Image quality vs. median detection recall"
              items={results.aggregate.by_image_quality.map((g) => ({
                ...g,
                median_recall: g.median_recall !== null ? g.median_recall * 100 : 0,
              }))}
              metricKey="median_recall"
              unit="%"
              color="#d97706"
            />
            <ScatterPlot
              title="G. Treatment-eligible area vs. spray savings"
              points={chartData.treatVsSprayPts}
              xLabel="Treatment-eligible area (ha)"
              yLabel="Spray savings (%)"
              color="#7c3aed"
              onSelectScenario={(sid) => runId && loadScenarioPreview(runId, sid)}
            />
            <GroupBarChart
              title="H. Weather condition breakdown (median spray savings)"
              items={results.aggregate.by_weather}
              metricKey="median_spray_savings_pct"
              unit="%"
              color="#0d9488"
            />
            <GroupBarChart
              title="I. Inspection coverage & affected area found (mean m²)"
              items={[
                { group: 'Full field', count: results.scenarios.length, median_energy_savings_pct: chartData.meanFullCov, median_spray_savings_pct: null, median_recall: null, mean_fn_m2: null },
                { group: 'AOI flagged', count: results.scenarios.length, median_energy_savings_pct: chartData.meanTargCov, median_spray_savings_pct: null, median_recall: null, mean_fn_m2: null },
                { group: 'Affected found', count: results.scenarios.length, median_energy_savings_pct: chartData.meanAffectedFound, median_spray_savings_pct: null, median_recall: null, mean_fn_m2: null },
              ]}
              metricKey="median_energy_savings_pct"
              unit=" m²"
              color="#10b981"
            />
          </div>

          {/* Interactive Field Viewer */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-slate-900">Interactive Field Viewer</h2>
                <p className="text-xs text-slate-500">
                  Inspect any scenario side-by-side (regenerated on demand from saved seed).
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {chartData.quickIds.successId !== undefined && (
                  <button type="button" onClick={() => runId && loadScenarioPreview(runId, chartData.quickIds.successId!)} className="rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-800 hover:bg-emerald-100">
                    Successful (#{chartData.quickIds.successId})
                  </button>
                )}
                {chartData.quickIds.fpId !== undefined && (
                  <button type="button" onClick={() => runId && loadScenarioPreview(runId, chartData.quickIds.fpId!)} className="rounded-lg bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800 hover:bg-amber-100">
                    False positives (#{chartData.quickIds.fpId})
                  </button>
                )}
                {chartData.quickIds.missedId !== undefined && (
                  <button type="button" onClick={() => runId && loadScenarioPreview(runId, chartData.quickIds.missedId!)} className="rounded-lg bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-800 hover:bg-rose-100">
                    Missed patch (#{chartData.quickIds.missedId})
                  </button>
                )}
                {chartData.quickIds.negEnergyId !== undefined && (
                  <button type="button" onClick={() => runId && loadScenarioPreview(runId, chartData.quickIds.negEnergyId!)} className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-800 hover:bg-slate-200">
                    Negative energy (#{chartData.quickIds.negEnergyId})
                  </button>
                )}
                <input
                  type="number"
                  min={0}
                  max={Math.max(0, results.scenarios.length - 1)}
                  value={selectedScenarioId}
                  onChange={(e) => runId && loadScenarioPreview(runId, Number(e.target.value) || 0)}
                  className="w-20 rounded-lg border border-slate-300 px-2 py-1 text-xs"
                />
              </div>
            </div>

            {preview && (
              <>
                <div className="mt-4 grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-3 text-xs sm:grid-cols-4 lg:grid-cols-7">
                  <div><span className="text-slate-500">Scenario</span><div className="font-semibold">#{preview.summary.scenario_id} (seed {preview.summary.scenario_seed})</div></div>
                  <div><span className="text-slate-500">Field size</span><div className="font-semibold">{preview.summary.area_ha} ha ({preview.width_m}×{preview.height_m} m)</div></div>
                  <div><span className="text-slate-500">Pattern / Truth</span><div className="font-semibold">{preview.summary.spatial_pattern} · {preview.summary.primary_condition}</div></div>
                  <div><span className="text-slate-500">Weather / Quality</span><div className="font-semibold">{preview.summary.weather_category} · {preview.summary.image_quality_category}</div></div>
                  <div><span className="text-slate-500">Energy savings</span><div className="font-semibold">{fmtNum(preview.summary.energy_savings_pct, 1, '%')} ({preview.summary.mission_status})</div></div>
                  <div><span className="text-slate-500">Spray savings</span><div className="font-semibold">{fmtNum(preview.summary.spray_savings_pct, 1, '%')}</div></div>
                  <div><span className="text-slate-500">Recall / Missed</span><div className="font-semibold">{preview.summary.area_recall !== null ? `${(preview.summary.area_recall * 100).toFixed(1)}%` : 'N/A'} / {preview.summary.fn_m2} m²</div></div>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
                  <GridView
                    title="1. Synthetic Ground Truth"
                    grid={preview.ground_truth_grid}
                    colorMap={{ 0: '#dcfce7', 1: '#f59e0b', 2: '#dc2626', 3: '#3b82f6' }}
                    legend={[
                      { label: 'Healthy', color: '#dcfce7' },
                      { label: 'Early Blight', color: '#f59e0b' },
                      { label: 'Late Blight', color: '#dc2626' },
                      { label: 'Water stress', color: '#3b82f6' },
                    ]}
                  />
                  <div className="rounded-lg border border-slate-200 bg-white p-3">
                    <div className="mb-2 text-xs font-semibold text-slate-700">2. Observed Aerial Image</div>
                    {preview.observed_image_data_uri && (
                      <img src={preview.observed_image_data_uri} alt="Observed synthetic aerial field" className="w-full rounded border border-slate-100" />
                    )}
                  </div>
                  <GridView
                    title="3. Detected AOIs & Errors"
                    grid={preview.overlay_grid}
                    colorMap={{ 0: '#f1f5f9', 1: '#16a34a', 2: '#dc2626', 3: '#f59e0b', 4: '#7c3aed' }}
                    legend={[
                      { label: 'Detected TP', color: '#16a34a' },
                      { label: 'Missed FN', color: '#dc2626' },
                      { label: 'False Pos', color: '#f59e0b' },
                      { label: 'Unvisited AOI', color: '#7c3aed' },
                    ]}
                  />
                  <div className="rounded-lg border border-slate-200 bg-white p-3">
                    <div className="mb-2 text-xs font-semibold text-slate-700">4. Drone Inspection Route</div>
                    <svg viewBox={`0 0 ${preview.width_m} ${preview.height_m}`} className="w-full rounded border border-slate-100 bg-emerald-50/40">
                      <polyline
                        fill="none"
                        stroke="#0284c7"
                        strokeWidth={Math.max(0.8, preview.width_m * 0.012)}
                        points={preview.route_points_m.map((p) => `${p[0]},${p[1]}`).join(' ')}
                      />
                      {preview.aois.map((a) => (
                        <circle
                          key={a.aoi_id}
                          cx={a.center_x_m}
                          cy={a.center_y_m}
                          r={Math.max(1.5, preview.width_m * 0.025)}
                          fill={a.visited ? '#16a34a' : '#7c3aed'}
                        />
                      ))}
                    </svg>
                    <div className="mt-2 text-[10px] text-slate-500">
                      {preview.aois.filter((a) => a.visited).length} visited / {preview.aois.length} AOIs
                    </div>
                  </div>
                  <GridView
                    title="5. Proposed Treatment Buffers"
                    grid={preview.treatment_mask}
                    colorMap={{ 0: '#f1f5f9', 1: '#059669' }}
                    legend={[
                      { label: 'Untreated', color: '#f1f5f9' },
                      { label: 'Targeted spray', color: '#059669' },
                    ]}
                  />
                </div>
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
};
