import { useEffect, useState } from 'react';
import { BeforeAfter } from '../components/BeforeAfter';
import { AnimatedBarChart } from '../components/Charts/AnimatedCharts';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'Working Methodology',
    title: 'Real survey pipeline: Hardware → Stage 1 → Stage 2 → Fusion',
  },
  hi: {
    pill: 'कार्यप्रणाली',
    title: 'वास्तविक सर्वेक्षण प्रक्रिया: हार्डवेयर → चरण 1 → चरण 2 → फ्यूजन',
  },
};

export const meta: SlideMeta = {
  title: 'Working methodology',
  steps: 3,
  adSeconds: 16,
  ad: 'short',
  notes: 'Uses real exported survey images from engine/outputs. Switch tabs between Hardware, Stage 1, and Stage 2.',
};

interface SurveyManifest {
  stage1?: {
    green_pct?: number;
    poor_area_count?: number;
    poor_area_total_m2?: number;
    classes?: { green_pct?: number; yellow_pct?: number; brown_pct?: number; soil_pct?: number };
  };
  stage2?: { closeup_count?: number; closeups_with_spots?: number; total_spots?: number };
}

export default function SlideMethodology({ active, step, mode, lang, reducedMotion }: SlideProps) {
  const c = copy[lang];
  const [tab, setTab] = useState<'hw' | 's1' | 's2'>('s1');
  const [manifest, setManifest] = useState<SurveyManifest | null>(null);

  useEffect(() => {
    fetch('/presentation/data/survey_manifest.json')
      .then((r) => r.json())
      .then((d: SurveyManifest) => setManifest(d))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (mode === 'ad') {
      if (step === 0) setTab('hw');
      else if (step === 1) setTab('s1');
      else setTab('s2');
    }
  }, [mode, step]);

  const cls = manifest?.stage1?.classes;

  return (
    <div className="flex flex-col h-full justify-between gap-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <span className="pres-pill mb-1.5">{c.pill}</span>
          <h2 className="m-0 font-bold text-white" style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h2)' }}>
            {c.title}
          </h2>
        </div>
        <div className="flex gap-1.5">
          {([['hw', '1. Hardware'], ['s1', '2. Stage 1 (Whole crop)'], ['s2', '3. Stage 2 & Fusion']] as const).map(([id, lbl]) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`px-3 py-1 rounded-full text-xs font-semibold border ${
                tab === id ? 'bg-[var(--pres-accent)] text-[#08120c] border-transparent' : 'border-[var(--pres-border)] text-[var(--pres-text-muted)]'
              }`}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 grid grid-cols-1 md:grid-cols-12 gap-4 items-center">
        {tab === 'hw' && (
          <>
            <div className="md:col-span-6 pres-glass p-5 flex flex-col gap-3">
              <h3 className="text-lg font-bold text-white m-0">Field Capture Rig</h3>
              <ul className="text-sm text-[var(--pres-text-muted)] space-y-2 m-0 pl-4">
                <li><strong className="text-white">Airframe:</strong> F450 quadcopter + Pixhawk flight controller.</li>
                <li><strong className="text-white">Sensor:</strong> Standard RGB smartphone camera (Optix) — no costly multispectral rig required for Stage 1.</li>
                <li><strong className="text-white">Boundary:</strong> KML polygon + local metre frame for repeatable zone mapping.</li>
              </ul>
            </div>
            <div className="md:col-span-6 h-[280px] md:h-[360px] pres-glass p-2 overflow-hidden">
              <img src="/presentation/survey/full_crop.webp" alt="Full crop survey photo" className="w-full h-full object-contain bg-[#0c140e] rounded-lg" />
            </div>
          </>
        )}

        {tab === 's1' && (
          <>
            <div className="md:col-span-7 h-[280px] md:h-[360px]">
              <BeforeAfter
                beforeSrc="/presentation/survey/stage1_original.webp"
                afterSrc="/presentation/survey/stage1_exg_heat.webp"
                beforeLabel="Original ortho"
                afterLabel="ExG heat map"
                alt="Stage 1 survey comparison"
              />
            </div>
            <div className="md:col-span-5 flex flex-col gap-3">
              <AnimatedBarChart
                title="Measured HSV cover classes (this survey)"
                xLabel="Share of valid crop pixels (%)"
                evidence="Sourced"
                sourceNote="Engine Stage 1 manifest"
                active={active}
                reducedMotion={reducedMotion}
                maxVal={100}
                data={[
                  { label: 'Green cover', value: Number(cls?.green_pct ?? manifest?.stage1?.green_pct ?? 0), unit: '%', color: '#74d987' },
                  { label: 'Yellow / chlorotic', value: Number(cls?.yellow_pct ?? 0), unit: '%', color: '#f2b84b' },
                  { label: 'Brown / dry', value: Number(cls?.brown_pct ?? 0), unit: '%', color: '#c88a4b' },
                  { label: 'Soil / bare', value: Number(cls?.soil_pct ?? 0), unit: '%', color: '#7e6a54' },
                ]}
              />
              <div className="pres-glass p-3 text-xs text-[var(--pres-text-muted)]">
                Weak areas flagged: <strong className="text-white">{manifest?.stage1?.poor_area_count ?? '—'}</strong> ({manifest?.stage1?.poor_area_total_m2 ?? '—'} m²)
              </div>
            </div>
          </>
        )}

        {tab === 's2' && (
          <>
            <div className="md:col-span-7 grid grid-cols-3 gap-2.5">
              {[1, 2, 3].map((i) => (
                <div key={i} className="pres-glass p-2 flex flex-col gap-1.5">
                  <img
                    src={`/presentation/survey/stage2_closeup_${i}_spot_candidates.webp`}
                    alt={`Close-up ${i} spot candidates`}
                    className="w-full h-44 md:h-52 object-contain bg-[#0c140e] rounded-lg"
                  />
                  <span className="text-[11px] text-[var(--pres-text-muted)] text-center">Close-up {i}</span>
                </div>
              ))}
            </div>
            <div className="md:col-span-5 pres-glass p-4 flex flex-col gap-2.5">
              <span className="pres-pill warm w-fit">Possible pattern, not validated on this survey</span>
              <h3 className="text-base font-bold text-white m-0">Stage 2 + Fusion</h3>
              <p className="text-xs text-[var(--pres-text-muted)] m-0">
                Close-ups inspected: <strong>{manifest?.stage2?.closeup_count ?? 3}</strong> · With spot candidates:{' '}
                <strong>{manifest?.stage2?.closeups_with_spots ?? '—'}</strong> · Total spots:{' '}
                <strong>{manifest?.stage2?.total_spots ?? '—'}</strong>.
              </p>
              <p className="text-xs text-[var(--pres-text-muted)] m-0">
                Fusion combines aerial anomaly + change + weather risk + growth stage + 180-day memory into a ranked walk-through list.
              </p>
            </div>
          </>
        )}
      </div>

      <SourceFooter extraNote="Real survey imagery (EXIF stripped)" />
    </div>
  );
}
