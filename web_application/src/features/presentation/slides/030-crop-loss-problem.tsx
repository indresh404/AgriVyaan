import { useEffect, useState } from 'react';
import { ExternalLink, HelpCircle } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Crop Loss & Farmer Challenge',
  steps: 5,
  adSeconds: 16,
  ad: 'full',
  sources: ['fao_global_loss', 'nso_2019_income'],
  notes:
    'Slide 3 (3.1–3.5): 10–30% annual crop loss (Lok Sabha Q2928, 2018), ₹10,218 monthly household income & ₹2,000 shock comparison (MoSPI NSS 587, 2018–19), 88.5% pesticide overdose in surveyed eastern UP & Bihar growers (ICAR 2017), leading to the field survey question.',
};

interface SourceTag {
  label: string;
  url: string;
  year?: string;
}

function SourceTagBar({ tags, note }: { tags: SourceTag[]; note?: string }) {
  return (
    <div
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 6,
        marginTop: 8,
        paddingTop: 8,
        borderTop: '1px solid var(--border)',
      }}
    >
      <span style={{ fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--subtle)' }}>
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
            fontSize: '0.69rem',
            fontWeight: 600,
            padding: '2px 8px',
            borderRadius: 999,
            background: 'rgba(108, 212, 130, 0.10)',
            border: '1px solid var(--border)',
            color: 'var(--accent)',
            textDecoration: 'none',
          }}
        >
          <span>{tag.label}{tag.year ? ` (${tag.year})` : ''}</span>
          <ExternalLink size={10} />
        </a>
      ))}
      {note && (
        <span style={{ fontSize: '0.68rem', color: 'var(--subtle)', marginLeft: 'auto' }}>
          {note}
        </span>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// 3.1 Crop Loss Pie Chart (100 kg potential harvest: 10–30% loss range)
// ---------------------------------------------------------------------------
function CropLossPieStep({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [lossPct, setLossPct] = useState<number>(20);
  const [reveal, setReveal] = useState<number>(reducedMotion ? 1 : 0);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setReveal(1);
      return;
    }
    setReveal(0);
    const id = requestAnimationFrame(() => setReveal(1));
    return () => cancelAnimationFrame(id);
  }, [active, reducedMotion]);

  const harvestPct = 100 - lossPct;
  const R = 74;
  const C = 2 * Math.PI * R;
  const harvestLen = (harvestPct / 100) * C * reveal;
  const lossLen = (lossPct / 100) * C * reveal;
  const lossOffset = -(harvestPct / 100) * C;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%' }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.15fr) minmax(0, 1fr)', gap: 14, flex: 1 }}>
        {/* Left: Animated Pie Chart */}
        <div className="pres-glass" style={{ padding: 18, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
            <div>
              <div style={{ fontSize: '0.96rem', fontWeight: 700 }}>100 kg Potential Harvest</div>
              <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
                Illustrative annual loss range: <b style={{ color: 'var(--bad)' }}>10–30%</b> (not a fixed average)
              </div>
            </div>
            <EvidenceBadge kind="sourced" />
          </div>

          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 24, margin: '8px 0' }}>
            <svg width="210" height="210" viewBox="0 0 200 200" role="img" aria-label={`Pie chart of 100 kg potential harvest: ${harvestPct} kg harvested vs ${lossPct} kg lost (illustrative 10 to 30 percent range).`}>
              <g transform="rotate(-90 100 100)">
                <circle
                  cx="100"
                  cy="100"
                  r={R}
                  fill="none"
                  stroke="var(--ok)"
                  strokeWidth="36"
                  strokeDasharray={`${harvestLen} ${C}`}
                  style={{ transition: reducedMotion ? 'none' : 'stroke-dasharray 700ms cubic-bezier(0.22, 1, 0.36, 1)' }}
                />
                <circle
                  cx="100"
                  cy="100"
                  r={R}
                  fill="none"
                  stroke="var(--bad)"
                  strokeWidth="36"
                  strokeDasharray={`${lossLen} ${C}`}
                  strokeDashoffset={lossOffset}
                  style={{ transition: reducedMotion ? 'none' : 'stroke-dasharray 700ms cubic-bezier(0.22, 1, 0.36, 1), stroke-dashoffset 700ms ease' }}
                />
              </g>
              <text x="100" y="94" textAnchor="middle" fontSize="24" fontWeight="800" fill="var(--bad)" className="tabular-nums">
                {lossPct} kg
              </text>
              <text x="100" y="114" textAnchor="middle" fontSize="11" fontWeight="600" fill="var(--muted)">
                lost / 100 kg
              </text>
            </svg>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div>
                <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--ok)', textTransform: 'uppercase' }}>Harvested</div>
                <div className="tabular-nums" style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--ok)' }}>
                  {harvestPct} kg
                </div>
              </div>
              <div>
                <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--bad)', textTransform: 'uppercase' }}>Illustrative Loss</div>
                <div className="tabular-nums" style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--bad)' }}>
                  {lossPct} kg
                </div>
              </div>
            </div>
          </div>

          {/* Interactive 10-30% Range Slider */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <span style={{ fontSize: '0.74rem', fontWeight: 700, color: 'var(--muted)' }}>Range: 10%</span>
            <input
              type="range"
              min={10}
              max={30}
              step={5}
              value={lossPct}
              onChange={(e) => setLossPct(Number(e.target.value))}
              aria-label="Adjust illustrative crop loss percentage between 10 and 30 percent"
              style={{ flex: 1, accentColor: 'var(--bad)' }}
            />
            <span style={{ fontSize: '0.74rem', fontWeight: 700, color: 'var(--bad)' }}>30%</span>
          </div>
        </div>

        {/* Right: Ministry Estimate Key Facts */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="pres-glass" style={{ padding: 18, borderColor: 'rgba(240, 109, 91, 0.45)', background: 'rgba(240, 109, 91, 0.08)', flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
            <div style={{ fontSize: '0.74rem', fontWeight: 700, color: 'var(--bad)', textTransform: 'uppercase' }}>
              Weeds, Pests &amp; Diseases (2018 Estimate)
            </div>
            <div className="tabular-nums" style={{ fontSize: '2.6rem', fontWeight: 800, color: 'var(--bad)', margin: '6px 0' }}>
              10% – 30%
            </div>
            <div style={{ fontSize: '0.84rem', color: 'var(--text)' }}>
              Estimated annual crop loss reported by India&apos;s Ministry of Agriculture &amp; Farmers Welfare.
            </div>
          </div>

          <div className="pres-glass" style={{ padding: 16 }}>
            <div style={{ fontSize: '0.80rem', fontWeight: 700, color: 'var(--accent)', marginBottom: 4 }}>Why Losses Vary</div>
            <div style={{ fontSize: '0.80rem', color: 'var(--muted)' }}>
              Varies with <b>weather</b>, <b>crop variety</b>, and <b>farming practices</b> — 30% is the upper bound, not a national average.
            </div>
          </div>
        </div>
      </div>

      <SourceTagBar
        tags={[
          { label: 'Lok Sabha Unstarred Q. No. 2928 (13 Mar 2018)', url: 'https://sansad.in/getFile/loksabhaquestions/annex/14/AU2928.pdf?source=pqals', year: '2018' },
        ]}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// 3.2 What That Loss Feels Like (Income Shock Comparison)
// ---------------------------------------------------------------------------
function LossFeelsLikeStep({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [fill, setFill] = useState(reducedMotion ? 1 : 0);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setFill(1);
      return;
    }
    setFill(0);
    const id = requestAnimationFrame(() => setFill(1));
    return () => cancelAnimationFrame(id);
  }, [active, reducedMotion]);

  const cards = [
    {
      title: 'Salary Example (Hypothetical)',
      income: '₹1,00,000',
      loss: '₹20,000',
      share: 20.0,
      note: 'Unexpected ₹20,000 loss on ₹1 lakh/month',
    },
    {
      title: 'Agricultural Household Example',
      income: '₹10,218',
      loss: '₹2,000',
      share: 19.6,
      note: 'Hypothetical ₹2,000 crop loss vs NSO 2018–19 monthly income',
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, height: '100%', justifyContent: 'space-between' }}>
      <div className="pres-glass" style={{ padding: '14px 18px', borderLeft: '4px solid var(--bad)' }}>
        <p style={{ fontSize: '0.96rem', margin: 0, color: 'var(--text)' }}>
          Losing <b>₹2,000</b> on a <b>₹10,218</b> monthly household income hits just as hard as losing <b>₹20,000</b> on a <b>₹1,00,000</b> salary (~20%).
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 16, flex: 1 }}>
        {cards.map((c, idx) => (
          <div
            key={c.title}
            className="pres-glass"
            style={{
              padding: 20,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              borderColor: idx === 1 ? 'rgba(240, 109, 91, 0.5)' : 'var(--border)',
              background: idx === 1 ? 'rgba(240, 109, 91, 0.08)' : undefined,
            }}
          >
            <div>
              <div style={{ fontSize: '0.80rem', fontWeight: 700, color: idx === 1 ? 'var(--bad)' : 'var(--muted)', textTransform: 'uppercase' }}>
                {c.title}
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginTop: 10 }}>
                <div>
                  <div style={{ fontSize: '0.72rem', color: 'var(--subtle)' }}>Monthly Income</div>
                  <div className="tabular-nums" style={{ fontSize: '1.8rem', fontWeight: 800, color: 'var(--ok)' }}>{c.income}</div>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ fontSize: '0.72rem', color: 'var(--subtle)' }}>Loss</div>
                  <div className="tabular-nums" style={{ fontSize: '1.8rem', fontWeight: 800, color: 'var(--bad)' }}>{c.loss}</div>
                </div>
              </div>
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.78rem', fontWeight: 700, marginBottom: 6 }}>
                <span>Share of monthly income lost</span>
                <span className="tabular-nums" style={{ color: 'var(--bad)' }}>{c.share.toFixed(1)}%</span>
              </div>
              <div style={{ height: 22, borderRadius: 999, background: 'rgba(108, 212, 130, 0.22)', overflow: 'hidden', border: '1px solid var(--border)', display: 'flex' }}>
                <div
                  style={{
                    width: `${fill * c.share}%`,
                    height: '100%',
                    background: 'var(--bad)',
                    transition: reducedMotion ? 'none' : `width 950ms cubic-bezier(0.22, 1, 0.36, 1) ${idx * 150}ms`,
                  }}
                />
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--subtle)', marginTop: 8 }}>{c.note}</div>
            </div>
          </div>
        ))}
      </div>

      <SourceTagBar
        tags={[
          { label: 'MoSPI NSS Report No. 587, Table 6', url: 'https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=1753856&lang=2&reg=48', year: '2018–19' },
        ]}
        note="₹2,000 loss is hypothetical; compares against 1 month's household income, not total harvest value."
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// 3.3 How Much Agricultural Households Earn (NSO 2018–19)
// ---------------------------------------------------------------------------
const INCOME_SOURCES = [
  { label: 'Wages and salaries', amount: 4063, color: 'var(--accent-cool)' },
  { label: 'Crop production (net of paid-out expenses)', amount: 3798, color: 'var(--ok)', highlight: true },
  { label: 'Animal farming', amount: 1582, color: 'var(--warn)' },
  { label: 'Non-farm business', amount: 641, color: 'var(--earth)' },
  { label: 'Leasing out land', amount: 134, color: 'rgba(148, 163, 184, 0.6)' },
];

