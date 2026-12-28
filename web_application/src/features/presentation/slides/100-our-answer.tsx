import { Fragment, useEffect, useState } from 'react';
import { motion } from 'motion/react';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  FileText,
  History,
  Layers,
  Map as MapIcon,
  Mic,
  PlusCircle,
  Radio,
  ScanSearch,
  ShieldCheck,
  Smartphone,
  Sprout,
  Store,
} from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'AgriVyaan — Intro, App & Operator Dashboard',
  steps: 3,
  adSeconds: 26,
  ad: 'full',
  sources: ['reading_level_target', 'lab_to_field_ai_gap'],
  notes:
    'Slide 6 (6.1–6.3): 6.1 Introducing AgriVyaan; 6.2 Mobile App (Gunning Fog 7–8, reducing further); 6.3 Operator Web Dashboard (web1.png, field mapping, mission planning, Mission Planner handoff, AOI review, pre-flight, monitoring).',
};

// ---------------------------------------------------------------------------
// 6.1 Introducing AgriVyaan
// ---------------------------------------------------------------------------
const TRIAD = [
  {
    word: 'Detect',
    sub: 'Aerial sweep flags suspicious zones first',
    color: 'var(--warn)',
    Icon: ScanSearch,
  },
  {
    word: 'Verify',
    sub: 'Close-up leaf check + operator confirmation',
    color: 'var(--accent-cool)',
    Icon: ShieldCheck,
  },
  {
    word: 'Act',
    sub: 'Targeted advice with soil, weather & history',
    color: 'var(--ok)',
    Icon: CheckCircle2,
  },
];

function Step61Intro({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [seq, setSeq] = useState(reducedMotion ? 3 : 0);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setSeq(3);
      return;
    }
    setSeq(1);
    const t1 = setTimeout(() => setSeq(2), 500);
    const t2 = setTimeout(() => setSeq(3), 1000);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
    };
  }, [active, reducedMotion]);

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 12 }}>
      <p style={{ margin: 0, fontSize: '0.94rem', color: 'var(--muted)' }}>
        One platform to request crop monitoring, understand field health and decide where to act.
      </p>

      {/* Sequenced Detect -> Verify -> Act Strip */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr auto 1fr auto 1fr', alignItems: 'center', gap: 10 }}>
        {TRIAD.map((item, idx) => {
          const isLit = seq > idx;
          return (
            <div key={item.word} style={{ display: 'contents' }}>
              <motion.div
                initial={reducedMotion ? false : { opacity: 0, y: 12 }}
                animate={active && isLit ? { opacity: 1, y: 0 } : { opacity: 0.25, y: 12 }}
                transition={{ duration: reducedMotion ? 0 : 0.45, ease: MOTION.easeExpo }}
                style={{
                  padding: '12px 16px',
                  borderRadius: 14,
                  background: 'var(--surface-solid)',
                  border: `2px solid ${isLit ? item.color : 'var(--border)'}`,
                  boxShadow: isLit ? 'var(--shadow-md)' : 'none',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 12,
                }}
              >
                <div
                  style={{
                    width: 40,
                    height: 40,
                    borderRadius: 11,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    background: item.color,
                    color: '#07110b',
                    flexShrink: 0,
                  }}
                >
                  <item.Icon size={20} />
                </div>
                <div>
                  <div style={{ fontSize: '1.22rem', fontWeight: 800, color: item.color, lineHeight: 1.1 }}>{item.word}</div>
                  <div style={{ fontSize: '0.74rem', color: 'var(--muted)', marginTop: 2 }}>{item.sub}</div>
                </div>
              </motion.div>
              {idx < TRIAD.length - 1 && (
                <ArrowRight size={20} color={seq > idx + 1 ? 'var(--ok)' : 'var(--subtle)'} />
              )}
            </div>
          );
        })}
      </div>

      {/* Full-Width Field Visual uniting Farmer + Drone + Mobile App */}
      <div
        style={{
          flex: 1,
          minHeight: 0,
          position: 'relative',
          borderRadius: 16,
          overflow: 'hidden',
          border: '1px solid var(--border-strong)',
          background: 'var(--surface-solid)',
          display: 'grid',
          gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1.1fr) minmax(0, 0.9fr)',
          gap: 14,
          padding: 16,
          alignItems: 'center',
        }}
      >
        <img
          src="/assets/survey/full_field1.jpeg"
          alt="Full-width potato field background showing AgriVyaan monitoring context"
          style={{
            position: 'absolute',
            inset: 0,
            width: '100%',
            height: '100%',
            objectFit: 'cover',
            opacity: 0.28,
            pointerEvents: 'none',
          }}
        />

        <div
          style={{
            position: 'relative',
            zIndex: 1,
            padding: 16,
            borderRadius: 14,
            background: 'var(--surface-solid)',
            border: '1.5px solid var(--ok)',
            boxShadow: 'var(--shadow-sm)',
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--ok)', fontWeight: 800, fontSize: '0.94rem' }}>
            <Sprout size={18} /> Farmer
          </div>
          <div style={{ fontSize: '0.80rem', color: 'var(--text)', lineHeight: 1.4 }}>
            Requests a scan by voice in local language — no complex menus or hardware to buy.
          </div>
        </div>

        <div
          style={{
            position: 'relative',
            zIndex: 1,
            padding: 14,
            borderRadius: 14,
            background: 'var(--surface-solid)',
            border: '1.5px solid var(--warn)',
            boxShadow: 'var(--shadow-md)',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            textAlign: 'center',
            gap: 6,
          }}
        >
          <img
            src="/presentation/assets/drone.webp"
            alt="AgriVyaan scouting drone"
            style={{ height: 112, width: 'auto', objectFit: 'contain' }}
          />
          <div style={{ fontSize: '0.92rem', fontWeight: 800, color: 'var(--warn)' }}>
            Shared Operator Drone
          </div>
          <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
            Aerial sweep → targeted close-up capture
          </div>
        </div>

        <div
          style={{
            position: 'relative',
            zIndex: 1,
            padding: 12,
            borderRadius: 14,
            background: 'var(--surface-solid)',
            border: '1.5px solid var(--accent-cool)',
            boxShadow: 'var(--shadow-sm)',
            display: 'flex',
            alignItems: 'center',
            gap: 12,
          }}
        >
          <img
            src="/assets/app/1.jpeg"
            alt="AgriVyaan mobile app dashboard screen"
            style={{ height: 138, width: 72, objectFit: 'cover', borderRadius: 10, border: '1px solid var(--border-strong)', flexShrink: 0 }}
          />
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--accent-cool)', fontWeight: 800, fontSize: '0.90rem' }}>
              <Smartphone size={16} /> AgriVyaan App
            </div>
            <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: 4, lineHeight: 1.35 }}>
              Offline field map, verified results &amp; spoken report.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 6.2 AgriVyaan Mobile App (10 Real Screens + Hover + Architecture View)
