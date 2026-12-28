import { useState } from 'react';
import { BatteryCharging, Camera, Droplets, Footprints, History, Navigation } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import {
  BATTERY_PLAN_CONFIG,
  BATTERY_WAYPOINTS,
  FIELD_MEMORY_TIMELINE,
} from '../data/fieldSurveyData';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Field Memory & Battery Plan',
  steps: 1,
  adSeconds: 16,
  ad: 'full',
  sources: ['lab_to_field_ai_gap'],
  notes:
    'Simplified Field Memory timeline (20–24 Dec entered history vs 27 Dec captured close-ups) and estimated battery-reserve inspection plan (B4 -> E2 -> F5 -> C5 -> E5, 81.7 m, 110.4 s / 189 s budget).',
};

export default function FieldMemoryAndFlightPlanSlide({ active, reducedMotion }: SlideProps) {
  const [battery, setBattery] = useState<1 | 2>(1);
  const [selectedZone, setSelectedZone] = useState<string>('B4');

  const activeWp = BATTERY_WAYPOINTS.find((w) => w.zone === selectedZone) || BATTERY_WAYPOINTS[0];
  const usedPct =
    battery === 1
      ? Math.round((BATTERY_PLAN_CONFIG.estimatedRouteTimeS / BATTERY_PLAN_CONFIG.availableBudgetS) * 100)
      : 0;

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 12 }}>
      {/* Header */}
      <div style={{ flexShrink: 0, display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', gap: 12, flexWrap: 'wrap' }}>
        <div>
          <span className="pres-pill warm">Memory &amp; Operations</span>
          <AnimatedHeadline
            text="Field Memory & Smart Battery Plan"
            active={active}
            reducedMotion={reducedMotion}
            style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
          />
        </div>
        <div style={{ fontSize: '0.74rem', fontWeight: 700, color: 'var(--muted)' }}>
          Scan → Rank → <span style={{ color: 'var(--accent)' }}>Prioritise</span> → Inspect → Return
        </div>
      </div>

      {/* Two Simple, Clean Cards */}
      <div
        style={{
          flex: '1 1 0',
          minHeight: 0,
          display: 'grid',
          gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)',
          gap: 16,
        }}
      >
        {/* LEFT: Simple 4-Step Field Memory Timeline */}
        <div className="pres-glass" style={{ padding: 18, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 10 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontWeight: 800, fontSize: '0.96rem' }}>
              <History size={17} color="var(--warn)" /> Field Memory Timeline
            </div>
            <span style={{ fontSize: '0.68rem', color: 'var(--muted)' }}>Entered vs Captured</span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, flex: 1, justifyContent: 'center' }}>
            {FIELD_MEMORY_TIMELINE.map((ev) => {
              const isCaptured = ev.kind === 'captured_evidence';
              const color = isCaptured ? 'var(--accent-cool)' : 'var(--warn)';
              const Icon = isCaptured
                ? Camera
                : ev.kind === 'farmer_note'
                  ? Droplets
                  : ev.kind === 'operator_walk'
                    ? Footprints
                    : History;

              return (
                <div
                  key={ev.date}
                  style={{
                    padding: '10px 12px',
                    borderRadius: 10,
                    background: 'var(--bg-elevated)',
                    border: isCaptured ? `1.5px solid ${color}` : '1px dashed var(--border-strong)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 4,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: '0.78rem', fontWeight: 800, color }}>
                      <Icon size={14} /> {ev.date}
                    </span>
                    <span style={{ fontSize: '0.66rem', fontWeight: 700, color }}>{ev.badge}</span>
                  </div>

                  <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text)' }}>{ev.title}</div>

                  {ev.zones && (
                    <div style={{ fontSize: '0.7rem', color: 'var(--muted)', lineHeight: 1.4 }}>
                      {ev.zones.map((z) => `${z.zone} (${z.greenPct.toFixed(1)}%)`).join(' · ')} — seen 3×
                    </div>
                  )}

                  {ev.evidenceZones && (
                    <div style={{ fontSize: '0.72rem', color: 'var(--accent-cool)', fontWeight: 600 }}>
                      Zones: {ev.evidenceZones.join(', ')}
                    </div>
                  )}

                  {!ev.zones && !ev.evidenceZones && (
                    <div style={{ fontSize: '0.71rem', color: 'var(--muted)' }}>{ev.detail}</div>
                  )}
                </div>
              );
            })}
          </div>

          <div style={{ fontSize: '0.68rem', color: 'var(--subtle)', borderTop: '1px solid var(--border)', paddingTop: 7 }}>
            Green % is entered canopy cover, not disease probability or independent verification.
          </div>
        </div>

        {/* RIGHT: Simple Battery Plan */}
        <div className="pres-glass" style={{ padding: 18, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 12 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontWeight: 800, fontSize: '0.96rem' }}>
              <BatteryCharging size={17} color="var(--ok)" /> Smart Battery Plan
            </div>
            <span className="pres-pill warm" style={{ fontSize: '0.66rem', padding: '2px 8px' }}>
              ESTIMATED · NOT FLOWN
            </span>
          </div>

          {/* Battery 1 / 2 Toggle */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            <button
              type="button"
              onClick={() => setBattery(1)}
              style={{
                padding: '10px 12px',
                borderRadius: 10,
                textAlign: 'left',
                cursor: 'pointer',
                background: battery === 1 ? 'color-mix(in srgb, var(--ok) 14%, var(--bg-elevated))' : 'var(--bg-elevated)',
                border: battery === 1 ? '1.5px solid var(--ok)' : '1px solid var(--border)',
                color: 'var(--text)',
              }}
            >
              <div style={{ fontSize: '0.78rem', fontWeight: 800 }}>Battery 1 (Active)</div>
              <div style={{ fontSize: '0.7rem', color: 'var(--muted)', marginTop: 2 }}>
                5 spots · 110.4 s / 189 s
              </div>
            </button>

            <button
              type="button"
              onClick={() => setBattery(2)}
              style={{
                padding: '10px 12px',
                borderRadius: 10,
                textAlign: 'left',
                cursor: 'pointer',
                background: battery === 2 ? 'color-mix(in srgb, var(--accent-cool) 14%, var(--bg-elevated))' : 'var(--bg-elevated)',
                border: battery === 2 ? '1.5px solid var(--accent-cool)' : '1px solid var(--border)',
                color: 'var(--text)',
              }}
            >
              <div style={{ fontSize: '0.78rem', fontWeight: 800 }}>Battery 2 (Reserve)</div>
              <div style={{ fontSize: '0.7rem', color: 'var(--muted)', marginTop: 2 }}>
                Standby · 189 s budget
              </div>
            </button>
          </div>

          {/* Budget Bar */}
          <div style={{ padding: 12, borderRadius: 10, background: 'var(--bg-elevated)', border: '1px solid var(--border)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.74rem', fontWeight: 700, marginBottom: 6 }}>
              <span>{battery === 1 ? 'Planned Route: 81.7 m' : 'Reserve Battery Ready'}</span>
              <span className="tabular-nums" style={{ color: 'var(--ok)' }}>
                {battery === 1 ? `${usedPct}% used · 78.6 s margin` : '0% used · 30% RTH'}
              </span>
            </div>
            <div style={{ height: 8, borderRadius: 999, background: 'rgba(128,128,128,0.18)', overflow: 'hidden' }}>
              <div
                style={{
                  width: `${usedPct}%`,
                  height: '100%',
                  background: 'var(--ok)',
                  borderRadius: 999,
                  transition: reducedMotion ? 'none' : 'width 300ms ease',
                }}
              />
            </div>
            <div style={{ fontSize: '0.68rem', color: 'var(--muted)', marginTop: 6 }}>
              4.5 min usable est · 4.0 m/s cruise · 18 s hover/spot · 30% return reserve
            </div>
          </div>

          {/* Clickable Waypoint Sequence */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.76rem', fontWeight: 700 }}>
              <Navigation size={14} color="var(--ok)" /> Priority Sequence:
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {BATTERY_WAYPOINTS.map((wp) => {
                const isSel = wp.zone === selectedZone;
                return (
                  <button
                    key={wp.zone}
                    type="button"
                    onClick={() => setSelectedZone(wp.zone)}
                    style={{
                      padding: '6px 11px',
                      borderRadius: 8,
                      cursor: 'pointer',
                      border: isSel ? '1.5px solid var(--ok)' : '1px solid var(--border)',
                      background: isSel ? 'var(--ok)' : 'var(--bg-elevated)',
                      color: isSel ? '#06140b' : 'var(--text)',
                      fontSize: '0.76rem',
                      fontWeight: 700,
                      transition: reducedMotion ? 'none' : 'all 180ms ease',
                    }}
                  >
                    {wp.order}. {wp.zone}
                  </button>
                );
              })}
            </div>
            <div style={{ padding: '8px 10px', borderRadius: 8, background: 'var(--bg)', border: '1px solid var(--border)', fontSize: '0.74rem', color: 'var(--muted)' }}>
              <strong style={{ color: 'var(--text)' }}>Zone {activeWp.zone}:</strong> {activeWp.legDistanceM} m leg · {activeWp.travelTimeS} s travel + {activeWp.hoverTimeS} s inspect
            </div>
          </div>

          <div style={{ fontSize: '0.68rem', color: 'var(--subtle)', borderTop: '1px solid var(--border)', paddingTop: 7 }}>
            Instead of scanning every spot equally, AgriVyaan prioritises areas needing human inspection.
          </div>
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="All battery and route times are planning estimates (not flight-tested)."
      />
    </div>
  );
}
