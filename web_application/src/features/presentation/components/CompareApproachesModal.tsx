import React, { useEffect, useState } from 'react';
import { Pause, Play, RotateCcw, Sparkles, Square, X } from 'lucide-react';
import {
  BATTERY_PLAN_CONFIG,
  FIELD_ZONES,
  SURVEY_OVERVIEW,
} from '../data/fieldSurveyData';

interface CompareApproachesModalProps {
  onClose: () => void;
  reducedMotion?: boolean;
}

const SIMULATION_STAGES = [
  { step: 0, label: 'Ready — Press Play Simulation to compare workflows on the 646.87 m² (6×6) field.' },
  { step: 1, label: '1. Traditional farmer walk begins from field edge (manual spot checking).' },
  { step: 2, label: '2. Traditional walk covers a partial path; many zones remain uninspected.' },
  { step: 3, label: '3. AgriVyaan performs whole-field aerial scan across all 36 zones (646.87 m²).' },
  { step: 4, label: '4. Stage 1 flags 7 weak vegetation zones (28 m², 4.33% of surveyed area).' },
  { step: 5, label: '5. Multi-signal fusion ranks inspection priority for each flagged zone.' },
  { step: 6, label: '6. Battery-aware planner connects 5 priority waypoints: B4 → E2 → F5 → C5 → E5 (81.7 m).' },
  { step: 7, label: '7. Stage 2 captures close-up evidence; operator verifies before any action.' },
  { step: 8, label: '8. Side-by-side workflow comparison complete (illustrative assumptions + survey metrics).' },
] as const;

// Traditional manual walk visits a subset of 14 tiles along a serpentine path
const MANUAL_PATH_ORDER = [
  'A1', 'B1', 'C1', 'D1', 'D2', 'C2', 'B2', 'A2', 'A3', 'B3', 'C3', 'D3', 'E3', 'E4',
];

