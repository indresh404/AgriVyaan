import { useEffect, useState } from 'react';
import { motion } from 'motion/react';
import {
  AlertTriangle,
  CheckCircle2,
  CloudRain,
  Crosshair,
  ExternalLink,
  History,
  Languages,
  Lightbulb,
  Microscope,
  PhoneCall,
  Radio,
  Satellite,
  ScanSearch,
  Smartphone,
  SprayCan,
  Wallet,
} from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

const EASE_OUT = MOTION.easeOut;

export const meta: SlideMeta = {
  title: 'Existing Systems & Remaining Problem',
  steps: 6,
  adSeconds: 18,
  ad: 'full',
  sources: ['cost_per_acre_est', 'reading_level_existing_apps', 'namo_drone_didi_target'],
  notes:
    'Slide 5 (5.1–5.5): Existing approaches vs practical smallholder gaps — Calling an expert (Kisan Call Centre 1800-180-1551), Mobile apps (Plantix, Kisan Suvidha), Ground sensors (Fasal), Aerial monitoring & spraying (Croptic, Taranis, Sentera, PIX4Dfields, Namo Drone Didi), and the 8 key problems we found.',
};

interface SourceTag {
  label: string;
  url: string;
}

function SourceTagBar({ tags, note }: { tags: SourceTag[]; note?: string }) {
  return (
    <div
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 6,
        marginTop: 6,
        paddingTop: 6,
        borderTop: '1px solid var(--border)',
      }}
    >
      <span style={{ fontSize: '0.65rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--subtle)' }}>
        Sources:
      </span>
      {tags.map((tag) => (
        <a
          key={tag.label}
          href={tag.url}
          target="_blank"
          rel="noopener noreferrer"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4,
            fontSize: '0.66rem',
            fontWeight: 600,
            padding: '2px 8px',
            borderRadius: 999,
            background: 'rgba(108, 212, 130, 0.10)',
            border: '1px solid var(--border)',
            color: 'var(--accent)',
            textDecoration: 'none',
          }}
        >
          <span>{tag.label}</span>
          <ExternalLink size={10} />
        </a>
      ))}
      {note && (
        <span style={{ fontSize: '0.65rem', color: 'var(--subtle)', marginLeft: 'auto' }}>
          {note}
        </span>
      )}
    </div>
  );
}

// Reusable 55% Left (Existing Solutions) / 45% Right (Gaps in Red) Layout
function SplitComparison({
  leftTitle,
  leftIcon,
  leftContent,
  rightTitle,
  gaps,
  visual,
  sources,
  sourceNote,
}: {
  leftTitle: string;
  leftIcon: React.ReactNode;
  leftContent: React.ReactNode;
  rightTitle: string;
  gaps: string[];
  visual?: React.ReactNode;
  sources: SourceTag[];
  sourceNote?: string;
}) {
  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1.22fr) minmax(0, 1fr)', gap: 14 }}>
        {/* Left 55%: Existing Approaches (Solid Card) */}
        <div style={{ padding: 14, borderRadius: 14, background: 'var(--surface-solid)', border: '1px solid rgba(108, 212, 130, 0.35)', boxShadow: 'var(--shadow-sm)', display: 'flex', flexDirection: 'column', justifyContent: 'space-between', minHeight: 0 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: '0.86rem', fontWeight: 800, color: 'var(--ok)', marginBottom: 8 }}>
              {leftIcon}
              <span>{leftTitle}</span>
            </div>
            {leftContent}
          </div>
          {visual && <div style={{ marginTop: 8 }}>{visual}</div>}
        </div>

        {/* Right 45%: Practical Gaps in Red (Solid Card) */}
        <div style={{ padding: 14, borderRadius: 14, background: 'var(--surface-solid)', border: '1.5px solid rgba(240, 109, 91, 0.55)', boxShadow: 'var(--shadow-sm)', display: 'flex', flexDirection: 'column', justifyContent: 'space-between', minHeight: 0 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: '0.86rem', fontWeight: 800, color: 'var(--bad)', marginBottom: 10 }}>
              <AlertTriangle size={16} />
              <span>{rightTitle}</span>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {gaps.map((g, i) => (
                <div
                  key={g}
                  style={{
                    padding: '9px 12px',
                    borderRadius: 10,
                    background: 'var(--bg-elevated)',
                    borderLeft: '3px solid var(--bad)',
                    borderTop: '1px solid var(--border)',
                    borderRight: '1px solid var(--border)',
                    borderBottom: '1px solid var(--border)',
                    fontSize: '0.80rem',
                    lineHeight: 1.4,
                    color: 'var(--text)',
                    animation: `slide5FadeUp 360ms cubic-bezier(0.22, 1, 0.36, 1) ${i * 80}ms both`,
                  }}
                >
                  {g}
                </div>
              ))}
            </div>
          </div>

          <div style={{ fontSize: '0.70rem', color: 'var(--muted)', paddingTop: 8, borderTop: '1px solid var(--border)' }}>
            Practical gap observed for smallholder potato fields (&lt; 2 ha).
          </div>
        </div>
      </div>

      <SourceTagBar tags={sources} note={sourceNote} />
    </div>
  );
}

