import { useEffect, useState } from 'react';
import { ArrowLeft, Info, RotateCcw, SlidersHorizontal } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Multi-Signal Crop Health Fusion',
  steps: 6,
  adSeconds: 18,
  ad: 'full',
  sources: ['lab_to_field_ai_gap', 'reading_level_target'],
  notes:
    'Multi-Signal Crop Health Fusion architecture: 7 backend signals (weights from run_20261226_134122_3d2e/fusion.json as starting values), deterministic Priority & Risk Fusion engine, Zone Ranking (B4 = 0.5554 Review), and Recommended Actions.',
};

interface FusionSignal {
  id: string;
  title: string;
  badge: string;
  sub: string;
  source: string;
  purpose: string;
  status: 'active' | 'warning' | 'unavailable';
  y: number; // Y center in 980x440 SVG
}

const SIGNALS: FusionSignal[] = [
  {
    id: 'aerial',
    title: '1. Aerial Anomaly',
    badge: 'Active',
    sub: 'Crop patterns & aerial screening',
    source: 'Stage 1 ExG/VARI + MobileNetV3-Large (weight 0.25)',
    purpose: 'Flags unusual canopy zones; B4 anomaly = 1.00.',
    status: 'active',
    y: 44,
  },
  {
    id: 'change',
    title: '2. Change Since Last Scan',
    badge: 'Active',
    sub: 'Comparison with previous observations',
    source: 'local.db history, 7.2 days before (weight 0.20)',
    purpose: 'Tracks worsening zones; B4 change = 0.5427.',
    status: 'active',
    y: 104,
  },
  {
    id: 'weather',
    title: '3. Weather Risk',
    badge: 'Active',
    sub: 'Rainfall, temperature & humidity',
    source: 'Open-Meteo cached forecast & archive (weight 0.15)',
    purpose: 'Humid/blight-favorable hours; weather risk = 0.80.',
    status: 'active',
    y: 164,
  },
  {
    id: 'disaster',
    title: '4. Disaster & Flood Alerts',
    badge: 'SACHET Rules',
    sub: 'Cached · Low (hazard rules)',
    source: 'NDMA SACHET FetchAllAlertDetails + Rain',
    purpose: 'Deterministic flood/cyclone/rain safety gates (not a numerical weight).',
    status: 'warning',
    y: 224,
  },
  {
    id: 'stage',
    title: '5. Crop Stage & Memory',
    badge: 'Active',
    sub: 'Growth stage & historical context',
    source: 'Crop calendar + spot memory (weights 0.15 + 0.10)',
    purpose: 'Stage risk = 0.80; days_since_checked = 2.6d.',
    status: 'active',
    y: 284,
  },
  {
    id: 'neighbour',
    title: '6. Neighbour Alerts',
    badge: 'Unavailable',
    sub: 'Unavailable · Excluded from this run',
    source: 'Local neighbours.json (not supplied; configured weight 0.15)',
    purpose: 'Excluded from scoring when missing (0 contribution; not treated as low-risk).',
    status: 'unavailable',
    y: 344,
  },
  {
    id: 'soil',
    title: '7. Soil Health',
    badge: 'Poor Baseline',
    sub: 'Poor: N 118 · P 9 · pH 5.2',
    source: 'Entered Soil Health Card (12 values)',
    purpose: 'Low-fertility / acidic Soil Health Card baseline elevates AI Fusion inspection urgency without altering leaf model score.',
    status: 'warning',
    y: 404,
  },
];

function colorForStatus(status: FusionSignal['status']) {
  if (status === 'warning') return '#fbbf24';
  if (status === 'unavailable') return '#64748b';
  return '#34d399';
}