export const CompareApproachesModal: React.FC<CompareApproachesModalProps> = ({
  onClose,
  reducedMotion = false,
}) => {
  const [stage, setStage] = useState<number>(0);
  const [playing, setPlaying] = useState<boolean>(false);

  useEffect(() => {
    if (!playing) return;
    if (stage >= 8) {
      setPlaying(false);
      return;
    }
    const delay = reducedMotion ? 350 : 1050;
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
  const manualTimeMin = Number(((manualVisitedCount * 0.45)).toFixed(1)); // assumption: ~27s per zone walk+look

  // AgriVyaan progress
  const agriScanPct = stage >= 3 ? 100 : 0;
  const agriWaypointsActive =
    stage >= 6 ? 5 : stage === 5 ? 3 : 0;
  const agriRouteTimeS = stage >= 6 ? BATTERY_PLAN_CONFIG.estimatedRouteTimeS : stage >= 3 ? 35 : 0;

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
        background: 'rgba(5, 12, 8, 0.82)',
        backdropFilter: 'blur(12px)',
        display: 'grid',
        placeItems: 'center',
        padding: 16,
      }}
      onClick={onClose}
    >
      <div
        className="pres-glass"
        onClick={(e) => e.stopPropagation()}
        style={{
          width: 'min(1120px, 100%)',
          maxHeight: '92dvh',
          overflowY: 'auto',
          padding: 18,
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
          background: 'var(--bg-elevated)',
        }}
      >
        {/* Modal Header */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <span className="pres-pill warm" style={{ fontSize: '0.68rem' }}>
                Illustrative workflow simulation — not a controlled field trial
              </span>
            </div>
            <h2 className="pres-display" style={{ margin: '6px 0 0', fontSize: '1.35rem', color: 'var(--text)' }}>
              Compare Farming Approaches: Manual Scouting vs AgriVyaan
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
              padding: '6px 12px',
              borderRadius: 999,
              border: '1px solid var(--border)',
              background: 'var(--surface-solid)',
              color: 'var(--text)',
              cursor: 'pointer',
              fontSize: '0.78rem',
              fontWeight: 700,
            }}
          >
            <X size={15} /> Close
          </button>
        </div>

        {/* Playback Controls + Stage Status */}
        <div
          style={{
            padding: '10px 12px',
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

          <div style={{ fontSize: '0.76rem', fontWeight: 600, color: 'var(--accent)', flex: 1, minWidth: 220 }}>
            {SIMULATION_STAGES[stage]?.label}
          </div>
        </div>

        {/* Side-by-Side 2D Field Comparison */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 14 }}>
          {/* LEFT: Traditional Manual Scouting */}
          <div style={{ padding: 12, borderRadius: 12, background: 'var(--bg)', border: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <strong style={{ fontSize: '0.9rem' }}>1. Traditional Manual Scouting</strong>
              <span className="tabular-nums" style={{ fontSize: '0.72rem', color: 'var(--warn)', fontWeight: 700 }}>
                {manualCoveragePct}% walked ({manualVisitedCount}/36 zones)
              </span>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, minmax(0, 1fr))', gap: 4, aspectRatio: '16 / 10' }}>
              {FIELD_ZONES.map((z) => {
                const visited = manualVisitedSet.has(z.id);
                return (
                  <div
                    key={z.id}
                    style={{
                      borderRadius: 5,
                      border: visited ? '1.5px solid var(--warn)' : '1px solid var(--border)',
                      background: visited
                        ? 'color-mix(in srgb, var(--warn) 24%, var(--bg-elevated))'
                        : 'var(--bg-elevated)',
                      color: visited ? 'var(--text)' : 'var(--subtle)',
                      fontSize: '0.62rem',
                      fontWeight: visited ? 700 : 500,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      transition: reducedMotion ? 'none' : 'all 260ms ease',
                    }}
                  >
                    {z.id}
                  </div>
                );
              })}
            </div>

            <div style={{ height: 6, borderRadius: 999, background: 'rgba(128,128,128,0.18)', overflow: 'hidden' }}>
              <div style={{ width: `${manualCoveragePct}%`, height: '100%', background: 'var(--warn)', transition: 'width 300ms ease' }} />
            </div>

            <div style={{ fontSize: '0.72rem', color: 'var(--muted)', lineHeight: 1.4 }}>
              Farmer walks rows manually; uninspected zones remain uncertain, often leading to broader precautionary action.
            </div>
          </div>

          {/* RIGHT: AgriVyaan Targeted Scouting */}
          <div style={{ padding: 12, borderRadius: 12, background: 'var(--bg)', border: '1.5px solid var(--accent)', display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <strong style={{ fontSize: '0.9rem', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                <Sparkles size={14} color="var(--accent)" /> 2. AgriVyaan Targeted Scouting
              </strong>
              <span className="tabular-nums" style={{ fontSize: '0.72rem', color: 'var(--ok)', fontWeight: 700 }}>
                {agriScanPct}% scanned · {agriWaypointsActive}/5 priority targets
              </span>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, minmax(0, 1fr))', gap: 4, aspectRatio: '16 / 10' }}>
              {FIELD_ZONES.map((z) => {
                const scanned = stage >= 3;
                const showAnomaly = stage >= 4 && z.weakVegetation;
                const showRouteOrder = stage >= 6 && z.plannedOrder;
                const showCloseup = stage >= 7 && z.hasCapturedCloseup;

                let bg = 'var(--bg-elevated)';
                let border = '1px solid var(--border)';
                if (showCloseup) {
                  bg = 'rgba(59, 130, 246, 0.25)';
                  border = '1.5px solid #3b82f6';
                } else if (showRouteOrder) {
                  bg = 'rgba(249, 115, 22, 0.26)';
                  border = '1.5px solid #f97316';
                } else if (showAnomaly) {
                  bg = 'rgba(240, 179, 66, 0.25)';
                  border = '1.5px solid #f0b342';
                } else if (scanned) {
                  bg = 'color-mix(in srgb, var(--ok) 12%, var(--bg-elevated))';
                  border = '1px solid color-mix(in srgb, var(--ok) 40%, transparent)';
                }

                return (
                  <div
                    key={z.id}
                    style={{
                      borderRadius: 5,
                      border,
                      background: bg,
                      color: 'var(--text)',
                      fontSize: '0.62rem',
                      fontWeight: showRouteOrder || showAnomaly ? 800 : 600,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: 2,
                      transition: reducedMotion ? 'none' : 'all 260ms ease',
                    }}
                  >
                    <span>{z.id}</span>
                    {showRouteOrder && (
                      <span style={{ fontSize: '0.54rem', color: '#f97316' }}>#{z.plannedOrder}</span>
                    )}
                  </div>
                );
              })}
            </div>

            <div style={{ height: 6, borderRadius: 999, background: 'rgba(128,128,128,0.18)', overflow: 'hidden' }}>
              <div style={{ width: `${agriScanPct}%`, height: '100%', background: 'var(--ok)', transition: 'width 300ms ease' }} />
            </div>

            <div style={{ fontSize: '0.72rem', color: 'var(--muted)', lineHeight: 1.4 }}>
              Whole-field scan flags 7 weak zones (4.33%), ranks priority, plans 81.7 m route, and captures close-ups for human verification.
            </div>
          </div>
        </div>

        {/* Quantitative Workflow Metrics Bar Comparison */}
        <div style={{ padding: 12, borderRadius: 12, background: 'var(--bg)', border: '1px solid var(--border)', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12 }}>
          <div>
            <div style={{ fontSize: '0.72rem', fontWeight: 700, marginBottom: 4 }}>Field Coverage (%)</div>
            <div style={{ fontSize: '0.68rem', color: 'var(--muted)', marginBottom: 3 }}>Traditional (walked): {manualCoveragePct}%</div>
            <div style={{ height: 7, borderRadius: 999, background: 'rgba(128,128,128,0.18)', marginBottom: 6 }}>
              <div style={{ width: `${manualCoveragePct}%`, height: '100%', background: 'var(--warn)', borderRadius: 999 }} />
            </div>
            <div style={{ fontSize: '0.68rem', color: 'var(--muted)', marginBottom: 3 }}>AgriVyaan (aerial scan): {agriScanPct}% ({SURVEY_OVERVIEW.areaM2} m²)</div>
            <div style={{ height: 7, borderRadius: 999, background: 'rgba(128,128,128,0.18)' }}>
              <div style={{ width: `${agriScanPct}%`, height: '100%', background: 'var(--ok)', borderRadius: 999 }} />
            </div>
          </div>

          <div>
            <div style={{ fontSize: '0.72rem', fontWeight: 700, marginBottom: 4 }}>Targeted Inspection Workload</div>
            <div style={{ fontSize: '0.68rem', color: 'var(--muted)', marginBottom: 3 }}>Traditional (est. walk): {manualVisitedCount} zones · ~{manualTimeMin} min</div>
            <div style={{ fontSize: '0.68rem', color: 'var(--muted)', marginBottom: 3 }}>AgriVyaan (prioritised): 5 waypoints · {BATTERY_PLAN_CONFIG.routeDistanceM} m · {agriRouteTimeS} s est.</div>
            <div style={{ fontSize: '0.66rem', color: 'var(--subtle)', marginTop: 4 }}>
              Note: Traditional walk time uses an illustrative 27 s/zone assumption; AgriVyaan route time is a planning estimate.
            </div>
          </div>

          <div>
            <div style={{ fontSize: '0.72rem', fontWeight: 700, marginBottom: 4 }}>Verification &amp; Decision Support</div>
            <div style={{ fontSize: '0.68rem', color: 'var(--muted)', lineHeight: 1.45 }}>
              • Manual: memory-based, no geotagged close-up audit trail.<br />
              • AgriVyaan: 7 weak zones ranked, close-up evidence captured, human verification before action.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