// ---------------------------------------------------------------------------
// 5.1 Calling an Expert
// ---------------------------------------------------------------------------
function Step51ExpertAdvice() {
  return (
    <SplitComparison
      leftTitle="What Farmers Can Do Today"
      leftIcon={<PhoneCall size={16} />}
      rightTitle="What Remains Difficult"
      leftContent={
        <div style={{ display: 'grid', gap: 8 }}>
          {[
            { name: 'Local Experienced Farmer (“Kaka”)', desc: 'Nearby practical advice on spraying & mixing (from our field interviews).' },
            { name: 'Agricultural Expert / Extension Officer', desc: 'Specialist help identifying the problem and deciding treatment.' },
            { name: 'Kisan Call Centre (1800-180-1551)', desc: 'Toll-free government helpline in local languages; queries escalate to specialists.' },
          ].map((item) => (
            <div key={item.name} style={{ padding: '8px 10px', borderRadius: 9, background: 'rgba(255,255,255,0.04)', border: '1px solid var(--border)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.80rem', fontWeight: 700, color: 'var(--ok)' }}>
                <CheckCircle2 size={13} /> {item.name}
              </div>
              <div style={{ fontSize: '0.73rem', color: 'var(--muted)', marginTop: 2 }}>{item.desc}</div>
            </div>
          ))}
        </div>
      }
      visual={
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 14px', borderRadius: 10, background: 'rgba(108, 212, 130, 0.12)', border: '1px solid var(--ok)' }}>
          <div>
            <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--ok)', textTransform: 'uppercase' }}>Govt Toll-Free Helpline</div>
            <div className="tabular-nums" style={{ fontSize: '1.35rem', fontWeight: 800, color: '#fff' }}>1800-180-1551</div>
          </div>
          <span style={{ fontSize: '0.72rem', color: 'var(--muted)', textAlign: 'right' }}>
            Local-language phone support<br />(visit cost ≠ phone cost)
          </span>
        </div>
      }
      gaps={[
        'Interviewed farmers didn’t know where to find an expert and expected an on-site visit to cost more.',
        'Phone advice is toll-free, but the farmer still must describe symptoms and explain where in the field they occur.',
        'Without a visual map of the field, remote advice remains approximate.',
      ]}
      sources={[
        { label: 'Kisan Call Centre (dackkms.gov.in)', url: 'https://www.dackkms.gov.in/Account/aboutus.aspx' },
      ]}
    />
  );
}