function HouseholdIncomeStep({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [fill, setFill] = useState(reducedMotion ? 1 : 0);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setFill(1);
      return;
    }
    setFill(0);
    const id = requestAnimationFrame(() => setFill(1));
    return () => cancelAnimationFrame(id);
  }, [active, reducedMotion]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%' }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.5fr) minmax(0, 0.85fr)', gap: 14, flex: 1 }}>
        <div className="pres-glass" style={{ padding: 16, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div style={{ fontSize: '0.94rem', fontWeight: 700 }}>Monthly Income by Source (Rural Agricultural Household)</div>
            <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
              NSO Survey 2018–19 · Whole household average (not individual salary)
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 11, margin: '8px 0' }}>
            {INCOME_SOURCES.map((row, idx) => {
              const pct = (row.amount / 10218) * 100;
              return (
                <div key={row.label}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.80rem', marginBottom: 4 }}>
                    <span style={{ fontWeight: row.highlight ? 700 : 600, color: row.highlight ? 'var(--ok)' : 'var(--text)' }}>
                      {row.label}
                    </span>
                    <span className="tabular-nums" style={{ fontWeight: 700, color: row.color }}>
                      ₹{row.amount.toLocaleString('en-IN')} ({pct.toFixed(1)}%)
                    </span>
                  </div>
                  <div style={{ height: 16, borderRadius: 999, background: 'rgba(255,255,255,0.06)', overflow: 'hidden', border: '1px solid var(--border)' }}>
                    <div
                      style={{
                        height: '100%',
                        width: `${fill * (row.amount / 4063) * 100}%`,
                        background: row.color,
                        borderRadius: 999,
                        transition: reducedMotion ? 'none' : `width 850ms cubic-bezier(0.22, 1, 0.36, 1) ${idx * 90}ms`,
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="pres-glass" style={{ padding: 18, borderColor: 'rgba(108, 212, 130, 0.45)', background: 'rgba(108, 212, 130, 0.08)', flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.74rem', fontWeight: 700, color: 'var(--ok)', textTransform: 'uppercase' }}>Total Monthly Income</span>
              <EvidenceBadge kind="sourced" />
            </div>
            <div className="tabular-nums" style={{ fontSize: '2.4rem', fontWeight: 800, color: 'var(--ok)', margin: '6px 0' }}>
              ₹<CountUp value={10218} decimals={0} active={active} reducedMotion={reducedMotion} />
            </div>
            <div style={{ fontSize: '0.76rem', color: 'var(--muted)' }}>
              2018–19 NSO survey · per rural agricultural household
            </div>
          </div>

          <div className="pres-glass" style={{ padding: 16, borderColor: 'rgba(240, 179, 66, 0.45)', background: 'rgba(240, 179, 66, 0.07)' }}>
            <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--warn)', textTransform: 'uppercase' }}>Crop Production Share</div>
            <div className="tabular-nums" style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--warn)' }}>
              ₹3,798 / mo
            </div>
            <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
              Net of paid-out expenses (37.2% of total)
            </div>
          </div>
        </div>
      </div>

      <SourceTagBar
        tags={[
          { label: 'MoSPI, NSS Report No. 587, Table 6', url: 'https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=1753856&lang=2&reg=48', year: '2018–19' },
        ]}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// 3.4 Challenge of Spotting Damage & Deciding When to Spray
// ---------------------------------------------------------------------------
function SprayChallengeStep({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [fill, setFill] = useState(reducedMotion ? 1 : 0);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setFill(1);
      return;
    }
    setFill(0);
    const id = requestAnimationFrame(() => setFill(1));
    return () => cancelAnimationFrame(id);
  }, [active, reducedMotion]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, height: '100%' }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 16, flex: 1 }}>
        {/* Left: Field Walking Scale */}
        <div className="pres-glass" style={{ padding: 20, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', borderColor: 'rgba(108, 212, 130, 0.4)' }}>
          <div>
            <div style={{ fontSize: '0.76rem', fontWeight: 700, color: 'var(--ok)', textTransform: 'uppercase' }}>Field Inspection Scale</div>
            <div className="tabular-nums" style={{ fontSize: '2.2rem', fontWeight: 800, color: 'var(--text)', margin: '6px 0' }}>
              1 ha ≈ 1.4 Football Pitches
            </div>
            <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>
              10,000 m² (105 × 68 m pitch) to walk, inspect, and judge spread manually.
            </div>
          </div>

          <div style={{ display: 'grid', gap: 8, marginTop: 10 }}>
            <div style={{ padding: '10px 12px', borderRadius: 10, background: 'rgba(108, 212, 130, 0.10)', border: '1px solid var(--border)', fontSize: '0.82rem' }}>
              1. Find affected patches across the field
            </div>
            <div style={{ padding: '10px 12px', borderRadius: 10, background: 'rgba(240, 179, 66, 0.10)', border: '1px solid var(--border)', fontSize: '0.82rem' }}>
              2. Judge how far damage has spread
            </div>
            <div style={{ padding: '10px 12px', borderRadius: 10, background: 'rgba(240, 109, 91, 0.10)', border: '1px solid var(--border)', fontSize: '0.82rem' }}>
              3. Decide if Economic Threshold Level (ETL) is crossed
            </div>
          </div>
        </div>

        {/* Right: ICAR 2017 Study */}
        <div className="pres-glass" style={{ padding: 20, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', borderColor: 'rgba(240, 109, 91, 0.5)', background: 'rgba(240, 109, 91, 0.08)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.76rem', fontWeight: 700, color: 'var(--bad)', textTransform: 'uppercase' }}>
              ICAR 2017 Study (200 Growers, E. UP &amp; Bihar)
            </span>
            <EvidenceBadge kind="sourced" />
          </div>

          <div>
            <div className="tabular-nums" style={{ fontSize: '3.1rem', fontWeight: 800, color: 'var(--bad)', lineHeight: 1.05 }}>
              <CountUp value={88.5} decimals={1} suffix="%" active={active} reducedMotion={reducedMotion} />
            </div>
            <div style={{ fontSize: '0.92rem', fontWeight: 600, color: 'var(--text)', marginTop: 6 }}>
              reported applying pesticide overdoses
            </div>
          </div>

          <div>
            <div style={{ height: 20, borderRadius: 999, background: 'rgba(255,255,255,0.08)', overflow: 'hidden', border: '1px solid var(--border)' }}>
              <div
                style={{
                  width: `${fill * 88.5}%`,
                  height: '100%',
                  background: 'var(--bad)',
                  transition: reducedMotion ? 'none' : 'width 1000ms cubic-bezier(0.22, 1, 0.36, 1)',
                }}
              />
            </div>
            <div style={{ fontSize: '0.76rem', color: 'var(--muted)', marginTop: 8 }}>
              Frequent spraying without checking the <b>Economic Threshold Level (ETL)</b>. Describes the 200 surveyed growers, not all Indian farmers.
            </div>
          </div>
        </div>
      </div>

      <SourceTagBar
        tags={[
          { label: 'ICAR – Scientific Plant Protection Study (200 Growers)', url: 'https://epubs.icar.org.in/index.php/IJAgS/article/view/76512', year: '2017' },
        ]}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main Slide 3 Component (3.1 – 3.5)
// ---------------------------------------------------------------------------
const SUB_STEPS = [
  { id: '3.1', title: 'Crop loss from weeds, pests and diseases' },
  { id: '3.2', title: 'What that loss feels like' },
  { id: '3.3', title: 'How much agricultural households earn' },
  { id: '3.4', title: 'The challenge of spotting damage & spraying' },
  { id: '3.5', title: 'The question that led to our field survey' },
];

export default function Slide030CropLossProblem({ active, step, reducedMotion, t }: SlideProps) {
  const [localStep, setLocalStep] = useState<number>(step);

  useEffect(() => {
    setLocalStep(Math.max(0, Math.min(SUB_STEPS.length - 1, step)));
  }, [step]);

  const current = SUB_STEPS[localStep] || SUB_STEPS[0];

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%' }}>
      {/* Header + 3.1–3.5 Sub-navigation */}
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <span className="pres-pill">
            {t(`Slide 3 · ${current.id} — The Problem`, `स्लाइड 3 · ${current.id} — मुख्य समस्या`)}
          </span>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5 }} role="tablist" aria-label="Slide 3 sub-sections">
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
          highlightWord={localStep === 0 ? 'loss' : localStep === 3 ? 'spraying' : undefined}
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 6 }}
        />
      </div>

      {/* Main Content */}
      <style>{`
        @keyframes slide3FadeUp {
          from { opacity: 0; transform: translateY(10px); }
          to { opacity: 1; transform: translateY(0); }
        }
        .slide3-stage-enter {
          animation: slide3FadeUp 420ms cubic-bezier(0.22, 1, 0.36, 1) both;
        }
      `}</style>
      <div
        key={localStep}
        className={reducedMotion ? undefined : 'slide3-stage-enter'}
        style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', margin: '10px 0' }}
      >
        {localStep === 0 && <CropLossPieStep active={active} reducedMotion={reducedMotion} />}
        {localStep === 1 && <LossFeelsLikeStep active={active} reducedMotion={reducedMotion} />}
        {localStep === 2 && <HouseholdIncomeStep active={active} reducedMotion={reducedMotion} />}
        {localStep === 3 && <SprayChallengeStep active={active} reducedMotion={reducedMotion} />}

        {localStep === 4 && (
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 18 }}>
            <div
              style={{
                padding: '32px 28px',
                borderRadius: 16,
                border: '1.5px solid rgba(108, 212, 130, 0.5)',
                background: 'var(--surface-solid)',
                boxShadow: 'var(--shadow-sm)',
                textAlign: 'center',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: 16,
              }}
            >
              <div
                style={{
                  width: 54,
                  height: 54,
                  borderRadius: '50%',
                  background: 'rgba(108, 212, 130, 0.16)',
                  border: '1.5px solid var(--ok)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: 'var(--ok)',
                }}
              >
                <HelpCircle size={28} />
              </div>

              <div style={{ fontSize: 'clamp(1.25rem, 2.3vw, 1.85rem)', fontWeight: 700, lineHeight: 1.35, maxWidth: 820, color: 'var(--text)' }}>
                “How do farmers know <span style={{ color: 'var(--bad)' }}>what</span> is damaging the crop,{' '}
                <span style={{ color: 'var(--warn)' }}>where</span> it has spread, and{' '}
                <span style={{ color: 'var(--ok)' }}>whether</span> they need to spray?”
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 12, width: '100%', maxWidth: 680, marginTop: 6 }}>
                <div style={{ padding: '10px 14px', borderRadius: 10, background: 'rgba(240, 109, 91, 0.12)', border: '1px solid rgba(240, 109, 91, 0.4)' }}>
                  <div style={{ fontWeight: 800, color: 'var(--bad)' }}>WHAT?</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Identify the cause</div>
                </div>
                <div style={{ padding: '10px 14px', borderRadius: 10, background: 'rgba(240, 179, 66, 0.12)', border: '1px solid rgba(240, 179, 66, 0.4)' }}>
                  <div style={{ fontWeight: 800, color: 'var(--warn)' }}>WHERE?</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Locate affected patches</div>
                </div>
                <div style={{ padding: '10px 14px', borderRadius: 10, background: 'rgba(108, 212, 130, 0.12)', border: '1px solid rgba(108, 212, 130, 0.4)' }}>
                  <div style={{ fontWeight: 800, color: 'var(--ok)' }}>WHETHER?</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Decide if spraying is needed</div>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Slide 3 (3.1–3.5): Lok Sabha Q2928 (2018), MoSPI NSS 587 (2018–19), ICAR (2017)."
      />
    </div>
  );
}
