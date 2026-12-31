import { useState } from 'react';
import { ArrowDown, CheckCircle2, HelpCircle, History, MapPin, ShieldCheck } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'AgriVyaan Field Inquiry Engine',
  steps: 1,
  adSeconds: 18,
  ad: 'full',
  sources: ['lab_to_field_ai_gap'],
  notes:
    'Explainable human-in-the-loop verification: AI triggers location-based inquiries with dual-level farmer/operator checklists and immutable audit history.',
};

const WORKFLOW_STEPS = [
  'AI Analysis',
  'Uncertainty Detection',
  'Location-Based Inquiry',
  'Shared Farmer + Operator Checklist',
  'Human Verification',
  'Evidence Reassessment',
  'Field Memory Update',
];

export default function FieldInquiryEngineSlide({ active, reducedMotion }: SlideProps) {
  const [whyOpen, setWhyOpen] = useState(true);

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 12 }}>
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <span className="pres-pill" style={{ background: 'rgba(108, 212, 130, 0.14)', color: 'var(--ok)', borderColor: 'var(--ok)' }}>
            AgriVyaan Field Inquiry Engine
          </span>
          <span style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
            Explainable AI · Human-in-the-loop · Location-based · Immutable Audit · Field Memory
          </span>
        </div>
        <AnimatedHeadline
          text="When AI is uncertain, AgriVyaan asks for verification."
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 6 }}
        />
      </div>

      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 0.9fr) minmax(0, 1.3fr)', gap: 14 }}>
        {/* Left: Workflow + Working vs Planned */}
        <div className="pres-glass" style={{ padding: 14, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 8 }}>
          <div>
            <div style={{ fontWeight: 700, fontSize: '0.88rem', marginBottom: 8 }}>Verification Workflow</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              {WORKFLOW_STEPS.map((step, idx) => (
                <div key={step} style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start' }}>
                  <div
                    style={{
                      width: '100%',
                      padding: '5px 10px',
                      borderRadius: 8,
                      border: '1px solid var(--border)',
                      background: 'rgba(255,255,255,0.03)',
                      fontSize: '0.76rem',
                      fontWeight: 600,
                    }}
                  >
                    {idx + 1}. {step}
                  </div>
                  {idx < WORKFLOW_STEPS.length - 1 && (
                    <ArrowDown size={12} style={{ marginLeft: 12, color: 'var(--ok)', opacity: 0.8 }} />
                  )}
                </div>
              ))}
            </div>
          </div>

          <div style={{ borderTop: '1px solid var(--border)', paddingTop: 8, fontSize: '0.72rem', color: 'var(--muted)', lineHeight: 1.45 }}>
            <div><b style={{ color: 'var(--ok)' }}>Working now:</b> Deterministic triggers, dual-level checklist, conflict detection, reassessment, immutable audit & Field Memory.</div>
            <div><b style={{ color: 'var(--warn)' }}>Planned:</b> Automated ML model recalibration from expert-verified labels.</div>
          </div>
        </div>

        {/* Right: Sample Zone B5 Inquiry Mockup */}
        <div className="pres-glass" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 6 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <MapPin size={15} style={{ color: 'var(--ok)' }} />
              <strong style={{ fontSize: '0.92rem' }}>Zone B5 · 25.9514° N, 82.1847° E</strong>
            </div>
            <span className="pres-pill" style={{ fontSize: '0.7rem', borderColor: 'var(--warn)', color: 'var(--warn)' }}>
              Awaiting Verification
            </span>
          </div>

          <p style={{ margin: 0, fontSize: '0.78rem', color: 'var(--muted)', lineHeight: 1.45 }}>
            Crop growth is declining despite available soil information appearing suitable. AgriVyaan creates an inspection request to investigate possible causes.
          </p>

          <div style={{ padding: 10, borderRadius: 10, border: '1px solid var(--border)', background: 'rgba(255,255,255,0.03)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.8rem', fontWeight: 700 }}>Q: Have you noticed insects damaging the crops?</span>
              <button
                type="button"
                onClick={() => setWhyOpen((v) => !v)}
                style={{
                  background: 'transparent',
                  border: 'none',
                  color: 'var(--ok)',
                  cursor: 'pointer',
                  fontSize: '0.72rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 4,
                }}
              >
                <HelpCircle size={13} /> Why am I being asked this?
              </button>
            </div>
            {whyOpen && (
              <div style={{ marginTop: 6, fontSize: '0.72rem', color: 'var(--muted)', lineHeight: 1.4 }}>
                <div><b>Farmer:</b> Crop growth is decreasing in Zone B5; insect damage is one possible reason to check.</div>
                <div><b>Operator:</b> Anomaly 0.72 · Canopy 0.54 (down from 0.74) · Soil pH 6.4 · Rain 4.2mm.</div>
              </div>
            )}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginTop: 8, fontSize: '0.72rem' }}>
              <div style={{ padding: '4px 8px', borderRadius: 6, background: 'rgba(255,255,255,0.04)' }}>
                <CheckCircle2 size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                Farmer response: <b>No</b>
              </div>
              <div style={{ padding: '4px 8px', borderRadius: 6, background: 'rgba(255, 193, 7, 0.14)' }}>
                <ShieldCheck size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                Operator response: <b>Yes (conflict flagged)</b>
              </div>
            </div>
          </div>

          <div style={{ fontSize: '0.72rem', color: 'var(--muted)', display: 'flex', flexDirection: 'column', gap: 3 }}>
            <div style={{ fontWeight: 700, display: 'flex', alignItems: 'center', gap: 5 }}>
              <History size={13} /> Audit Timeline
            </div>
            <div>10:32 — AI detected declining growth · 10:33 — Inquiry & checklist generated</div>
            <div>11:42 — Operator submitted photo & response · 12:10 — Farmer submitted observation</div>
            <div>12:15 — AI evidence reassessment completed · Field Memory updated</div>
          </div>
        </div>
      </div>

      <SourceFooter sourceIds={meta.sources} />
    </div>
  );
}