// ---------------------------------------------------------------------------
// 5.2 Mobile Apps
// ---------------------------------------------------------------------------
function Step52MobileApps() {
  return (
    <SplitComparison
      leftTitle="Existing Mobile Apps"
      leftIcon={<Smartphone size={16} />}
      rightTitle="What a Single Leaf Photo Doesn’t Tell Us"
      leftContent={
        <div style={{ display: 'grid', gap: 8 }}>
          {[
            { name: 'Plantix', desc: 'Photo-based crop diagnosis, treatment suggestions & an expert community.' },
            { name: 'Kisan Suvidha', desc: 'Weather, agricultural advisories, soil health info & Kisan Call Centre access.' },
          ].map((app) => (
            <div key={app.name} style={{ padding: '8px 10px', borderRadius: 9, background: 'rgba(255,255,255,0.04)', border: '1px solid var(--border)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.82rem', fontWeight: 700, color: 'var(--ok)' }}>
                <CheckCircle2 size={13} /> {app.name}
              </div>
              <div style={{ fontSize: '0.74rem', color: 'var(--muted)', marginTop: 2 }}>{app.desc}</div>
            </div>
          ))}
        </div>
      }
      visual={
        <div style={{ display: 'grid', gridTemplateColumns: '110px 1fr', gap: 10, alignItems: 'center', padding: 8, borderRadius: 10, background: 'rgba(255,255,255,0.03)', border: '1px solid var(--border)' }}>
          <div style={{ textAlign: 'center' }}>
            <img src="/assets/crop/Early Blight.jpeg" alt="Single leaf close-up photo" style={{ width: '100%', height: 74, objectFit: 'cover', borderRadius: 7, border: '1.5px solid var(--ok)' }} />
            <div style={{ fontSize: '0.64rem', color: 'var(--ok)', fontWeight: 700, marginTop: 2 }}>1 Leaf Photo</div>
          </div>
          <div style={{ position: 'relative', height: 88, borderRadius: 8, overflow: 'hidden', border: '1px solid var(--bad)' }}>
            <img src="/assets/survey/full_field1.jpeg" alt="Wide field image with only one point checked" style={{ width: '100%', height: '100%', objectFit: 'cover', opacity: 0.72 }} />
            <div style={{ position: 'absolute', left: '46%', top: '44%', width: 12, height: 12, borderRadius: '50%', background: 'var(--bad)', border: '2px solid #fff', boxShadow: '0 0 10px var(--bad)' }} />
            <span style={{ position: 'absolute', right: 6, bottom: 5, fontSize: '0.64rem', fontWeight: 700, padding: '2px 6px', borderRadius: 999, background: 'rgba(7,17,11,0.84)', color: '#fff' }}>
              Rest of field unassessed
            </span>
          </div>
        </div>
      }
      gaps={[
        'The farmer must first notice a suspicious plant and walk over to photograph it.',
        'Diagnosis from one leaf photo does not show how far the problem has spread across the field.',
        'The farmer still must inspect other areas to decide where to act (single-photo limitation).',
        'Existing app advisories often read at a Gunning Fog Index of 10–11 (grade 10–11 reading level), hard to act on quickly in the field.',
      ]}
      sources={[
        { label: 'Plantix', url: 'https://plantix.net/en/' },
        { label: 'Kisan Suvidha (Vikaspedia)', url: 'https://agriculture.vikaspedia.in/viewcontent/agriculture/ict-applications-in-agriculture/kisan-call-center-app' },
      ]}
    />
  );
}

// ---------------------------------------------------------------------------
// 5.3 Ground Sensors
// ---------------------------------------------------------------------------
function Step53GroundSensors() {
  return (
    <SplitComparison
      leftTitle="Existing Ground Sensor Systems"
      leftIcon={<Radio size={16} />}
      rightTitle="What a Fixed Sensor Can’t Directly Observe"
      leftContent={
        <div style={{ display: 'grid', gap: 8 }}>
          {[
            { name: 'Fasal', desc: 'Soil moisture sensors, weather stations & irrigation automation — plus disease-risk forecasts, spray-timing advice & historical records.' },
            { name: 'Fasal Soil Moisture Unit', desc: 'Measures root-zone soil moisture & temperature, sends readings to app & stores history.' },
          ].map((s) => (
            <div key={s.name} style={{ padding: '8px 10px', borderRadius: 9, background: 'rgba(255,255,255,0.04)', border: '1px solid var(--border)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.82rem', fontWeight: 700, color: 'var(--ok)' }}>
                <CheckCircle2 size={13} /> {s.name}
              </div>
              <div style={{ fontSize: '0.73rem', color: 'var(--muted)', marginTop: 2 }}>{s.desc}</div>
            </div>
          ))}
        </div>
      }
      visual={
        <div style={{ padding: '8px 10px', borderRadius: 10, background: 'rgba(255,255,255,0.03)', border: '1px solid var(--border)' }}>
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--muted)', marginBottom: 4 }}>Illustration of field variability</div>
          <svg viewBox="0 0 320 92" style={{ width: '100%', height: 'auto' }} role="img" aria-label="Illustration of field variability showing one fixed ground sensor point and varied patches elsewhere">
            <rect x="6" y="6" width="308" height="80" rx="8" fill="rgba(108, 212, 130, 0.14)" stroke="var(--ok)" strokeWidth="1.4" />
            <ellipse cx="225" cy="46" rx="48" ry="24" fill="rgba(240, 179, 66, 0.25)" stroke="var(--warn)" strokeDasharray="4 3" />
            <ellipse cx="268" cy="34" rx="26" ry="18" fill="rgba(240, 109, 91, 0.35)" stroke="var(--bad)" />
            <circle cx="62" cy="46" r="7" fill="var(--accent-cool)" stroke="#fff" strokeWidth="1.5" />
            <text x="76" y="49" fontSize="9.5" fontWeight="700" fill="var(--accent-cool)">Fixed Sensor Point</text>
            <text x="235" y="76" textAnchor="middle" fontSize="8.5" fontWeight="700" fill="var(--bad)">Unobserved stress / disease patches</text>
          </svg>
        </div>
      }
      gaps={[
        'A sensor measures conditions at its installation point; soil & crop stress elsewhere in the field may differ.',
        'Multiple sensor nodes are needed to capture field variability (hardware capex for seasonal smallholders).',
        'Soil moisture & weather readings alone cannot confirm which visible disease is on a specific leaf.',
      ]}
      sources={[
        { label: 'Fasal Platform', url: 'https://www.fasal.co/fasal-story' },
        { label: 'Fasal Soil Moisture Unit', url: 'https://www.fasal.co/soil-moisture-unit' },
      ]}
    />
  );
}