export default function Slide130FusionArchitecture({ active, step, reducedMotion, t }: SlideProps) {
  const [animStep, setAnimStep] = useState<number>(reducedMotion ? 6 : 1);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showDetails, setShowDetails] = useState<boolean>(false);
  const [replayKey, setReplayKey] = useState<number>(0);

  // Presenter step OR auto-progression across steps 1..6
  useEffect(() => {
    if (!active) return;
    if (reducedMotion || step >= 5) {
      setAnimStep(6);
      return;
    }
    setAnimStep(Math.max(1, step + 1));
    if (step === 0) {
      const ts = [
        setTimeout(() => setAnimStep(2), 550),
        setTimeout(() => setAnimStep(3), 1100),
        setTimeout(() => setAnimStep(4), 1650),
        setTimeout(() => setAnimStep(5), 2200),
        setTimeout(() => setAnimStep(6), 2700),
      ];
      return () => ts.forEach(clearTimeout);
    }
  }, [active, step, reducedMotion, replayKey]);

  const selectedSignal = SIGNALS.find((s) => s.id === selectedId) || null;

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%' }}>
      {/* Header */}
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <span className="pres-pill">
            {t('Slide 6.6 — Multi-Signal Crop Health Fusion', 'स्लाइड 6.6 — बहु-संकेत फसल स्वास्थ्य संलयन')}
          </span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <button
              type="button"
              onClick={() => setReplayKey((k) => k + 1)}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 4,
                fontSize: '0.70rem',
                fontWeight: 700,
                padding: '4px 10px',
                borderRadius: 999,
                cursor: 'pointer',
                background: 'var(--surface-solid)',
                border: '1px solid var(--border-strong)',
                color: '#34d399',
              }}
            >
              <RotateCcw size={11} /> Replay
            </button>
            <button
              type="button"
              onClick={() => setShowDetails((d) => !d)}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 5,
                fontSize: '0.70rem',
                fontWeight: 700,
                padding: '4px 11px',
                borderRadius: 999,
                cursor: 'pointer',
                background: showDetails ? '#34d399' : 'rgba(52, 211, 153, 0.14)',
                border: '1.5px solid #34d399',
                color: showDetails ? '#07110b' : '#34d399',
              }}
            >
              {showDetails ? <ArrowLeft size={12} /> : <SlidersHorizontal size={12} />}
              {showDetails ? 'Back to Diagram' : 'View Scoring Details'}
            </button>
          </div>
        </div>

        <AnimatedHeadline
          text="Multi-Signal Crop Health Fusion"
          highlightWord="Fusion"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
        />
        <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
          Multiple signals. One prioritised field assessment. <span style={{ color: '#fbbf24', fontWeight: 600 }}>(Priority score is not disease probability.)</span>
        </div>
      </div>

      {/* Main Content */}
      <div style={{ flex: 1, minHeight: 0, minWidth: 0, display: 'flex', flexDirection: 'column', margin: '6px 0' }}>
        {showDetails ? (
          <div style={{ flex: 1, minHeight: 0, overflowY: 'auto', display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 12, padding: 12, borderRadius: 14, background: '#0b140f', border: '1.5px solid #2e7d52' }}>
            <div style={{ padding: 14, borderRadius: 12, background: '#102117', border: '1px solid #34d399' }}>
              <div style={{ fontSize: '0.86rem', fontWeight: 800, color: '#34d399', marginBottom: 8 }}>Configured Weights (Starting Values · Not Renormalised)</div>
              <div style={{ display: 'grid', gap: 5, fontSize: '0.76rem', color: '#ecfdf5' }}>
                <div>• Aerial Anomaly: <b>0.25</b> (active · B4 component: 1.00)</div>
                <div>• Change Since Last Scan: <b>0.20</b> (active · B4 component: 0.5427)</div>
                <div>• Weather Risk: <b>0.15</b> (active · component: 0.80)</div>
                <div>• Crop Stage: <b>0.15</b> (active · component: 0.80)</div>
                <div>• Spot Recency: <b>0.10</b> (active · component: 0.186)</div>
                <div style={{ color: '#94a3b8' }}>• Neighbour Alert: <b>0.15 configured</b> (Unavailable · Excluded from this run; contributes 0.00, remaining weights kept as configured)</div>
                <div style={{ color: '#a7f3d0', marginTop: 4 }}>Soil Card (12 values) = baseline prior · SACHET = hazard rules (no weight)</div>
              </div>
            </div>

            <div style={{ padding: 14, borderRadius: 12, background: '#102117', border: '1px solid #fbbf24' }}>
              <div style={{ fontSize: '0.86rem', fontWeight: 800, color: '#fbbf24', marginBottom: 8 }}>Zone B4 Breakdown (run_20261226_134122_3d2e)</div>
              <div style={{ display: 'grid', gap: 6, fontSize: '0.76rem', color: '#ecfdf5' }}>
                <div><b>Top Zone:</b> B4 · <b>Priority:</b> 0.5554 · <b>Band:</b> Review (≥ 0.40)</div>
                <div><b>Reasons:</b> unusual crop signal, weather risk, crop stage sensitivity</div>
                <div><b>Hazard Rules:</b> Open-Meteo 24h rain 1.73 mm (below 30 mm heavy-rain threshold); NDMA SACHET cached (35 India alerts, 0 matched to field → LOW)</div>
                <div style={{ color: '#fbbf24', marginTop: 4 }}>Next step: Operator inspects Zone B4 &amp; verifies close-up leaf evidence.</div>
              </div>
            </div>
          </div>
        ) : (
          <div
            style={{
              flex: 1,
              minHeight: 0,
              minWidth: 0,
              position: 'relative',
              borderRadius: 16,
              background: '#0b140f',
              border: '1.5px solid #2e7d52',
              padding: '10px 14px',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              overflow: 'hidden',
            }}
          >
            <style>{`
              @keyframes fusionFlowDash { to { stroke-dashoffset: -24; } }
              .fusion-arch-wire { stroke-dasharray: 6 6; animation: fusionFlowDash 2.0s linear infinite; }
              @media (prefers-reduced-motion: reduce) { .fusion-arch-wire { animation: none; } }
            `}</style>

            <svg
              viewBox="0 0 980 440"
              style={{ width: '100%', height: '100%', maxHeight: '100%', display: 'block' }}
              role="img"
              aria-label="Multi-Signal Crop Health Fusion architecture diagram from 7 input signals through Priority & Risk Fusion to Zone Ranking and Recommended Actions"
            >
              <defs>
                <marker id="arrMint" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto">
                  <path d="M0 1 L9 5 L0 9 Z" fill="#34d399" />
                </marker>
                <marker id="arrAmber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto">
                  <path d="M0 1 L9 5 L0 9 Z" fill="#fbbf24" />
                </marker>
                <marker id="arrGrey" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto">
                  <path d="M0 1 L9 5 L0 9 Z" fill="#64748b" />
                </marker>
              </defs>

              {/* Step 2: Converging Curved Connectors */}
              {SIGNALS.map((sig) => {
                const col = colorForStatus(sig.status);
                const isSel = selectedId === sig.id;
                const isUnavailable = sig.status === 'unavailable';
                const marker = isUnavailable ? 'url(#arrGrey)' : sig.status === 'warning' ? 'url(#arrAmber)' : 'url(#arrMint)';
                return (
                  <path
                    key={`wire-${sig.id}`}
                    d={`M 258 ${sig.y} C 330 ${sig.y}, 330 220, 396 220`}
                    fill="none"
                    stroke={col}
                    strokeWidth={isSel ? 3.2 : 2}
                    markerEnd={marker}
                    className={!reducedMotion && animStep >= 2 && !isUnavailable ? 'fusion-arch-wire' : undefined}
                    style={{
                      opacity: animStep >= 2 ? (isUnavailable ? 0.38 : selectedId && !isSel ? 0.35 : 0.92) : 0,
                      transition: 'opacity 350ms ease, stroke-width 200ms ease',
                    }}
                  />
                );
              })}

              {/* Center -> Zone Ranking & Zone Ranking -> Recommended Actions Arrows */}
              <line
                x1="588"
                y1="220"
                x2="634"
                y2="220"
                stroke="#34d399"
                strokeWidth="2.4"
                markerEnd="url(#arrMint)"
                className={!reducedMotion && animStep >= 4 ? 'fusion-arch-wire' : undefined}
                style={{ opacity: animStep >= 4 ? 1 : 0, transition: 'opacity 350ms ease' }}
              />
              <line
                x1="730"
                y1="205"
                x2="730"
                y2="246"
                stroke="#34d399"
                strokeWidth="2.4"
                markerEnd="url(#arrMint)"
                className={!reducedMotion && animStep >= 5 ? 'fusion-arch-wire' : undefined}
                style={{ opacity: animStep >= 5 ? 1 : 0, transition: 'opacity 350ms ease' }}
              />

              {/* Step 1: Left 7 Clickable Input Cards */}
              {SIGNALS.map((sig, idx) => {
                const col = colorForStatus(sig.status);
                const isSel = selectedId === sig.id;
                const vis = animStep >= 1;
                return (
                  <g
                    key={sig.id}
                    onClick={() => setSelectedId((cur) => (cur === sig.id ? null : sig.id))}
                    style={{
                      cursor: 'pointer',
                      opacity: vis ? (sig.status === 'unavailable' ? 0.72 : 1) : 0,
                      transition: reducedMotion ? 'none' : `opacity 350ms ease ${idx * 70}ms`,
                    }}
                  >
                    <rect
                      x="14"
                      y={sig.y - 24}
                      width="244"
                      height="48"
                      rx="9"
                      fill={isSel ? '#183a28' : '#102117'}
                      stroke={col}
                      strokeWidth={isSel ? 2.4 : 1.4}
                      strokeDasharray={sig.status === 'unavailable' ? '4 3' : undefined}
                    />
                    <text x="26" y={sig.y - 4} fontSize="12" fontWeight="800" fill="#ecfdf5">
                      {sig.title}
                    </text>
                    <text x="246" y={sig.y - 4} textAnchor="end" fontSize="10.5" fontWeight="700" fill={col}>
                      {sig.badge}
                    </text>
                    <text x="26" y={sig.y + 13} fontSize="10" fill="#a7f3d0">
                      {sig.sub}
                    </text>
                  </g>
                );
              })}

              {/* Step 3: Center Prominent Fusion Engine */}
              <g style={{ opacity: animStep >= 3 ? 1 : 0.2, transition: 'opacity 400ms ease' }}>
                <rect
                  x="402"
                  y="138"
                  width="186"
                  height="164"
                  rx="14"
                  fill="#183a28"
                  stroke={animStep === 3 ? '#fbbf24' : '#34d399'}
                  strokeWidth={animStep === 3 ? 3 : 2.2}
                />
                <text x="495" y="174" textAnchor="middle" fontSize="15" fontWeight="800" fill="#ecfdf5">
                  Priority &amp; Risk
                </text>
                <text x="495" y="194" textAnchor="middle" fontSize="15" fontWeight="800" fill="#ecfdf5">
                  Fusion
                </text>
                <line x1="424" y1="208" x2="566" y2="208" stroke="#2e7d52" strokeWidth="1" />
                <text x="495" y="229" textAnchor="middle" fontSize="10.5" fill="#a7f3d0">• Available signal processing</text>
                <text x="495" y="249" textAnchor="middle" fontSize="10.5" fill="#a7f3d0">• Weighted priority scoring</text>
                <text x="495" y="269" textAnchor="middle" fontSize="10.5" fill="#fbbf24">• Hazard and risk rules</text>
                <text x="495" y="290" textAnchor="middle" fontSize="9.5" fill="#94a3b8">Starting values · Deterministic</text>
              </g>

              {/* Step 4: Right Top — Zone Ranking */}
              <g style={{ opacity: animStep >= 4 ? 1 : 0.15, transition: 'opacity 400ms ease' }}>
                <rect x="640" y="74" width="322" height="130" rx="12" fill="#102117" stroke="#fbbf24" strokeWidth="2" />
                <text x="658" y="100" fontSize="14" fontWeight="800" fill="#fbbf24">Zone Ranking</text>
                <text x="946" y="100" textAnchor="end" fontSize="11" fontWeight="700" fill="#ecfdf5">Review Band (≥ 0.40)</text>
                <rect x="658" y="112" width="286" height="40" rx="8" fill="#183a28" stroke="#34d399" strokeWidth="1.2" />
                <text x="670" y="136" fontSize="13.5" fontWeight="800" fill="#ecfdf5">Top Zone: B4</text>
                <text x="932" y="136" textAnchor="end" fontSize="13.5" fontWeight="800" fill="#fbbf24">Priority: 0.5554</text>
                <text x="658" y="172" fontSize="10.5" fill="#a7f3d0">• Next: A5 (0.5362 Review) · C3 (0.4694 Review)</text>
                <text x="658" y="190" fontSize="10" fill="#94a3b8">• Priority score ≠ disease probability</text>
              </g>

              {/* Step 5: Right Bottom — Recommended Actions */}
              <g style={{ opacity: animStep >= 5 ? 1 : 0.15, transition: 'opacity 400ms ease' }}>
                <rect x="640" y="252" width="322" height="130" rx="12" fill="#102117" stroke="#34d399" strokeWidth="2" />
                <text x="658" y="278" fontSize="14" fontWeight="800" fill="#34d399">Recommended Actions</text>
                <text x="658" y="304" fontSize="11.5" fill="#ecfdf5">1. Inspect flagged zone B4 (walk plan)</text>
                <text x="658" y="326" fontSize="11.5" fill="#ecfdf5">2. Review supporting close-up &amp; history</text>
                <text x="658" y="348" fontSize="11.5" fill="#ecfdf5">3. Check Open-Meteo &amp; SACHET alerts</text>
                <text x="658" y="368" fontSize="10" fill="#fbbf24">Operator verification required before action</text>
              </g>
            </svg>

            {/* Bottom Legend + Interactive Signal Tooltip */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, paddingTop: 6, borderTop: '1px solid #1e3a29', flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', gap: 12, fontSize: '0.70rem', fontWeight: 700 }}>
                <span style={{ color: '#34d399' }}>● Active signal</span>
                <span style={{ color: '#fbbf24' }}>● Warning / Review</span>
                <span style={{ color: '#64748b' }}>● Unavailable (Excluded)</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.72rem', color: '#ecfdf5' }}>
                <Info size={13} color="#34d399" />
                {selectedSignal ? (
                  <span>
                    <b style={{ color: colorForStatus(selectedSignal.status) }}>{selectedSignal.title}:</b> {selectedSignal.source} — {selectedSignal.purpose}
                  </span>
                ) : (
                  <span style={{ color: '#a7f3d0' }}>Click any input signal card to inspect its source &amp; weight.</span>
                )}
              </div>
            </div>
          </div>
        )}
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Weights & Zone B4 (0.5554) verified from backend run_20261226_134122_3d2e/fusion.json."
      />
    </div>
  );
}