// ---------------------------------------------------------------------------
interface AppScreen {
  id: number;
  src: string;
  title: string;
  caption: string;
}

const APP_SCREENS: AppScreen[] = [
  { id: 1, src: '/assets/app/1.jpeg', title: '1. Dashboard & Drone', caption: 'Drone status & field overview' },
  { id: 2, src: '/assets/app/2.jpeg', title: '2. Book a Scan', caption: 'Request a drone visit' },
  { id: 3, src: '/assets/app/3.jpeg', title: '3. Booking Status', caption: 'Live scan progress after booking' },
  { id: 4, src: '/assets/app/4.jpeg', title: '4. Crops & Add Crop', caption: 'View crops or add a new crop' },
  { id: 5, src: '/assets/app/5.jpeg', title: '5. Field & Soil Info', caption: 'Field details & Soil Health Card' },
  { id: 6, src: '/assets/app/6.jpeg', title: '6. Offline Field Map', caption: 'Boundary & highlighted AOIs' },
  { id: 7, src: '/assets/app/7.jpeg', title: '7. Multilingual Explain', caption: 'Crop summary in local language' },
  { id: 8, src: '/assets/app/8.jpeg', title: '8. Nearby Stores', caption: 'Local agricultural input suppliers' },
  { id: 9, src: '/assets/app/9.jpeg', title: '9. AI Voice Assistant', caption: 'Sarvam AI voice interaction' },
  { id: 10, src: '/assets/app/10.png', title: '10. PDF Report', caption: 'Exportable farmer crop report' },
];

interface FeatureCallout {
  id: string;
  side: 'left' | 'right';
  title: string;
  shortDesc: string;
  screens: number[];
  Icon: typeof Mic;
  color: string;
}

const CALLOUTS: FeatureCallout[] = [
  { id: 'voice', side: 'left', title: 'AI Voice Assistant', shortDesc: 'Sarvam AI in local languages', screens: [9], Icon: Mic, color: 'var(--ok)' },
  { id: 'crop-soil', side: 'left', title: 'Add Crop & Field / Soil Info', shortDesc: 'Voice/form crop entry & Soil Health Card', screens: [4, 5], Icon: PlusCircle, color: 'var(--accent-cool)' },
  { id: 'booking', side: 'left', title: 'Book Scan & Track Status', shortDesc: 'Request drone visit & view live status', screens: [2, 3], Icon: Radio, color: 'var(--warn)' },
  { id: 'dashboard', side: 'left', title: 'Drone & Field Dashboard', shortDesc: 'Unified home view of active fields', screens: [1], Icon: Cpu, color: 'var(--ok)' },
  { id: 'map', side: 'right', title: 'Offline Field Map & AOIs', shortDesc: 'Field boundaries & flagged weak zones', screens: [6], Icon: MapIcon, color: 'var(--bad)' },
  { id: 'report', side: 'right', title: 'Spoken & PDF Report', shortDesc: 'Multilingual voice summary + PDF export', screens: [7, 10], Icon: FileText, color: 'var(--ok)' },
  { id: 'history', side: 'right', title: 'Field History', shortDesc: 'Compare current scan vs past records', screens: [5, 10], Icon: History, color: 'var(--earth)' },
  { id: 'stores', side: 'right', title: 'Nearby Agro Stores', shortDesc: 'Locate local agricultural input shops', screens: [8], Icon: Store, color: 'var(--accent-cool)' },
];

function FlowArrow({ color, reducedMotion }: { color: string; reducedMotion: boolean }) {
  return (
    <div aria-hidden style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%' }}>
      <svg viewBox="0 0 34 14" width="34" height="14" style={{ overflow: 'visible' }}>
        <line x1="1" y1="7" x2="23" y2="7" stroke={color} strokeWidth="2.2" strokeLinecap="round" strokeDasharray="4 4">
          {!reducedMotion && (
            <animate attributeName="stroke-dashoffset" from="16" to="0" dur="0.9s" repeatCount="indefinite" />
          )}
        </line>
        <polygon points="23,2.5 32,7 23,11.5" fill={color} />
      </svg>
    </div>
  );
}