// ---------------------------------------------------------------------------
// 5.4 Aerial Monitoring & Spraying
// ---------------------------------------------------------------------------
function Step54AerialSolutions() {
  const systems = [
    { name: 'Croptic', desc: 'Drone imagery & AI weed maps for targeted spraying.' },
    { name: 'Taranis', desc: 'Sub-millimetre leaf-level aerial imagery & AI threat analysis.' },
    { name: 'Sentera FieldAgent', desc: 'Drone, satellite & ground imagery, analytics & historical trends.' },
    { name: 'PIX4Dfields', desc: 'Drone & satellite mapping, crop indices & application maps.' },
    { name: 'Namo Drone Didi', desc: 'Supports women’s SHGs providing rental drone spraying services.' },
  ];

  return (
    <SplitComparison
      leftTitle="Existing Aerial & Spraying Approaches"
      leftIcon={<Satellite size={16} />}
      rightTitle="Practical Constraints for Smallholders"
      leftContent={
        <div style={{ display: 'grid', gap: 6 }}>
          {systems.map((s) => (
            <div key={s.name} style={{ padding: '6px 10px', borderRadius: 8, background: 'rgba(255,255,255,0.04)', border: '1px solid var(--border)' }}>
              <span style={{ fontSize: '0.79rem', fontWeight: 700, color: 'var(--ok)' }}>{s.name}: </span>
              <span style={{ fontSize: '0.73rem', color: 'var(--muted)' }}>{s.desc}</span>
            </div>
          ))}
        </div>
      }
      gaps={[
        'Satellite imagery: Cloud cover can obscure optical views; resolution & revisit gaps miss small early patches.',
        'Drone scouting: Flight time, battery limits, weather & operator availability constrain coverage per visit.',
        'Affordability: Multispectral hardware or enterprise scouting subscriptions add cost for < 1 ha farms.',
        'Spraying drones (e.g., Namo Drone Didi) focus on spray delivery — diagnosing & triaging zones is a separate step.',
      ]}
      sources={[
        { label: 'Croptic', url: 'https://www.croptic.ai/en/how-it-works' },
        { label: 'Taranis', url: 'https://www.taranis.com/analysis' },
        { label: 'Sentera', url: 'https://sentera.com/fieldagent/' },
        { label: 'PIX4Dfields', url: 'https://www.pix4d.com/product/pix4dfields' },
        { label: 'Namo Drone Didi (PIB)', url: 'https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=2085177&lang=2&reg=48' },
      ]}
    />
  );
}

// ---------------------------------------------------------------------------
// 5.5 8 Key Problems We Found (8-Point Summary)
// ---------------------------------------------------------------------------
const KEY_PROBLEMS = [
  { title: 'Field coverage', desc: 'Can’t check every plant daily.', color: 'var(--bad)', Icon: ScanSearch },
  { title: 'Targeted inspection', desc: 'Don’t know where to walk first.', color: 'var(--warn)', Icon: Crosshair },
  { title: 'Disease verification', desc: 'Photos alone can’t confirm disease.', color: 'var(--bad)', Icon: Microscope },
  { title: 'Unnecessary spraying', desc: 'Whole field sprayed — healthy plants too.', color: 'var(--warn)', Icon: SprayCan },
  { title: 'Environmental context', desc: 'Soil moisture & weather also matter.', color: 'var(--accent-cool)', Icon: CloudRain },
  { title: 'Field history', desc: 'No past records to compare.', color: 'var(--earth)', Icon: History },
  { title: 'Access to guidance', desc: 'Guidance not local or offline.', color: 'var(--accent)', Icon: Languages },
  { title: 'Affordability', desc: 'Drones & sensors cost too much.', color: 'var(--ok)', Icon: Wallet },
] as const;

