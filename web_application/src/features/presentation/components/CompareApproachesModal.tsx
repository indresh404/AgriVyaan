import React, { useEffect, useState } from 'react';
import {
  Camera,
  CheckCircle2,
  Crosshair,
  Droplets,
  Pause,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Sprout,
  Square,
  X,
  Zap,
} from 'lucide-react';
import {
  BATTERY_PLAN_CONFIG,
  FIELD_ZONES,
} from '../data/fieldSurveyData';

interface CompareApproachesModalProps {
  onClose: () => void;
  reducedMotion?: boolean;
}

interface SimSeriesStats {
  mean: number;
  median: number;
  p10: number;
  p90: number;
}

interface SimGroupRow {
  group: string;
  count: number;
  median_energy_savings_pct: number;
  median_pesticide_savings_pct: number;
  median_spray_savings_pct: number;
  median_recall: number | null;
}

interface Sim10kData {
  completed_scenarios: number;
  aggregate: {
    scenarios_evaluated: number;
    healthy_only_count: number;
    blanket_recommended_count: number;
    missions_within_budget_pct: number;
    pct_meeting_recall_target: number;
    pesticide_savings_pct: SimSeriesStats;
    water_savings_pct: SimSeriesStats;
    cost_savings_pct: SimSeriesStats;
    spray_savings_pct: SimSeriesStats;
    energy_savings_pct: SimSeriesStats;
    area_recall: SimSeriesStats;
    by_spatial_pattern: SimGroupRow[];
    by_image_quality: SimGroupRow[];
    by_weather: SimGroupRow[];
  };
}

const SIMULATION_STAGES = [
  { step: 0, label: 'Ready — Press Play Simulation to compare workflows on the 646.87 m² (6×6) crop field.' },
  { step: 1, label: '1. Traditional farmer walk begins from field edge (manual spot checking).' },
  { step: 2, label: '2. Traditional walk covers only 14/36 crop boxes; uninspected zones trigger blanket spraying.' },
  { step: 3, label: '3. AgriVyaan performs whole-field aerial scan across all 36 crop boxes (646.87 m²).' },
  { step: 4, label: '4. Stage 1 flags 7 weak vegetation boxes (28 m², 4.33% of surveyed crop).' },
  { step: 5, label: '5. Multi-signal fusion ranks inspection priority for each flagged crop box.' },
  { step: 6, label: '6. Battery-aware planner connects 5 priority waypoints: B4 → E2 → F5 → C5 → E5 (81.7 m).' },
  { step: 7, label: '7. Stage 2 captures close-up leaf evidence; operator verifies before any spraying.' },
  { step: 8, label: '8. Complete — Spot-only spraying (~4.3% area) vs blanket spraying (100% area).' },
] as const;

// Traditional manual walk visits a subset of 14 tiles along a serpentine path
const MANUAL_PATH_ORDER = [
  'A1', 'B1', 'C1', 'D1', 'D2', 'C2', 'B2', 'A2', 'A3', 'B3', 'C3', 'D3', 'E3', 'E4',
];

const PATTERN_LABELS: Record<string, string> = {
  early_stage: 'Early Stage',
  isolated_outbreak: 'Isolated Outbreak',
  clustered_infestation: 'Clustered Infestation',
  mixed_stress: 'Mixed Stress',
  scattered_hotspots: 'Scattered Hotspots',
  healthy_only: 'Healthy Only',
  env_anomaly: 'Env Anomaly',
  widespread: 'Widespread',
};

const GROUP_LABELS: Record<string, string> = {
  clear: 'Clear',
  shadowed: 'Shadowed',
  blurred: 'Blurred',
  low_light: 'Low Light',
  normal_daylight: 'Normal Daylight',
  cool_humid: 'Cool & Humid',
  hot_dry: 'Hot & Dry',
  rainy_overcast: 'Rainy / Overcast',
};