function AppArchitectureView({
  active,
  reducedMotion,
  onBack,
}: {
  active: boolean;
  reducedMotion: boolean;
  onBack: () => void;
}) {
  const layers = [
    {
      title: 'Flutter Mobile App',
      tag: 'Offline-first',
      sub: 'Farmer & operator UI',
      color: 'var(--ok)',
      Icon: Smartphone,
      items: ['Voice-first UI', 'SQLite offline cache', 'Offline field map', 'PDF report viewer', 'Soil Card OCR check'],
    },
    {
      title: 'Sarvam AI Voice Layer',
      tag: '10 Indian languages',
      sub: 'Speaks & listens',
      color: 'var(--accent-cool)',
      Icon: Mic,
      items: ['Speech-to-Text + Text-to-Speech', 'Voice crop booking', 'Spoken report playback', 'Plain summaries (Fog ≤ 6)'],
    },
    {
      title: 'FastAPI + Vision & Risk Engine',
      tag: '2-stage screening',
      sub: 'From pixels to decision',
      color: 'var(--warn)',
      Icon: ShieldCheck,
      items: [
        'Stage 1: ExG / VARI / HSV / Otsu AOI ranking',
        'Stage 2: ConvNeXt-Small leaf check',
        'Human verification',
        'Weather + soil + SACHET risk fusion',
      ],
    },
    {
      title: 'Supabase Backend & Storage',
      tag: 'Secure cloud data',
      sub: 'Accounts & records',
      color: 'var(--earth)',
      Icon: Database,
      items: ['Farmer & operator roles', 'Field boundaries', 'Scan history & reports', 'Private image buckets'],
    },
  ];

  const inputs = [
    { label: 'Farmer voice request', Icon: Mic },
    { label: 'Drone aerial + leaf images', Icon: ScanSearch },
    { label: 'Soil Health Card', Icon: FileText },
  ];

  const outputs = [
    { label: 'Spoken report in local language', Icon: Mic },
    { label: 'AOI field map for targeted check', Icon: MapIcon },
    { label: 'PDF crop report', Icon: FileText },
  ];

  const flowLabels = ['speech ⇄ text', 'request + images', 'results & history'];

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
      {/* Top bar: title badge + short description + back */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 5,
              padding: '3px 10px',
              borderRadius: 999,
              fontSize: '0.68rem',
              fontWeight: 800,
              letterSpacing: '0.04em',
              textTransform: 'uppercase',
              color: 'var(--ok)',
              background: 'color-mix(in srgb, var(--ok) 12%, var(--surface-solid))',
              border: '1px solid color-mix(in srgb, var(--ok) 35%, var(--border))',
              whiteSpace: 'nowrap',
            }}
          >
            <Layers size={12} /> System Architecture
          </span>
          <span style={{ fontSize: '0.80rem', color: 'var(--muted)' }}>
            4 layers · field input → AI → farmer report
          </span>
        </div>
        <button
          type="button"
          onClick={onBack}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 6,
            padding: '6px 13px',
            borderRadius: 999,
            fontSize: '0.76rem',
            fontWeight: 700,
            cursor: 'pointer',
            background: 'var(--ok)',
            color: 'var(--accent-contrast)',
            border: 'none',
            flexShrink: 0,
          }}
        >
          <ArrowLeft size={14} /> Back to App
        </button>
      </div>

      {/* Diagram: Input → 4 stacked layers → Output */}
      <div
        style={{
          flex: 1,
          minHeight: 0,
          display: 'grid',
          gridTemplateColumns: '168px 30px minmax(0, 1fr) 30px 186px',
          gridTemplateRows: 'minmax(0, 1fr)',
          columnGap: 6,
        }}
      >
        {/* Field Input box */}
        <motion.div
          initial={reducedMotion ? false : { opacity: 0, x: -14 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: reducedMotion ? 0 : 0.42, ease: MOTION.easeOut }}
          style={{
            borderRadius: 14,
            padding: '13px 11px',
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
            background: 'color-mix(in srgb, var(--ok) 7%, var(--surface-solid))',
            border: '1px solid color-mix(in srgb, var(--ok) 38%, var(--border))',
            borderTop: '3px solid var(--ok)',
            boxShadow: 'var(--shadow-sm)',
            minHeight: 0,
          }}
        >
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.80rem', fontWeight: 800, color: 'var(--ok)' }}>
              <Sprout size={15} /> Field Input
            </div>
            <div style={{ fontSize: '0.64rem', color: 'var(--muted)', marginTop: 2 }}>Farmer + shared drone</div>
          </div>
          <div style={{ display: 'grid', gap: 8, margin: 'auto 0' }}>
            {inputs.map((it) => (
              <div
                key={it.label}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 7,
                  padding: '9px 8px',
                  borderRadius: 9,
                  background: 'var(--surface-solid)',
                  border: '1px solid var(--border)',
                }}
              >
                <it.Icon size={14} color="var(--ok)" style={{ flexShrink: 0 }} />
                <span style={{ fontSize: '0.69rem', fontWeight: 700, color: 'var(--text)', lineHeight: 1.25 }}>{it.label}</span>
              </div>
            ))}
          </div>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 5,
              paddingTop: 8,
              borderTop: '1px dashed color-mix(in srgb, var(--ok) 38%, var(--border))',
              fontSize: '0.61rem',
              fontWeight: 600,
              color: 'var(--muted)',
              lineHeight: 1.3,
            }}
          >
            <Smartphone size={12} color="var(--ok)" style={{ flexShrink: 0 }} /> Captured through the app
          </div>
        </motion.div>

        {/* Arrow: input → layers */}
        <FlowArrow color="var(--ok)" reducedMotion={reducedMotion} />

        {/* 4 stacked architecture layers with vertical flow arrows */}
        <div
          style={{
            display: 'grid',
            gridTemplateRows: 'minmax(0, 1fr) 15px minmax(0, 1fr) 15px minmax(0, 1fr) 15px minmax(0, 1fr)',
            minHeight: 0,
            minWidth: 0,
          }}
        >
          {layers.map((layer, idx) => (
            <Fragment key={layer.title}>
              <motion.div
                initial={reducedMotion ? false : { opacity: 0, y: 10 }}
                animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 10 }}
                transition={{ duration: reducedMotion ? 0 : 0.4, delay: reducedMotion ? 0 : 0.08 + idx * 0.08, ease: MOTION.easeOut }}
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'minmax(168px, 0.72fr) minmax(0, 1.5fr)',
                  alignItems: 'center',
                  gap: 10,
                  padding: '7px 11px',
                  borderRadius: 12,
                  minHeight: 0,
                  overflow: 'hidden',
                  background: `color-mix(in srgb, ${layer.color} 6%, var(--surface-solid))`,
                  border: `1px solid color-mix(in srgb, ${layer.color} 30%, var(--border))`,
                  borderLeft: `4px solid ${layer.color}`,
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 9, minWidth: 0 }}>
                  <span
                    style={{
                      position: 'relative',
                      width: 30,
                      height: 30,
                      borderRadius: 9,
                      flexShrink: 0,
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      background: `color-mix(in srgb, ${layer.color} 16%, var(--surface-solid))`,
                      color: layer.color,
                    }}
                  >
                    <layer.Icon size={16} />
                    <span
                      className="tabular-nums"
                      style={{
                        position: 'absolute',
                        top: -5,
                        left: -5,
                        width: 15,
                        height: 15,
                        borderRadius: 999,
                        background: layer.color,
                        color: 'var(--accent-contrast)',
                        fontSize: '0.52rem',
                        fontWeight: 800,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}
                    >
                      {idx + 1}
                    </span>
                  </span>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: '0.80rem', fontWeight: 800, color: 'var(--text)', lineHeight: 1.15 }}>{layer.title}</div>
                    <div style={{ fontSize: '0.62rem', color: 'var(--muted)', marginTop: 2 }}>
                      {layer.sub} · <span style={{ color: layer.color, fontWeight: 700 }}>{layer.tag}</span>
                    </div>
                  </div>
                </div>

                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, alignContent: 'center', minWidth: 0 }}>
                  {layer.items.map((it) => (
                    <span
                      key={it}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 4,
                        padding: '2px 7px',
                        borderRadius: 7,
                        fontSize: '0.65rem',
                        fontWeight: 600,
                        color: 'var(--text)',
                        lineHeight: 1.3,
                        background: 'var(--surface-solid)',
                        border: `1px solid color-mix(in srgb, ${layer.color} 26%, var(--border))`,
                      }}
                    >
                      <span style={{ width: 5, height: 5, borderRadius: 999, background: layer.color, flexShrink: 0 }} />
                      {it}
                    </span>
                  ))}
                </div>
              </motion.div>

              {idx < layers.length - 1 && (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 5, fontSize: '0.60rem', fontWeight: 600, color: 'var(--muted)' }} aria-hidden>
                  <ChevronDown size={13} color={layer.color} />
                  <span>{flowLabels[idx]}</span>
                </div>
              )}
            </Fragment>
          ))}
        </div>

        {/* Arrow: layers → output */}
        <FlowArrow color="var(--accent-cool)" reducedMotion={reducedMotion} />

        {/* Output box */}
        <motion.div
          initial={reducedMotion ? false : { opacity: 0, x: 14 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: reducedMotion ? 0 : 0.42, delay: reducedMotion ? 0 : 0.12, ease: MOTION.easeOut }}
          style={{
            borderRadius: 14,
            padding: '13px 11px',
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
            background: 'color-mix(in srgb, var(--accent-cool) 7%, var(--surface-solid))',
            border: '1px solid color-mix(in srgb, var(--accent-cool) 38%, var(--border))',
            borderTop: '3px solid var(--accent-cool)',
            boxShadow: 'var(--shadow-sm)',
            minHeight: 0,
          }}
        >
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.80rem', fontWeight: 800, color: 'var(--accent-cool)' }}>
              <CheckCircle2 size={15} /> Farmer Gets
            </div>
            <div style={{ fontSize: '0.64rem', color: 'var(--muted)', marginTop: 2 }}>Spoken + visual report</div>
          </div>
          <div style={{ display: 'grid', gap: 8, margin: 'auto 0' }}>
            {outputs.map((it) => (
              <div
                key={it.label}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 7,
                  padding: '9px 8px',
                  borderRadius: 9,
                  background: 'var(--surface-solid)',
                  border: '1px solid var(--border)',
                }}
              >
                <it.Icon size={14} color="var(--accent-cool)" style={{ flexShrink: 0 }} />
                <span style={{ fontSize: '0.69rem', fontWeight: 700, color: 'var(--text)', lineHeight: 1.25 }}>{it.label}</span>
              </div>
            ))}
          </div>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 5,
              paddingTop: 8,
              borderTop: '1px dashed color-mix(in srgb, var(--accent-cool) 38%, var(--border))',
              fontSize: '0.61rem',
              fontWeight: 600,
              color: 'var(--muted)',
              lineHeight: 1.3,
            }}
          >
            <Smartphone size={12} color="var(--accent-cool)" style={{ flexShrink: 0 }} /> Works offline in the app
          </div>
        </motion.div>
      </div>
    </div>
  );
}