function Step55RemainingProblem({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
      <style>{`
        .problem-tile { transition: transform 220ms ease, border-color 220ms ease, background 220ms ease; }
        .problem-tile:hover { transform: translateY(-2px); }
        @media (prefers-reduced-motion: reduce) {
          .problem-tile, .problem-tile:hover { transition: none; transform: none; }
        }
      `}</style>

      {/* One-line insight strip (solid tint, no dark bar) */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 9,
          padding: '8px 12px',
          borderRadius: 12,
          background: 'color-mix(in srgb, var(--warn) 8%, var(--surface-solid))',
          border: '1px solid color-mix(in srgb, var(--warn) 34%, var(--border))',
          borderLeft: '4px solid var(--warn)',
        }}
      >
        <span
          aria-hidden
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            width: 26,
            height: 26,
            borderRadius: 8,
            flexShrink: 0,
            color: 'var(--warn)',
            background: 'color-mix(in srgb, var(--warn) 16%, var(--surface-solid))',
          }}
        >
          <Lightbulb size={15} />
        </span>
        <span style={{ fontSize: '0.82rem', lineHeight: 1.35, color: 'var(--text)' }}>
          <b>Aerial images alone aren’t enough.</b> Crop health also needs <b>soil data</b> + <b>past records</b> — affordable for smallholders.
        </span>
      </div>

      {/* 8 problems in a 4 × 2 solid-card grid */}
      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gridTemplateRows: 'repeat(2, minmax(0, 1fr))', gap: 10 }}>
        {KEY_PROBLEMS.map((p, idx) => (
          <motion.article
            key={p.title}
            className="problem-tile"
            initial={reducedMotion ? false : { opacity: 0, y: 14 }}
            animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 14 }}
            transition={{ duration: reducedMotion ? 0 : 0.38, delay: reducedMotion ? 0 : idx * 0.05, ease: EASE_OUT }}
            style={{
              position: 'relative',
              display: 'flex',
              flexDirection: 'column',
              gap: 6,
              padding: '12px 13px 11px',
              borderRadius: 13,
              background: `color-mix(in srgb, ${p.color} 6%, var(--surface-solid))`,
              border: '1px solid color-mix(in srgb, var(--border) 82%, transparent)',
              borderTop: `3px solid ${p.color}`,
              boxShadow: '0 3px 10px rgba(0, 0, 0, 0.06)',
              overflow: 'hidden',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span
                className="tabular-nums"
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  width: 34,
                  height: 34,
                  borderRadius: '50%',
                  fontSize: '0.96rem',
                  fontWeight: 800,
                  background: p.color,
                  color: '#07110b',
                  boxShadow: '0 2px 6px rgba(0,0,0,0.18)',
                }}
              >
                {idx + 1}
              </span>
              <span
                aria-hidden
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  width: 30,
                  height: 30,
                  borderRadius: 9,
                  color: p.color,
                  background: `color-mix(in srgb, ${p.color} 14%, var(--surface-solid))`,
                }}
              >
                <p.Icon size={17} />
              </span>
            </div>
            <div style={{ fontSize: '1.04rem', fontWeight: 800, color: 'var(--text)', lineHeight: 1.18, marginTop: 'auto' }}>
              {p.title}
            </div>
            <div style={{ fontSize: '0.76rem', color: 'var(--muted)', lineHeight: 1.32 }}>
              {p.desc}
            </div>
          </motion.article>
        ))}
      </div>

      <SourceTagBar
        tags={[
          { label: 'Fasal', url: 'https://www.fasal.co/fasal-story' },
          { label: 'Sentera', url: 'https://sentera.com/fieldagent/' },
          { label: 'Plantix', url: 'https://plantix.net/en/' },
          { label: 'Kisan Call Centre', url: 'https://www.dackkms.gov.in/Account/aboutus.aspx' },
        ]}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// 5.6 Why Multiple Signals Matter (Animated 2D Crop + Environment Scene)
