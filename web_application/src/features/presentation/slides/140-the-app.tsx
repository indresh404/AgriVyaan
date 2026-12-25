import { AnimatedHeadline } from '../components/AnimatedText';
import { PhoneFrame } from '../components/PhoneFrame';
import { SourceFooter } from '../components/SourceFooter';
import featuresRaw from '../content/features.json';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'The Farmer App',
  steps: 8,
  adSeconds: 14,
  ad: 'full',
  sources: ['reading_level_target'],
  notes:
    'Walk-through of the Flutter farmer app. Status chips (implemented / in_progress / planned) match app/lib/screens/. Sarvam STT+TTS verified languages: hi-IN, en-IN, mr-IN, gu-IN, pa-IN, ta-IN, kn-IN, te-IN, ml-IN, bn-IN. Real screenshots are not yet in assets.manifest.json.',
};

const FEATURES = featuresRaw.features as {
  id: string;
  title: string;
  status: 'implemented' | 'in_progress' | 'planned';
  summary: string;
  screenshotKey: string;
}[];

const VOICE_STATES: ('listening' | 'thinking' | 'speaking')[] = ['listening', 'thinking', 'speaking'];

export default function Slide140TheApp({ active, step, reducedMotion, t }: SlideProps) {
  const activeIdx = Math.min(step, FEATURES.length - 1);
  const current = FEATURES[activeIdx];
  const voiceState = VOICE_STATES[activeIdx % VOICE_STATES.length];

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Farmer App (Flutter)', 'किसान ऐप (फ़्लटर)')}</span>
        <AnimatedHeadline
          text={t('Voice-first app built for low literacy', 'कम साक्षरता के लिए वॉइस-प्रथम ऐप')}
          highlightWord="Voice-first"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.15fr) minmax(0, 0.9fr)', gap: 16, margin: '10px 0', alignItems: 'center' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))', gap: 8 }}>
          {FEATURES.map((f, idx) => {
            const isSel = idx === activeIdx;
            return (
              <div
                key={f.id}
                className="pres-glass"
                style={{
                  padding: '9px 11px',
                  borderColor: isSel ? 'var(--accent)' : 'var(--border)',
                  opacity: isSel ? 1 : 0.65,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                  <strong style={{ fontSize: '0.82rem' }}>{f.title}</strong>
                  <span style={{ fontSize: '0.66rem', color: f.status === 'implemented' ? 'var(--ok)' : 'var(--warn)', fontWeight: 700 }}>
                    {f.status.replace('_', ' ')}
                  </span>
                </div>
                {isSel && (
                  <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: 4 }}>{f.summary}</div>
                )}
              </div>
            );
          })}

          <div className="pres-glass" style={{ gridColumn: '1 / -1', padding: '8px 12px', fontSize: '0.74rem', color: 'var(--muted)' }}>
            <strong>Sarvam STT & TTS verified ({featuresRaw.sarvam_verified_languages.length} languages):</strong>{' '}
            {featuresRaw.sarvam_verified_languages.map((l) => l.label).join(' · ')}
          </div>
        </div>

        <PhoneFrame
          title={current.title}
          status={current.status}
          summary={current.summary}
          voiceState={voiceState}
          active={active}
          reducedMotion={reducedMotion}
        />
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Status verified from app/lib/screens & README. Screenshots pending in assets.manifest.json."
      />
    </div>
  );
}