function HConnector({ active, color, flip }: { active: boolean; color: string; flip?: boolean }) {
  return (
    <div aria-hidden style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: '100%', minWidth: 0, minHeight: 0 }}>
      <svg viewBox="0 0 34 12" width="34" height="12" style={{ overflow: 'visible', transform: flip ? 'scaleX(-1)' : undefined }}>
        <line
          x1="1"
          y1="6"
          x2="24"
          y2="6"
          stroke={active ? color : 'var(--border-strong)'}
          strokeWidth={active ? 2.2 : 1.4}
          strokeDasharray={active ? undefined : '3 3'}
          strokeLinecap="round"
        />
        <circle cx="31" cy="6" r={active ? 3.6 : 2.4} fill={active ? color : 'var(--border-strong)'} />
      </svg>
    </div>
  );
}

function Step62MobileApp({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [viewMode, setViewMode] = useState<'app' | 'architecture'>('app');
  const [screenIdx, setScreenIdx] = useState<number>(0);

  const currentScreen = APP_SCREENS[screenIdx] || APP_SCREENS[0];
  const leftCallouts = CALLOUTS.filter((c) => c.side === 'left');
  const rightCallouts = CALLOUTS.filter((c) => c.side === 'right');

  const goPrev = () => setScreenIdx((i) => (i - 1 + APP_SCREENS.length) % APP_SCREENS.length);
  const goNext = () => setScreenIdx((i) => (i + 1) % APP_SCREENS.length);

  // Click a callout to select it; clicking a selected multi-screen callout flips to its next screen
  const selectCallout = (c: FeatureCallout) => {
    const pos = c.screens.indexOf(currentScreen.id);
    const targetId = pos >= 0 ? c.screens[(pos + 1) % c.screens.length] : c.screens[0];
    const idx = APP_SCREENS.findIndex((s) => s.id === targetId);
    if (idx >= 0) setScreenIdx(idx);
  };

  if (viewMode === 'architecture') {
    return <AppArchitectureView active={active} reducedMotion={reducedMotion} onBack={() => setViewMode('app')} />;
  }

  const renderCallout = (c: FeatureCallout, side: 'left' | 'right', row: number) => {
    const isSel = c.screens.includes(currentScreen.id);
    const pos = c.screens.indexOf(currentScreen.id);
    const multi = c.screens.length > 1;
    return (
      <button
        key={c.id}
        type="button"
        className={`callout-card ${side}`}
        title={multi && isSel ? `Click again for next screen (${c.screens.length} screens)` : `Show ${c.title}`}
        aria-pressed={isSel}
        onClick={() => selectCallout(c)}
        style={{
          gridColumn: side === 'left' ? 1 : 5,
          gridRow: row + 2,
          alignSelf: 'center',
          width: '100%',
          textAlign: 'left',
          padding: '8px 11px',
          borderRadius: 11,
          cursor: 'pointer',
          background: isSel ? `color-mix(in srgb, ${c.color} 8%, var(--surface-solid))` : 'var(--surface-solid)',
          border: `1.5px solid ${isSel ? c.color : 'var(--border)'}`,
          ...(side === 'left'
            ? { borderLeft: `4px solid ${isSel ? c.color : 'var(--border)'}` }
            : { borderRight: `4px solid ${isSel ? c.color : 'var(--border)'}` }),
          boxShadow: isSel ? `0 0 0 2px color-mix(in srgb, ${c.color} 20%, transparent)` : 'var(--shadow-sm)',
          display: 'flex',
          alignItems: 'center',
          gap: 9,
          transform: isSel ? `translateX(${side === 'left' ? 4 : -4}px)` : 'none',
        }}
      >
        <div
          style={{
            width: 32,
            height: 32,
            borderRadius: 8,
            flexShrink: 0,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            background: isSel ? c.color : `color-mix(in srgb, ${c.color} 12%, var(--surface-solid))`,
            color: isSel ? '#07110b' : c.color,
          }}
        >
          <c.Icon size={16} />
        </div>
        <div style={{ minWidth: 0, flex: 1 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 4 }}>
            <span style={{ fontSize: '0.82rem', fontWeight: 800, color: isSel ? c.color : 'var(--text)' }}>{c.title}</span>
            {multi && (
              <span
                style={{
                  fontSize: '0.60rem',
                  fontWeight: 700,
                  padding: '1px 6px',
                  borderRadius: 999,
                  whiteSpace: 'nowrap',
                  background: isSel
                    ? `color-mix(in srgb, ${c.color} 14%, var(--surface-solid))`
                    : 'color-mix(in srgb, var(--text) 7%, var(--surface-solid))',
                  border: `1px solid ${isSel ? `color-mix(in srgb, ${c.color} 45%, var(--border))` : 'var(--border)'}`,
                  color: isSel ? c.color : 'var(--muted)',
                }}
              >
                {isSel ? `${pos + 1} / ${c.screens.length} · click again` : `${c.screens.length} screens`}
              </span>
            )}
          </div>
          <div style={{ fontSize: '0.70rem', color: 'var(--muted)', marginTop: 1 }}>{c.shortDesc}</div>
        </div>
      </button>
    );
  };

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
      <style>{`
        .callout-card { transition: border-color 180ms ease, transform 180ms ease, box-shadow 180ms ease, background 180ms ease; }
        .callout-card.left:hover { transform: translateX(4px); }
        .callout-card.right:hover { transform: translateX(-4px); }
        .nav-btn { transition: background 160ms ease, border-color 160ms ease, color 160ms ease; }
        .nav-btn:hover { background: var(--ok); border-color: var(--ok); color: var(--accent-contrast); }
        .dot-btn { transition: width 180ms ease, background 180ms ease; }
        @media (prefers-reduced-motion: reduce) {
          .callout-card, .callout-card.left:hover, .callout-card.right:hover, .nav-btn, .nav-btn:hover, .dot-btn { transition: none; transform: none; }
        }
      `}</style>

      {/* Status row */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: '0.74rem', color: 'var(--muted)', minWidth: 0 }}>
          <span aria-hidden style={{ width: 7, height: 7, borderRadius: 999, flexShrink: 0, background: 'var(--ok)' }} />
          <span style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
            Screen <b className="tabular-nums" style={{ color: 'var(--text)' }}>{currentScreen.id} / {APP_SCREENS.length}</b>
            <span style={{ color: 'var(--subtle)' }}> · </span>
            <b style={{ color: 'var(--text)' }}>{currentScreen.title.replace(/^\d+\.\s*/, '')}</b>
          </span>
        </span>
        <span style={{ fontSize: '0.70rem', color: 'var(--muted)', whiteSpace: 'nowrap' }}>
          Click a feature · use ‹ › to browse
        </span>
      </div>

      {/* Center stage: 4 left callouts — phone — 4 right callouts, aligned row by row */}
      <div
        style={{
          flex: 1,
          minHeight: 0,
          display: 'grid',
          gridTemplateColumns: 'minmax(0, 1fr) 34px 204px 34px minmax(0, 1fr)',
          gridTemplateRows: 'auto repeat(4, minmax(0, 1fr))',
          rowGap: 6,
          alignItems: 'stretch',
        }}
      >
        {/* Column headers */}
        <div
          style={{
            gridColumn: 1,
            gridRow: 1,
            display: 'flex',
            alignItems: 'center',
            gap: 5,
            fontSize: '0.70rem',
            fontWeight: 800,
            color: 'var(--ok)',
            textTransform: 'uppercase',
            letterSpacing: '0.06em',
          }}
        >
          Farmer Actions
        </div>
        <div
          style={{
            gridColumn: 5,
            gridRow: 1,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'flex-end',
            gap: 5,
            fontSize: '0.70rem',
            fontWeight: 800,
            color: 'var(--accent-cool)',
            textTransform: 'uppercase',
            letterSpacing: '0.06em',
          }}
        >
          Farmer Insights
        </div>

        {/* Left callouts + connectors */}
        {leftCallouts.map((c, i) => (
          <Fragment key={c.id}>
            {renderCallout(c, 'left', i)}
            <div style={{ gridColumn: 2, gridRow: i + 2, display: 'flex', minWidth: 0, minHeight: 0 }}>
              <HConnector active={c.screens.includes(currentScreen.id)} color={c.color} />
            </div>
          </Fragment>
        ))}

        {/* Center hero phone spans every row */}
        <div
          style={{
            gridColumn: 3,
            gridRow: '1 / -1',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 7,
            zIndex: 2,
            minHeight: 0,
          }}
        >
          <div
            style={{
              width: 200,
              height: 366,
              borderRadius: 28,
              padding: 7,
              background: '#0b140f',
              border: '2.5px solid var(--border-strong)',
              boxShadow: 'var(--shadow-lg)',
              display: 'flex',
              flexDirection: 'column',
              flexShrink: 0,
            }}
          >
            <div style={{ flex: 1, borderRadius: 20, overflow: 'hidden', background: '#07110b', position: 'relative' }}>
              <motion.img
                key={currentScreen.src}
                src={currentScreen.src}
                alt={`${currentScreen.title} — ${currentScreen.caption}`}
                initial={{ opacity: reducedMotion ? 1 : 0 }}
                animate={{ opacity: 1 }}
                transition={{ duration: reducedMotion ? 0 : 0.28, ease: MOTION.easeOut }}
                style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'top center', display: 'block' }}
              />
              <div
                style={{
                  position: 'absolute',
                  left: 6,
                  right: 6,
                  bottom: 6,
                  padding: '4px 8px',
                  borderRadius: 8,
                  background: 'rgba(7, 17, 11, 0.88)',
                  border: '1px solid var(--border-strong)',
                  color: '#fff',
                  textAlign: 'center',
                }}
              >
                <div style={{ fontSize: '0.68rem', fontWeight: 800, color: 'var(--ok)' }}>{currentScreen.title}</div>
                <div style={{ fontSize: '0.60rem', color: '#cbd5e1' }}>{currentScreen.caption}</div>
              </div>
            </div>
          </div>

          {/* Prev / dots / next controls */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <button
              type="button"
              className="nav-btn"
              aria-label="Previous screen"
              title="Previous screen"
              onClick={goPrev}
              style={{
                width: 22,
                height: 22,
                borderRadius: 999,
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
                padding: 0,
                marginRight: 3,
                background: 'var(--surface-solid)',
                border: '1px solid var(--border-strong)',
                color: 'var(--text)',
              }}
            >
              <ChevronLeft size={13} />
            </button>
            {APP_SCREENS.map((s, idx) => (
              <button
                key={s.id}
                type="button"
                className="dot-btn"
                title={s.title}
                aria-label={s.title}
                aria-current={screenIdx === idx ? 'true' : undefined}
                onClick={() => setScreenIdx(idx)}
                style={{
                  width: screenIdx === idx ? 16 : 6,
                  height: 6,
                  borderRadius: 999,
                  border: 'none',
                  padding: 0,
                  cursor: 'pointer',
                  background: screenIdx === idx ? 'var(--ok)' : 'var(--border-strong)',
                }}
              />
            ))}
            <button
              type="button"
              className="nav-btn"
              aria-label="Next screen"
              title="Next screen"
              onClick={goNext}
              style={{
                width: 22,
                height: 22,
                borderRadius: 999,
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
                padding: 0,
                marginLeft: 3,
                background: 'var(--surface-solid)',
                border: '1px solid var(--border-strong)',
                color: 'var(--text)',
              }}
            >
              <ChevronRight size={13} />
            </button>
          </div>
        </div>

        {/* Right callouts + connectors */}
        {rightCallouts.map((c, i) => (
          <Fragment key={c.id}>
            <div style={{ gridColumn: 4, gridRow: i + 2, display: 'flex', minWidth: 0, minHeight: 0 }}>
              <HConnector active={c.screens.includes(currentScreen.id)} color={c.color} flip />
            </div>
            {renderCallout(c, 'right', i)}
          </Fragment>
        ))}
      </div>

      {/* Bottom strip: Tech Stack + System Architecture toggle */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 8,
          padding: '6px 12px',
          borderRadius: 11,
          background: 'var(--surface-solid)',
          border: '1px solid var(--border)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 7, flexWrap: 'wrap' }}>
          <span style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--subtle)', textTransform: 'uppercase' }}>Tech Stack:</span>
          {['Flutter', 'Supabase', 'Sarvam AI', 'Python'].map((tech) => (
            <span
              key={tech}
              style={{
                fontSize: '0.72rem',
                fontWeight: 700,
                padding: '2px 9px',
                borderRadius: 999,
                background: 'color-mix(in srgb, var(--text) 5%, var(--surface-solid))',
                border: '1px solid var(--border-strong)',
                color: 'var(--text)',
              }}
            >
              {tech}
            </span>
          ))}
          <span
            style={{
              fontSize: '0.70rem',
              fontWeight: 700,
              padding: '2px 9px',
              borderRadius: 999,
              background: 'color-mix(in srgb, var(--warn) 14%, var(--surface-solid))',
              border: '1px solid var(--warn)',
              color: 'var(--warn)',
            }}
          >
            Gunning Fog Index: 7–8 (reducing further)
          </span>
        </div>

        <button
          type="button"
          onClick={() => setViewMode('architecture')}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 6,
            padding: '5px 12px',
            borderRadius: 999,
            fontSize: '0.74rem',
            fontWeight: 700,
            cursor: 'pointer',
            background: 'color-mix(in srgb, var(--ok) 14%, var(--surface-solid))',
            border: '1.5px solid var(--ok)',
            color: 'var(--ok)',
          }}
        >
          <Layers size={13} /> System Architecture
        </button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 6.3 Operator Web Dashboard (web1.png + 6 Features + 6-Stage Sequence)