// ---------------------------------------------------------------------------
function Step56MultiSignal({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [pulse, setPulse] = useState(0);

  useEffect(() => {
    if (!active || reducedMotion) return;
    const iv = setInterval(() => setPulse((p) => (p + 1) % 4), 1300);
    return () => clearInterval(iv);
  }, [active, reducedMotion]);

  const signals = [
    { label: 'Aerial Images', sub: 'Field-wide patterns', color: 'var(--ok)', active: pulse === 0 },
    { label: 'Soil Condition', sub: 'Moisture & nutrients', color: 'var(--earth)', active: pulse === 1 },
    { label: 'Weather & Rain', sub: 'Forecast & flood risk', color: 'var(--accent-cool)', active: pulse === 2 },
    { label: 'Humidity & Temp', sub: 'Blight risk window', color: 'var(--warn)', active: pulse === 3 },
  ];

  const takeaways = [
    'One plant cannot represent an entire field.',
    'One image cannot tell the whole story.',
    'Understanding crop health requires multiple signals.',
  ];

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1.35fr) minmax(0, 0.9fr)', gap: 14 }}>
        {/* Left: Animated 2D Crop & Multi-Signal Field Scene */}
        <div
          style={{
            padding: 14,
            borderRadius: 14,
            background: 'var(--surface-solid)',
            border: '1px solid var(--border)',
            boxShadow: 'var(--shadow-sm)',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
            <span style={{ fontSize: '0.84rem', fontWeight: 800, color: 'var(--ok)' }}>
              1 Plant vs Group of Crops + 4 Field Signals
            </span>
            <span style={{ fontSize: '0.70rem', color: 'var(--muted)' }}>
              2D multi-signal crop check
            </span>
          </div>

          <svg viewBox="0 0 540 245" style={{ width: '100%', height: 'auto' }} role="img" aria-label="2D animated crop scene showing aerial drone scan, rain/weather, humidity/temperature, soil layer, 1 isolated plant vs a group of crops">
            <style>{`
              @keyframes droneHover56 { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(-5px); } }
              @keyframes scanSweep56 { 0%, 100% { opacity: 0.18; } 50% { opacity: 0.42; } }
              @keyframes swayCrop56 { 0%, 100% { transform: rotate(-1.5deg); } 50% { transform: rotate(1.5deg); } }
              .drone-56 { animation: droneHover56 2.6s ease-in-out infinite; }
              .beam-56 { animation: scanSweep56 2.2s ease-in-out infinite; }
              .crop-56 { transform-origin: bottom center; animation: swayCrop56 3.2s ease-in-out infinite; }
            `}</style>

            {/* Sky / Environment Badges */}
            <g>
              {/* Weather Cloud + Rain */}
              <rect x="14" y="12" width="136" height="44" rx="10" fill="rgba(77, 184, 201, 0.12)" stroke={pulse === 2 ? 'var(--accent-cool)' : 'var(--border)'} strokeWidth={pulse === 2 ? 2 : 1} />
              <text x="82" y="31" textAnchor="middle" fontSize="10.5" fontWeight="800" fill="var(--accent-cool)">Weather &amp; Rain</text>
              <text x="82" y="46" textAnchor="middle" fontSize="8.8" fill="var(--muted)">Rainfall &amp; waterlogging</text>

              {/* Drone (Aerial Image) */}
              <g className={reducedMotion ? undefined : 'drone-56'}>
                <rect x="195" y="10" width="150" height="46" rx="10" fill="rgba(108, 212, 130, 0.14)" stroke={pulse === 0 ? 'var(--ok)' : 'var(--border)'} strokeWidth={pulse === 0 ? 2 : 1} />
                <text x="270" y="30" textAnchor="middle" fontSize="10.5" fontWeight="800" fill="var(--ok)">Aerial Images</text>
                <text x="270" y="45" textAnchor="middle" fontSize="8.8" fill="var(--muted)">Whole-field canopy scan</text>
              </g>

              {/* Humidity & Temp */}
              <rect x="390" y="12" width="136" height="44" rx="10" fill="rgba(240, 179, 66, 0.12)" stroke={pulse === 3 ? 'var(--warn)' : 'var(--border)'} strokeWidth={pulse === 3 ? 2 : 1} />
              <text x="458" y="31" textAnchor="middle" fontSize="10.5" fontWeight="800" fill="var(--warn)">Humidity &amp; Temp</text>
              <text x="458" y="46" textAnchor="middle" fontSize="8.8" fill="var(--muted)">Blight spread conditions</text>
            </g>

            {/* Scan Cone over Group of Crops */}
            <polygon points="270,58 178,184 480,184" fill="rgba(108, 212, 130, 0.16)" className={reducedMotion ? undefined : 'beam-56'} />

            {/* Left Box: 1 Isolated Plant (Not Enough) */}
            <rect x="16" y="88" width="128" height="98" rx="10" fill="rgba(240, 109, 91, 0.08)" stroke="var(--bad)" strokeDasharray="4 3" strokeWidth="1.5" />
            <text x="80" y="106" textAnchor="middle" fontSize="9.5" fontWeight="800" fill="var(--bad)">1 Single Plant</text>
            {/* Single crop SVG */}
            <g transform="translate(80, 172)">
              <path d="M0 0 L0 -36" stroke="var(--ok)" strokeWidth="3" strokeLinecap="round" />
              <ellipse cx="-11" cy="-22" rx="10" ry="5.5" transform="rotate(-25 -11 -22)" fill="var(--ok)" />
              <ellipse cx="11" cy="-26" rx="10" ry="5.5" transform="rotate(25 11 -26)" fill="var(--bad)" />
              <circle cx="11" cy="-26" r="2.2" fill="#fff" />
            </g>
            <text x="80" y="180" textAnchor="middle" fontSize="8.2" fontWeight="700" fill="var(--bad)">Cannot show field spread</text>

            {/* Right Box: Group of Crops (Reveals Pattern) */}
            <rect x="164" y="88" width="360" height="98" rx="10" fill="rgba(108, 212, 130, 0.07)" stroke="var(--ok)" strokeWidth="1.6" />
            <text x="344" y="106" textAnchor="middle" fontSize="9.8" fontWeight="800" fill="var(--ok)">Group of Crops (Spatial Pattern + Patches)</text>
            {[200, 245, 290, 335, 380, 425, 470].map((cx, i) => {
              const isPatch = i === 3 || i === 4;
              const leafCol = isPatch ? 'var(--bad)' : 'var(--ok)';
              return (
                <g key={cx} transform={`translate(${cx}, 172)`}>
                  <g className={reducedMotion ? undefined : 'crop-56'}>
                    <path d="M0 0 L0 -34" stroke={leafCol} strokeWidth="2.8" strokeLinecap="round" />
                    <ellipse cx="-9" cy="-20" rx="8.5" ry="4.5" transform="rotate(-25 -9 -20)" fill={leafCol} />
                    <ellipse cx="9" cy="-25" rx="8.5" ry="4.5" transform="rotate(25 9 -25)" fill={leafCol} />
                    <ellipse cx="0" cy="-36" rx="6" ry="4" fill={leafCol} />
                  </g>
                </g>
              );
            })}
            <rect x="315" y="122" width="88" height="56" rx="8" fill="none" stroke="var(--bad)" strokeWidth="1.8" strokeDasharray="4 3" />
            <text x="359" y="182" textAnchor="middle" fontSize="8.2" fontWeight="800" fill="var(--bad)">Affected Group</text>

            {/* Soil Layer */}
            <rect x="16" y="196" width="508" height="38" rx="9" fill="rgba(199, 139, 78, 0.20)" stroke={pulse === 1 ? 'var(--earth)' : 'var(--border)'} strokeWidth={pulse === 1 ? 2 : 1.2} />
            <text x="270" y="214" textAnchor="middle" fontSize="10.5" fontWeight="800" fill="var(--earth)">
              Soil Condition Matters (Moisture, Drainage &amp; Nutrients)
            </text>
            <text x="270" y="227" textAnchor="middle" fontSize="8.5" fill="var(--muted)">
              Root-zone stress can mimic or accelerate foliar disease
            </text>
          </svg>
        </div>

        {/* Right: 4 Signal Chips + 3 Key Rules (Less Words) */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10, justifyContent: 'space-between' }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 8 }}>
            {signals.map((sig) => (
              <div
                key={sig.label}
                style={{
                  padding: '10px 11px',
                  borderRadius: 11,
                  background: 'var(--surface-solid)',
                  border: `1.5px solid ${sig.active ? sig.color : 'var(--border)'}`,
                  boxShadow: sig.active ? `0 0 0 2px color-mix(in srgb, ${sig.color} 20%, transparent)` : 'var(--shadow-sm)',
                  transition: 'border-color 250ms ease, box-shadow 250ms ease',
                }}
              >
                <div style={{ fontSize: '0.82rem', fontWeight: 800, color: sig.color }}>{sig.label}</div>
                <div style={{ fontSize: '0.70rem', color: 'var(--muted)', marginTop: 2 }}>{sig.sub}</div>
              </div>
            ))}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, flex: 1, justifyContent: 'center' }}>
            {takeaways.map((line, i) => (
              <div
                key={line}
                style={{
                  padding: '11px 14px',
                  borderRadius: 12,
                  background: 'var(--surface-solid)',
                  border: '1px solid var(--border)',
                  borderLeft: `4px solid ${i === 2 ? 'var(--ok)' : 'var(--bad)'}`,
                  fontSize: '0.86rem',
                  fontWeight: 700,
                  color: 'var(--text)',
                }}
              >
                {line}
              </div>
            ))}
          </div>
        </div>
      </div>

      <SourceTagBar
        tags={[
          { label: 'AgriVyaan Multi-Signal Design', url: 'https://www.fasal.co/fasal-story' },
        ]}
        note="Groups of crops + environment reveal field-level risk."
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main Slide 5 Component (5.1 – 5.6)
// ---------------------------------------------------------------------------
const SUB_STEPS = [
  { id: '5.1', title: 'Calling an expert' },
  { id: '5.2', title: 'Mobile apps' },
  { id: '5.3', title: 'Ground sensors' },
  { id: '5.4', title: 'Aerial monitoring & spraying' },
  { id: '5.5', title: '8 Key Problems We Found' },
  { id: '5.6', title: 'Why multiple signals matter' },
];

