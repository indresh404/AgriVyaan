import {
  ArrowRight,
  CloudRain,
  Crosshair,
  History,
  Languages,
  Microscope,
  ScanSearch,
  SprayCan,
  Wallet,
} from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Slide 7 — Impact',
  steps: 1,
  adSeconds: 16,
  ad: 'full',
  sources: [],
  notes:
    'Slide 7 — Impact mapping. Connect each key problem to the corresponding AgriVyaan capability. Describe these as designed capabilities and intended impact, not measured field-trial outcomes.',
};

const IMPACT_MAPPINGS = [
  {
    problem: 'Field coverage',
    challenge: 'Can’t check every plant daily.',
    solution: 'Scheduled drone scans and field mapping extend monitoring beyond manual spot checks.',
    Icon: ScanSearch,
    color: 'var(--bad)',
  },
  {
    problem: 'Targeted inspection',
    challenge: 'Don’t know where to walk first.',
    solution: 'AI-flagged zones and priority ranking show operators where to inspect first.',
    Icon: Crosshair,
    color: 'var(--warn)',
  },
  {
    problem: 'Disease verification',
    challenge: 'Photos alone can’t confirm disease.',
    solution: 'Human review checks AI alerts against close-up crop images before reporting.',
    Icon: Microscope,
    color: 'var(--bad)',
  },
  {
    problem: 'Unnecessary spraying',
    challenge: 'Whole field sprayed — healthy plants too.',
    solution: 'Zone-level findings help focus follow-up and treatment decisions where needed.',
    Icon: SprayCan,
    color: 'var(--warn)',
  },
  {
    problem: 'Environmental context',
    challenge: 'Soil moisture and weather also matter.',
    solution: 'Soil, weather and crop signals are combined to add context to field findings.',
    Icon: CloudRain,
    color: 'var(--accent-cool)',
  },
  {
    problem: 'Field history',
    challenge: 'No past records to compare.',
    solution: 'Saved scan history and reports help compare current and past field conditions.',
    Icon: History,
    color: 'var(--earth)',
  },
  {
    problem: 'Access to guidance',
    challenge: 'Guidance not local or offline.',
    solution: 'Local-language voice and offline-ready reports make advice easier to access.',
    Icon: Languages,
    color: 'var(--accent)',
  },
  {
    problem: 'Affordability',
    challenge: 'Drones and sensors cost too much.',
    solution: 'A shared, booking-based drone service avoids requiring each farmer to own one.',
    Icon: Wallet,
    color: 'var(--ok)',
  },
] as const;

export default function Slide140Impact({ active, reducedMotion, t }: SlideProps) {
  return (
    <div
      className="pres-stage-frame"
      style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 8 }}
    >
      <div>
        <span className="pres-pill">{t('Slide 7 — Impact', 'स्लाइड 7 — प्रभाव')}</span>
        <AnimatedHeadline
          text={t('From field problems to practical solutions', 'खेत की समस्याओं से व्यावहारिक समाधान तक')}
          highlightWord={t('solutions', 'समाधान')}
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 5 }}
        />
        <p style={{ margin: '2px 0 0', color: 'var(--muted)', fontSize: '0.82rem' }}>
          {t(
            'Each challenge connects to a specific AgriVyaan capability.',
            'हर चुनौती का संबंध AgriVyaan की एक खास सुविधा से है।',
          )}
        </p>
      </div>

      <div
        style={{
          flex: 1,
          minHeight: 0,
          display: 'grid',
          gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
          gap: '8px 26px',
        }}
      >
        {[0, 1].map((column) => (
          <section
            key={column}
            aria-label={t(column === 0 ? 'First four problem mappings' : 'Last four problem mappings')}
            style={{ display: 'flex', flexDirection: 'column', minWidth: 0 }}
          >
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'minmax(0, 0.9fr) 24px minmax(0, 1.1fr)',
                gap: 10,
                alignItems: 'center',
                padding: '0 10px 7px',
                borderBottom: '1px solid var(--border-strong)',
                color: 'var(--muted)',
                fontSize: '0.68rem',
                fontWeight: 800,
                letterSpacing: '0.07em',
              }}
            >
              <span>{t('FIELD CHALLENGE', 'खेत की चुनौती')}</span>
              <span aria-hidden="true" />
              <span>{t('AGRIVYAAN RESPONSE', 'AGRIVYAAN समाधान')}</span>
            </div>

            {IMPACT_MAPPINGS.slice(column * 4, column * 4 + 4).map(
              ({ problem, challenge, solution, Icon, color }, rowIndex) => {
                const index = column * 4 + rowIndex;
                return (
                  <article
                    key={problem}
                    style={{
                      flex: 1,
                      display: 'grid',
                      gridTemplateColumns: 'minmax(0, 0.9fr) 24px minmax(0, 1.1fr)',
                      gap: 10,
                      alignItems: 'center',
                      minWidth: 0,
                      padding: '9px 10px',
                      borderBottom: '1px solid var(--border)',
                      animation: reducedMotion ? 'none' : `slide7MapIn 380ms ease ${index * 45}ms both`,
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 9, minWidth: 0 }}>
                      <span
                        style={{
                          width: 28,
                          height: 28,
                          display: 'inline-flex',
                          flexShrink: 0,
                          alignItems: 'center',
                          justifyContent: 'center',
                          borderRadius: '50%',
                          background: `color-mix(in srgb, ${color} 15%, var(--surface-solid))`,
                          color,
                        }}
                      >
                        <Icon size={15} aria-hidden="true" />
                      </span>
                      <span style={{ minWidth: 0 }}>
                        <strong style={{ display: 'block', fontSize: '0.86rem', lineHeight: 1.2 }}>
                          {t(problem)}
                        </strong>
                        <span style={{ display: 'block', marginTop: 3, color: 'var(--text)', fontSize: '0.74rem', fontWeight: 600, lineHeight: 1.35 }}>
                          {t(challenge)}
                        </span>
                      </span>
                    </div>

                    <ArrowRight size={17} color="var(--ok)" aria-hidden="true" />

                    <p style={{ margin: 0, color: 'var(--text)', fontSize: '0.78rem', fontWeight: 700, lineHeight: 1.4 }}>
                      {t(solution)}
                    </p>
                  </article>
                );
              },
            )}
          </section>
        ))}
      </div>

      <SourceFooter extraNote="These are platform capabilities and intended benefits; measured impact requires field trials." />
      <style>{`
        @keyframes slide7MapIn {
          from { opacity: 0; transform: translateX(8px); }
          to { opacity: 1; transform: translateX(0); }
        }
      `}</style>
    </div>
  );
}