// ---------------------------------------------------------------------------
const OPERATOR_STEPS = [
  { num: 1, title: 'Field Mapping', desc: 'Verify registered field coordinates & boundary.', color: 'var(--ok)', tag: 'Live' },
  { num: 2, title: 'Mission Planning', desc: 'Define survey area, overlap & flight path.', color: 'var(--accent-cool)', tag: 'Live' },
  { num: 3, title: 'Mission Transfer', desc: 'Export & hand off plan to Mission Planner / ArduPilot.', color: 'var(--warn)', tag: 'Handoff' },
  { num: 4, title: 'AOI Review', desc: 'Inspect AI-flagged weak zones & rank priority.', color: 'var(--bad)', tag: 'Live' },
  { num: 5, title: 'Pre-Flight Checks', desc: 'Confirm weather, battery & boundary safety.', color: 'var(--ok)', tag: 'Checklist' },
  { num: 6, title: 'Mission Monitoring', desc: 'Track mission status, history & operator approval.', color: 'var(--accent-cool)', tag: 'Oversight' },
];

function Step63OperatorDashboard({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [seqIdx, setSeqIdx] = useState(0);

  useEffect(() => {
    if (!active || reducedMotion) return;
    const iv = setInterval(() => setSeqIdx((p) => (p + 1) % OPERATOR_STEPS.length), 2000);
    return () => clearInterval(iv);
  }, [active, reducedMotion]);

  const leftOps = OPERATOR_STEPS.slice(0, 3);
  const rightOps = OPERATOR_STEPS.slice(3, 6);

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
        From field coordinates to a flight-ready mission — with operator approval at every gate.
      </div>

      {/* Main 3-Column Grid: 3 Left Features — Center web1.png — 3 Right Features */}
      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 0.78fr) minmax(0, 1.55fr) minmax(0, 0.78fr)', gap: 12, alignItems: 'center' }}>
        <div style={{ display: 'grid', gap: 9 }}>
          {leftOps.map((op, i) => {
            const isSel = seqIdx === i;
            return (
              <button
                key={op.num}
                type="button"
                onClick={() => setSeqIdx(i)}
                style={{
                  textAlign: 'left',
                  padding: '10px 12px',
                  borderRadius: 12,
                  cursor: 'pointer',
                  background: 'var(--surface-solid)',
                  border: `1.5px solid ${isSel ? op.color : 'var(--border)'}`,
                  boxShadow: isSel ? `0 0 0 2px color-mix(in srgb, ${op.color} 20%, transparent)` : 'var(--shadow-sm)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                  <span style={{ fontSize: '0.84rem', fontWeight: 800, color: isSel ? op.color : 'var(--text)' }}>
                    {op.num}. {op.title}
                  </span>
                  <span style={{ fontSize: '0.60rem', fontWeight: 700, padding: '1px 6px', borderRadius: 999, background: 'rgba(255,255,255,0.08)', color: op.color }}>
                    {op.tag}
                  </span>
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: 3, lineHeight: 1.35 }}>{op.desc}</div>
              </button>
            );
          })}
        </div>

        {/* Center: Actual Operator Dashboard Screenshot (web1.png) */}
        <div
          style={{
            height: '100%',
            minHeight: 0,
            borderRadius: 14,
            overflow: 'hidden',
            background: 'var(--surface-solid)',
            border: '1.5px solid var(--border-strong)',
            boxShadow: 'var(--shadow-md)',
            display: 'flex',
            flexDirection: 'column',
          }}
        >
          <div style={{ flex: 1, minHeight: 0, position: 'relative', background: '#07110b' }}>
            <img
              src="/presentation/assets/web1.webp"
              alt="AgriVyaan Operator Web Dashboard showing registered field map, mission planning, and AOI review"
              style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
            />
          </div>
          <div style={{ padding: '7px 12px', background: 'var(--bg-elevated)', borderTop: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
            <span style={{ fontSize: '0.74rem', fontWeight: 800, color: OPERATOR_STEPS[seqIdx].color }}>
              Step {OPERATOR_STEPS[seqIdx].num}: {OPERATOR_STEPS[seqIdx].title}
            </span>
            <span style={{ fontSize: '0.68rem', color: 'var(--muted)' }}>
              {OPERATOR_STEPS[seqIdx].desc}
            </span>
          </div>
        </div>

        <div style={{ display: 'grid', gap: 9 }}>
          {rightOps.map((op, i) => {
            const idx = i + 3;
            const isSel = seqIdx === idx;
            return (
              <button
                key={op.num}
                type="button"
                onClick={() => setSeqIdx(idx)}
                style={{
                  textAlign: 'left',
                  padding: '10px 12px',
                  borderRadius: 12,
                  cursor: 'pointer',
                  background: 'var(--surface-solid)',
                  border: `1.5px solid ${isSel ? op.color : 'var(--border)'}`,
                  boxShadow: isSel ? `0 0 0 2px color-mix(in srgb, ${op.color} 20%, transparent)` : 'var(--shadow-sm)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                  <span style={{ fontSize: '0.84rem', fontWeight: 800, color: isSel ? op.color : 'var(--text)' }}>
                    {op.num}. {op.title}
                  </span>
                  <span style={{ fontSize: '0.60rem', fontWeight: 700, padding: '1px 6px', borderRadius: 999, background: 'rgba(255,255,255,0.08)', color: op.color }}>
                    {op.tag}
                  </span>
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: 3, lineHeight: 1.35 }}>{op.desc}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Bottom Strip: Honest Tech Stack + Closing Line */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, padding: '7px 12px', borderRadius: 11, background: 'var(--surface-solid)', border: '1px solid var(--border)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
          <span style={{ fontSize: '0.66rem', fontWeight: 700, color: 'var(--subtle)', textTransform: 'uppercase' }}>Stack:</span>
          {['Next.js / React', 'Map Library', 'Supabase', 'Python / FastAPI', 'Mission Planner (Handoff)'].map((tech) => (
            <span key={tech} style={{ fontSize: '0.68rem', fontWeight: 700, padding: '2px 8px', borderRadius: 999, background: 'var(--bg-elevated)', border: '1px solid var(--border)', color: 'var(--text)' }}>
              {tech}
            </span>
          ))}
        </div>
        <span style={{ fontSize: '0.72rem', fontWeight: 600, color: 'var(--ok)' }}>
          Operator converts field info into a mission; AI flags where closer check is needed.
        </span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main Slide 6 Component (6.1, 6.2 & 6.3)
// ---------------------------------------------------------------------------
export default function Slide100OurAnswer({ active, step, reducedMotion, t }: SlideProps) {
  const [localStep, setLocalStep] = useState<number>(step);

  useEffect(() => {
    setLocalStep(Math.max(0, Math.min(2, step)));
  }, [step]);

  const pillLabel =
    localStep === 0
      ? t('Slide 6 · 6.1 — Introducing AgriVyaan', 'स्लाइड 6 · 6.1 — एग्रीव्यान परिचय')
      : localStep === 1
      ? t('Slide 6 · 6.2 — AgriVyaan Mobile App', 'स्लाइड 6 · 6.2 — एग्रीव्यान मोबाइल ऐप')
      : t('Slide 6 · 6.3 — Operator Web Dashboard', 'स्लाइड 6 · 6.3 — ऑपरेटर वेब डैशबोर्ड');

  const headline =
    localStep === 0
      ? 'AgriVyaan: Detect → Verify → Act'
      : localStep === 1
      ? 'Voice-first field companion for small farmers'
      : 'Operator Dashboard: Field to Flight-Ready Mission';

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%' }}>
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <span className="pres-pill">{pillLabel}</span>
          <div style={{ display: 'flex', gap: 6 }}>
            {[
              { idx: 0, label: '6.1 Introduction' },
              { idx: 1, label: '6.2 Mobile App' },
              { idx: 2, label: '6.3 Operator Web' },
            ].map((tab) => (
              <button
                key={tab.idx}
                type="button"
                onClick={() => setLocalStep(tab.idx)}
                style={{
                  fontSize: '0.72rem',
                  fontWeight: 700,
                  padding: '4px 10px',
                  borderRadius: 999,
                  cursor: 'pointer',
                  border: `1px solid ${localStep === tab.idx ? 'var(--accent)' : 'var(--border)'}`,
                  background: localStep === tab.idx ? 'var(--accent)' : 'rgba(255,255,255,0.04)',
                  color: localStep === tab.idx ? 'var(--accent-contrast)' : 'var(--muted)',
                }}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <AnimatedHeadline
          text={headline}
          highlightWord={localStep === 0 ? 'Verify' : localStep === 1 ? 'Voice-first' : 'Mission'}
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
        />
      </div>

      <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', margin: '6px 0' }}>
        {localStep === 0 && <Step61Intro active={active} reducedMotion={reducedMotion} />}
        {localStep === 1 && <Step62MobileApp active={active} reducedMotion={reducedMotion} />}
        {localStep === 2 && <Step63OperatorDashboard active={active} reducedMotion={reducedMotion} />}
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote={
          localStep === 0
            ? 'Slide 6.1: AgriVyaan Detect → Verify → Act workflow.'
            : localStep === 1
            ? 'Slide 6.2: Actual Flutter app screens (1–10); Gunning Fog Index 7–8 (reducing further).'
            : 'Slide 6.3: Operator web dashboard (web1.png); mission upload uses Mission Planner / ArduPilot handoff.'
        }
      />
    </div>
  );
}