export default function Slide060ExistingSystems({ active, step, reducedMotion, t }: SlideProps) {
  const [localStep, setLocalStep] = useState<number>(step);

  useEffect(() => {
    setLocalStep(Math.max(0, Math.min(SUB_STEPS.length - 1, step)));
  }, [step]);

  const current = SUB_STEPS[localStep] || SUB_STEPS[0];

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%' }}>
      {/* Header + 5.1–5.5 Sub-navigation */}
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <span className="pres-pill">
            {t(`Slide 5 · ${current.id} — Existing Approaches & Gaps`, `स्लाइड 5 · ${current.id} — मौजूदा प्रणाली और सीमाएं`)}
          </span>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5 }} role="tablist" aria-label="Slide 5 sub-sections">
            {SUB_STEPS.map((s, idx) => {
              const isCur = idx === localStep;
              return (
                <button
                  key={s.id}
                  type="button"
                  role="tab"
                  aria-selected={isCur}
                  onClick={() => setLocalStep(idx)}
                  style={{
                    fontSize: '0.70rem',
                    fontWeight: 700,
                    padding: '4px 9px',
                    borderRadius: 999,
                    cursor: 'pointer',
                    border: `1px solid ${isCur ? 'var(--accent)' : 'var(--border)'}`,
                    background: isCur ? 'var(--accent)' : 'rgba(255,255,255,0.04)',
                    color: isCur ? 'var(--accent-contrast)' : 'var(--muted)',
                  }}
                >
                  {s.id}
                </button>
              );
            })}
          </div>
        </div>

        <AnimatedHeadline
          text={current.title}
          highlightWord={localStep === 4 ? 'Problems' : undefined}
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
        />
      </div>

      {/* Content */}
      <style>{`
        @keyframes slide5FadeUp {
          from { opacity: 0; transform: translateY(8px); }
          to { opacity: 1; transform: translateY(0); }
        }
        .slide5-stage-enter {
          animation: slide5FadeUp 400ms cubic-bezier(0.22, 1, 0.36, 1) both;
        }
      `}</style>
      <div
        key={localStep}
        className={reducedMotion ? undefined : 'slide5-stage-enter'}
        style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', margin: '8px 0' }}
      >
        {localStep === 0 && <Step51ExpertAdvice />}
        {localStep === 1 && <Step52MobileApps />}
        {localStep === 2 && <Step53GroundSensors />}
        {localStep === 3 && <Step54AerialSolutions />}
        {localStep === 4 && <Step55RemainingProblem active={active} reducedMotion={reducedMotion} />}
        {localStep === 5 && <Step56MultiSignal active={active} reducedMotion={reducedMotion} />}
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Slide 5 (5.1–5.5): Public product documentation & government portals; existing gaps framed for smallholder usability."
      />
    </div>
  );
}