export const CompareApproachesModal: React.FC<CompareApproachesModalProps> = ({
  onClose,
  reducedMotion = false,
}) => {
  const [stage, setStage] = useState<number>(0);
  const [playing, setPlaying] = useState<boolean>(false);
  const [sim10k, setSim10k] = useState<Sim10kData | null>(null);
  const [simTab, setSimTab] = useState<'overview' | 'patterns' | 'conditions'>('overview');

  useEffect(() => {
    let cancelled = false;
    fetch('/simulation_10000.json')
      .then((res) => (res.ok ? res.json() : null))
      .then((data: Sim10kData | null) => {
        if (!cancelled && data?.aggregate) setSim10k(data);
      })
      .catch(() => {
        /* fallback handled gracefully below */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!playing) return;
    if (stage >= 8) {
      setPlaying(false);
      return;
    }
    const delay = reducedMotion ? 350 : 1000;
    const timer = window.setTimeout(() => {
      setStage((s) => Math.min(8, s + 1));
    }, delay);
    return () => window.clearTimeout(timer);
  }, [playing, stage, reducedMotion]);

  const handlePlay = () => {
    if (stage >= 8) setStage(0);
    setPlaying(true);
  };

  const handleReplay = () => {
    setStage(0);
    setPlaying(true);
  };

  const handleReset = () => {
    setPlaying(false);
    setStage(0);
  };

  // Manual progress
  const manualVisitedCount =
    stage === 0 ? 0 : stage === 1 ? 5 : stage >= 2 ? MANUAL_PATH_ORDER.length : 0;
  const manualVisitedSet = new Set(MANUAL_PATH_ORDER.slice(0, manualVisitedCount));
  const manualCoveragePct = Math.round((manualVisitedCount / 36) * 100);
  const manualTimeMin = Number((manualVisitedCount * 0.45).toFixed(1));
  const manualSprayAreaPct = stage >= 2 ? 100 : 0; // blanket precautionary spraying

  // AgriVyaan progress
  const agriScanPct = stage >= 3 ? 100 : 0;
  const agriRouteTimeS = stage >= 6 ? BATTERY_PLAN_CONFIG.estimatedRouteTimeS : stage >= 3 ? 35 : 0;
  const agriSprayAreaPct = stage >= 7 ? 4.33 : 0; // spot-only spraying on flagged weak area

  const agg = sim10k?.aggregate;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Compare Farming Approaches Workflow Simulation"
      className="pres-no-print"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 70,
        background: 'rgba(5, 12, 8, 0.85)',
        backdropFilter: 'blur(12px)',
        display: 'grid',
        placeItems: 'center',
        padding: 14,
      }}
      onClick={onClose}
    >
      <div
        className="pres-glass"
        onClick={(e) => e.stopPropagation()}
        style={{
          width: 'min(1180px, 100%)',
          maxHeight: '94dvh',
          overflowY: 'auto',
          padding: 20,
          display: 'flex',
          flexDirection: 'column',
          gap: 14,
          background: 'var(--bg-elevated)',
        }}
      >
        {/* Modal Header */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <span className="pres-pill warm" style={{ fontSize: '0.7rem' }}>
                Field Survey (646.87 m²) + 10,000-Scenario Simulation
              </span>
            </div>
            <h2 className="pres-display" style={{ margin: '6px 0 0', fontSize: '1.4rem', color: 'var(--text)' }}>
              Compare Farming Approaches: Blanket Manual vs AgriVyaan Spot-Targeted
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close simulation"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 5,
              padding: '7px 14px',
              borderRadius: 999,
              border: '1px solid var(--border)',
              background: 'var(--surface-solid)',
              color: 'var(--text)',
              cursor: 'pointer',
              fontSize: '0.8rem',
              fontWeight: 700,
            }}
          >
            <X size={15} /> Close
          </button>
        </div>

        {/* Playback Controls + Stage Status */}
        <div
          style={{
            padding: '10px 14px',
            borderRadius: 12,
            background: 'var(--bg)',
            border: '1px solid var(--border)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 12,
            flexWrap: 'wrap',
          }}
        >
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {!playing ? (
              <button
                type="button"
                onClick={handlePlay}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 5,
                  padding: '6px 14px',
                  borderRadius: 999,
                  border: 'none',
                  background: 'var(--accent)',
                  color: 'var(--accent-contrast)',
                  fontWeight: 700,
                  fontSize: '0.78rem',
                  cursor: 'pointer',
                }}
              >
                <Play size={14} /> {stage > 0 && stage < 8 ? 'Resume' : 'Play Simulation'}
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setPlaying(false)}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 5,
                  padding: '6px 14px',
                  borderRadius: 999,
                  border: '1px solid var(--warn)',
                  background: 'color-mix(in srgb, var(--warn) 16%, transparent)',
                  color: 'var(--warn)',
                  fontWeight: 700,
                  fontSize: '0.78rem',
                  cursor: 'pointer',
                }}
              >
                <Pause size={14} /> Pause
              </button>
            )}

            <button
              type="button"
              onClick={handleReplay}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 5,
                padding: '6px 12px',
                borderRadius: 999,
                border: '1px solid var(--border)',
                background: 'var(--surface-solid)',
                color: 'var(--text)',
                fontWeight: 600,
                fontSize: '0.76rem',
                cursor: 'pointer',
              }}
            >
              <RotateCcw size={13} /> Replay
            </button>

            <button
              type="button"
              onClick={handleReset}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 5,
                padding: '6px 12px',
                borderRadius: 999,
                border: '1px solid var(--border)',
                background: 'var(--surface-solid)',
                color: 'var(--muted)',
                fontWeight: 600,
                fontSize: '0.76rem',
                cursor: 'pointer',
              }}
            >
              <Square size={12} /> Reset
            </button>
          </div>

          <div style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--accent)', flex: 1, minWidth: 220 }}>
            {SIMULATION_STAGES[stage]?.label}
          </div>
        </div>

        {/* Side-by-Side 2D Crop Field Comparison (6x6 Crop Plot Boxes) */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 14 }}>
          {/* LEFT: Traditional Manual Scouting & Blanket Spray */}
          <div style={{ padding: 14, borderRadius: 14, background: 'var(--bg)', border: '1px solid rgba(240, 179, 66, 0.45)', display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
              <strong style={{ fontSize: '0.94rem' }}>1. Traditional Manual Scouting + Blanket Spray</strong>
              <span className="tabular-nums" style={{ fontSize: '0.74rem', color: 'var(--warn)', fontWeight: 800 }}>
                {manualCoveragePct}% walked · {manualSprayAreaPct}% sprayed
              </span>
            </div>

            {/* 6x6 Crop Plot Grid */}
            <div
              style={{
                padding: 8,
                borderRadius: 12,
                background: 'linear-gradient(180deg, rgba(48, 38, 24, 0.55) 0%, rgba(32, 26, 18, 0.72) 100%)',
                border: '1px solid rgba(160, 130, 90, 0.3)',
              }}
            >
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, minmax(0, 1fr))', gap: 6, aspectRatio: '16 / 10' }}>
                {FIELD_ZONES.map((z) => {
                  const visited = manualVisitedSet.has(z.id);
                  const blanketSprayed = stage >= 2;
                  return (
                    <div
                      key={z.id}
                      title={`${z.id} — ${visited ? 'Walked manually' : 'Uninspected'} ${blanketSprayed ? '(Blanket sprayed)' : ''}`}
                      style={{
                        borderRadius: 7,
                        border: visited ? '1.5px solid var(--warn)' : '1px solid rgba(120, 150, 110, 0.28)',
                        background: blanketSprayed
                          ? visited
                            ? 'rgba(240, 179, 66, 0.26)'
                            : 'rgba(235, 87, 87, 0.16)'
                          : 'rgba(46, 94, 58, 0.28)',
                        color: 'var(--text)',
                        fontSize: '0.62rem',
                        fontWeight: visited ? 800 : 600,
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: 2,
                        transition: reducedMotion ? 'none' : 'all 260ms ease',
                      }}
                    >
                      <Sprout size={12} style={{ color: visited ? 'var(--warn)' : '#6cc282', opacity: 0.9 }} />
                      <span>{z.id}</span>
                      {blanketSprayed && (
                        <span style={{ fontSize: '0.5rem', color: visited ? 'var(--warn)' : '#ff9999', fontWeight: 700 }}>
                          SPRAY
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            <div style={{ height: 7, borderRadius: 999, background: 'rgba(128,128,128,0.18)', overflow: 'hidden' }}>
              <div style={{ width: `${manualCoveragePct}%`, height: '100%', background: 'var(--warn)', transition: 'width 300ms ease' }} />
            </div>

            <div style={{ fontSize: '0.74rem', color: 'var(--muted)', lineHeight: 1.45 }}>
              Farmer walks only 14/36 crop boxes (~{manualTimeMin} min). Because 22 boxes remain uninspected, the whole field (<strong>100% / 646.87 m²</strong>) is blanket-sprayed as a precaution.
            </div>
          </div>

          {/* RIGHT: AgriVyaan Targeted Scouting & Spot Spray */}
          <div style={{ padding: 14, borderRadius: 14, background: 'var(--bg)', border: '1.5px solid var(--accent)', display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
              <strong style={{ fontSize: '0.94rem', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                <Sparkles size={15} color="var(--accent)" /> 2. AgriVyaan Aerial + Spot-Only Spray
              </strong>
              <span className="tabular-nums" style={{ fontSize: '0.74rem', color: 'var(--ok)', fontWeight: 800 }}>
                {agriScanPct}% scanned · {agriSprayAreaPct}% sprayed
              </span>
            </div>

            {/* 6x6 Crop Plot Grid */}
            <div
              style={{
                padding: 8,
                borderRadius: 12,
                background: 'linear-gradient(180deg, rgba(22, 48, 30, 0.7) 0%, rgba(14, 30, 20, 0.85) 100%)',
                border: '1px solid rgba(84, 214, 134, 0.35)',
              }}
            >
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, minmax(0, 1fr))', gap: 6, aspectRatio: '16 / 10' }}>
                {FIELD_ZONES.map((z) => {
                  const scanned = stage >= 3;
                  const showAnomaly = stage >= 4 && z.weakVegetation;
                  const showRouteOrder = stage >= 6 && z.plannedOrder;
                  const showCloseup = stage >= 7 && z.hasCapturedCloseup;

                  let bg = 'rgba(46, 94, 58, 0.28)';
                  let border = '1px solid rgba(84, 214, 134, 0.25)';
                  if (showCloseup) {
                    bg = 'rgba(56, 189, 248, 0.24)';
                    border = '1.5px solid #38bdf8';
                  } else if (showRouteOrder) {
                    bg = 'rgba(249, 115, 22, 0.24)';
                    border = '1.5px solid #f97316';
                  } else if (showAnomaly) {
                    bg = 'rgba(240, 179, 66, 0.24)';
                    border = '1.5px solid #f0b342';
                  } else if (scanned) {
                    bg = 'rgba(84, 214, 134, 0.16)';
                    border = '1px solid rgba(84, 214, 134, 0.45)';
                  }

                  return (
                    <div
                      key={z.id}
                      title={`${z.id} — ${showCloseup ? 'Close-up verified & spot-treated' : showRouteOrder ? `Waypoint #${z.plannedOrder}` : showAnomaly ? 'Weak canopy flagged' : scanned ? 'Healthy crop verified' : 'Crop box'}`}
                      style={{
                        borderRadius: 7,
                        border,
                        background: bg,
                        color: 'var(--text)',
                        fontSize: '0.62rem',
                        fontWeight: showRouteOrder || showAnomaly ? 800 : 600,
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: 2,
                        transition: reducedMotion ? 'none' : 'all 260ms ease',
                      }}
                    >
                      {showCloseup ? (
                        <Camera size={12} color="#38bdf8" />
                      ) : showRouteOrder ? (
                        <Crosshair size={12} color="#f97316" />
                      ) : (
                        <Sprout size={12} color={showAnomaly ? '#f0b342' : '#54d686'} />
                      )}
                      <span>
                        {z.id}
                        {showRouteOrder ? ` #${z.plannedOrder}` : ''}
                      </span>
                      {showCloseup && (
                        <span style={{ fontSize: '0.48rem', color: '#7dd3fc', fontWeight: 800 }}>SPOT</span>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            <div style={{ height: 7, borderRadius: 999, background: 'rgba(128,128,128,0.18)', overflow: 'hidden' }}>
              <div style={{ width: `${agriScanPct}%`, height: '100%', background: 'var(--ok)', transition: 'width 300ms ease' }} />
            </div>

            <div style={{ fontSize: '0.74rem', color: 'var(--muted)', lineHeight: 1.45 }}>
              Whole-field scan covers <strong>100% (36/36 crop boxes)</strong>, isolates 7 weak boxes (4.33%), routes 5 waypoints ({BATTERY_PLAN_CONFIG.routeDistanceM} m, {agriRouteTimeS}s est.), and sprays <strong>only confirmed spots</strong>.
            </div>
          </div>
        </div>

        {/* Crop Box Legend */}
        <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap', fontSize: '0.72rem', color: 'var(--muted)', padding: '2px 4px' }}>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
            <Sprout size={13} color="#54d686" /> Healthy crop box
          </span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
            <Sprout size={13} color="#f0b342" /> Weak canopy / walked
          </span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
            <Crosshair size={13} color="#f97316" /> Priority waypoint (#1–#5)
          </span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
            <Camera size={13} color="#38bdf8" /> Close-up verified &amp; spot-sprayed
          </span>
        </div>

        {/* BEFORE vs AFTER & SPRAYING COMPARISON GRAPHS */}
        <div style={{ padding: 14, borderRadius: 14, background: 'var(--bg)', border: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
            <strong style={{ fontSize: '0.95rem' }}>Before vs After · Spraying, Coverage &amp; Effort Comparison</strong>
            <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>
              Comparing Traditional Blanket Spray vs AgriVyaan Spot-Targeted Treatment
            </span>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))', gap: 12 }}>
            {/* Graph 1: Spraying Area Before vs After */}
            <div style={{ padding: 12, borderRadius: 10, background: 'var(--surface-solid)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Droplets size={14} color="var(--accent-cool)" /> Area Sprayed (Before vs After)
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--bad)', marginBottom: 3, display: 'flex', justifyContent: 'space-between' }}>
                <span>Before (Blanket Precautionary)</span>
                <strong className="tabular-nums">100.0% (646.9 m²)</strong>
              </div>
              <div style={{ height: 10, borderRadius: 999, background: 'rgba(128,128,128,0.18)', marginBottom: 10, overflow: 'hidden' }}>
                <div style={{ width: '100%', height: '100%', background: 'var(--bad)', borderRadius: 999 }} />
              </div>

              <div style={{ fontSize: '0.72rem', color: 'var(--ok)', marginBottom: 3, display: 'flex', justifyContent: 'space-between' }}>
                <span>After (AgriVyaan Spot-Only)</span>
                <strong className="tabular-nums">4.3% (28.0 m²)</strong>
              </div>
              <div style={{ height: 10, borderRadius: 999, background: 'rgba(128,128,128,0.18)', overflow: 'hidden' }}>
                <div style={{ width: '4.33%', minWidth: 8, height: '100%', background: 'var(--ok)', borderRadius: 999 }} />
              </div>
              <div style={{ fontSize: '0.68rem', color: 'var(--muted)', marginTop: 8 }}>
                <strong>~95.7%</strong> of healthy crop avoids unnecessary chemical spray on the surveyed plot.
              </div>
            </div>

            {/* Graph 2: Field Visibility Coverage */}
            <div style={{ padding: 12, borderRadius: 10, background: 'var(--surface-solid)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
                <CheckCircle2 size={14} color="var(--ok)" /> Field Visibility Coverage
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--warn)', marginBottom: 3, display: 'flex', justifyContent: 'space-between' }}>
                <span>Manual Walk (14/36 boxes)</span>
                <strong className="tabular-nums">39%</strong>
              </div>
              <div style={{ height: 10, borderRadius: 999, background: 'rgba(128,128,128,0.18)', marginBottom: 10, overflow: 'hidden' }}>
                <div style={{ width: '39%', height: '100%', background: 'var(--warn)', borderRadius: 999 }} />
              </div>

              <div style={{ fontSize: '0.72rem', color: 'var(--ok)', marginBottom: 3, display: 'flex', justifyContent: 'space-between' }}>
                <span>AgriVyaan Aerial Scan (36/36)</span>
                <strong className="tabular-nums">100%</strong>
              </div>
              <div style={{ height: 10, borderRadius: 999, background: 'rgba(128,128,128,0.18)', overflow: 'hidden' }}>
                <div style={{ width: '100%', height: '100%', background: 'var(--ok)', borderRadius: 999 }} />
              </div>
              <div style={{ fontSize: '0.68rem', color: 'var(--muted)', marginTop: 8 }}>
                Every hidden interior zone (like Zone C3) is screened before pests spread row-to-row.
              </div>
            </div>

            {/* Graph 3: Pesticide, Water & Energy Savings (10k Median) */}
            <div style={{ padding: 12, borderRadius: 10, background: 'var(--surface-solid)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Zap size={14} color="var(--accent)" /> Resource &amp; Energy Sparing (10k Sim)
              </div>
              {[
                { label: 'Pesticide & Water Saved', val: agg?.pesticide_savings_pct.median ?? 92.58, col: 'var(--ok)' },
                { label: 'Drone Energy Saved', val: agg?.energy_savings_pct.median ?? 91.93, col: 'var(--accent-cool)' },
                { label: 'Recall Target Met', val: agg?.pct_meeting_recall_target ?? 89.62, col: 'var(--accent)' },
              ].map((bar) => (
                <div key={bar.label} style={{ marginBottom: 6 }}>
                  <div style={{ fontSize: '0.7rem', display: 'flex', justifyContent: 'space-between', marginBottom: 2 }}>
                    <span style={{ color: 'var(--muted)' }}>{bar.label}</span>
                    <strong className="tabular-nums" style={{ color: bar.col }}>{bar.val.toFixed(1)}%</strong>
                  </div>
                  <div style={{ height: 7, borderRadius: 999, background: 'rgba(128,128,128,0.18)', overflow: 'hidden' }}>
                    <div style={{ width: `${Math.min(100, bar.val)}%`, height: '100%', background: bar.col, borderRadius: 999 }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* 10,000-SCENARIO SYNTHETIC SIMULATION GRAPHS */}
        <div style={{ padding: 14, borderRadius: 14, background: 'var(--bg)', border: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <div>
              <strong style={{ fontSize: '0.96rem', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <ShieldCheck size={16} color="var(--accent)" />
                10,000-Scenario Simulation Benchmarks (0.4–4.0 ha Fields)
              </strong>
              <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>
                Synthetic Monte Carlo simulation (seed 42 · {agg?.scenarios_evaluated?.toLocaleString() ?? '10,000'} scenarios · {agg?.missions_within_budget_pct ?? 100}% within battery budget)
              </div>
            </div>

            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {[
                { id: 'overview' as const, label: 'Savings & Recall' },
                { id: 'patterns' as const, label: 'By Pest Spread Pattern (8)' },
                { id: 'conditions' as const, label: 'By Weather & Image Quality' },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setSimTab(t.id)}
                  className="pres-pill"
                  style={{
                    cursor: 'pointer',
                    fontSize: '0.72rem',
                    padding: '4px 11px',
                    background: simTab === t.id ? 'var(--accent)' : 'var(--surface-solid)',
                    color: simTab === t.id ? 'var(--accent-contrast)' : 'var(--text)',
                    border: `1px solid ${simTab === t.id ? 'var(--accent)' : 'var(--border)'}`,
                  }}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          {simTab === 'overview' && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 10 }}>
              {[
                { title: 'Pesticide Saved', s: agg?.pesticide_savings_pct ?? { mean: 89.14, median: 92.58, p10: 79.0, p90: 100 }, col: 'var(--ok)' },
                { title: 'Water Saved', s: agg?.water_savings_pct ?? { mean: 89.14, median: 92.58, p10: 79.0, p90: 100 }, col: 'var(--accent-cool)' },
                { title: 'Cost Saved (₹)', s: agg?.cost_savings_pct ?? { mean: 89.14, median: 92.58, p10: 79.0, p90: 100 }, col: 'var(--accent)' },
                { title: 'Energy Saved', s: agg?.energy_savings_pct ?? { mean: 91.02, median: 91.93, p10: 87.8, p90: 93.3 }, col: 'var(--warn)' },
              ].map((card) => (
                <div key={card.title} style={{ padding: 12, borderRadius: 10, background: 'var(--surface-solid)', border: '1px solid var(--border)' }}>
                  <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--muted)' }}>{card.title}</div>
                  <div className="tabular-nums" style={{ fontSize: '1.35rem', fontWeight: 800, color: card.col, marginTop: 2 }}>
                    {card.s.median.toFixed(1)}% <span style={{ fontSize: '0.7rem', fontWeight: 600, color: 'var(--muted)' }}>median</span>
                  </div>
                  <div style={{ height: 8, borderRadius: 999, background: 'rgba(128,128,128,0.18)', margin: '8px 0', position: 'relative', overflow: 'hidden' }}>
                    <div style={{ width: `${card.s.mean}%`, height: '100%', background: card.col, borderRadius: 999 }} />
                  </div>
                  <div style={{ fontSize: '0.67rem', color: 'var(--muted)', display: 'flex', justifyContent: 'space-between' }}>
                    <span>Mean: {card.s.mean.toFixed(1)}%</span>
                    <span>P10–P90: {card.s.p10.toFixed(0)}–{card.s.p90.toFixed(0)}%</span>
                  </div>
                </div>
              ))}
            </div>
          )}

          {simTab === 'patterns' && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 10 }}>
              {(agg?.by_spatial_pattern ?? []).map((row) => (
                <div key={row.group} style={{ padding: 10, borderRadius: 10, background: 'var(--surface-solid)', border: '1px solid var(--border)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', fontWeight: 700 }}>
                    <span>{PATTERN_LABELS[row.group] || row.group}</span>
                    <span className="tabular-nums" style={{ color: 'var(--muted)' }}>n={row.count}</span>
                  </div>
                  <div style={{ marginTop: 6, fontSize: '0.68rem', display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--ok)' }}>Spray Saved: <b>{row.median_pesticide_savings_pct.toFixed(1)}%</b></span>
                    <span style={{ color: 'var(--accent-cool)' }}>Energy Saved: <b>{row.median_energy_savings_pct.toFixed(1)}%</b></span>
                  </div>
                  <div style={{ height: 7, borderRadius: 999, background: 'rgba(128,128,128,0.18)', marginTop: 4, overflow: 'hidden' }}>
                    <div style={{ width: `${row.median_pesticide_savings_pct}%`, height: '100%', background: 'var(--ok)', borderRadius: 999 }} />
                  </div>
                </div>
              ))}
            </div>
          )}

          {simTab === 'conditions' && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 12 }}>
              <div style={{ padding: 12, borderRadius: 10, background: 'var(--surface-solid)', border: '1px solid var(--border)' }}>
                <div style={{ fontSize: '0.76rem', fontWeight: 700, marginBottom: 8 }}>Across Weather Conditions</div>
                {(agg?.by_weather ?? []).map((w) => (
                  <div key={w.group} style={{ marginBottom: 7 }}>
                    <div style={{ fontSize: '0.7rem', display: 'flex', justifyContent: 'space-between' }}>
                      <span>{GROUP_LABELS[w.group] || w.group} (n={w.count})</span>
                      <strong className="tabular-nums" style={{ color: 'var(--ok)' }}>{w.median_spray_savings_pct.toFixed(1)}% spray saved</strong>
                    </div>
                    <div style={{ height: 6, borderRadius: 999, background: 'rgba(128,128,128,0.18)', marginTop: 2 }}>
                      <div style={{ width: `${w.median_spray_savings_pct}%`, height: '100%', background: 'var(--ok)', borderRadius: 999 }} />
                    </div>
                  </div>
                ))}
              </div>

              <div style={{ padding: 12, borderRadius: 10, background: 'var(--surface-solid)', border: '1px solid var(--border)' }}>
                <div style={{ fontSize: '0.76rem', fontWeight: 700, marginBottom: 8 }}>Across Camera / Image Quality</div>
                {(agg?.by_image_quality ?? []).map((q) => (
                  <div key={q.group} style={{ marginBottom: 7 }}>
                    <div style={{ fontSize: '0.7rem', display: 'flex', justifyContent: 'space-between' }}>
                      <span>{GROUP_LABELS[q.group] || q.group} (n={q.count})</span>
                      <strong className="tabular-nums" style={{ color: 'var(--accent-cool)' }}>{q.median_spray_savings_pct.toFixed(1)}% spray saved</strong>
                    </div>
                    <div style={{ height: 6, borderRadius: 999, background: 'rgba(128,128,128,0.18)', marginTop: 2 }}>
                      <div style={{ width: `${q.median_spray_savings_pct}%`, height: '100%', background: 'var(--accent-cool)', borderRadius: 999 }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
