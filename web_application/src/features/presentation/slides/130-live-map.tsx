import { AnimatedHeadline } from '../components/AnimatedText';
import { LiveMap } from '../components/LiveMap';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Live Crop Walk-Through Map',
  steps: 1,
  adSeconds: 14,
  ad: 'full',
  needs3D: true,
  sources: ['census_2015_avg_holding'],
  notes:
    'The map starts clean with no highlights. Move your pointer (or arrow keys) to act as the person walking the crop; the floating phone UI guides you to the nearest target from guide.json.',
};

export default function Slide130LiveMap({ active, mode, reducedMotion, t }: SlideProps) {
  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Guided Field Walk-Through', 'लाइव खेत वॉक-थ्रू')}</span>
        <AnimatedHeadline
          text={t('Follow the arrow to check each spot', 'हर स्थान की जाँच के लिए तीर का पालन करें')}
          highlightWord="arrow"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 6 }}
        />
      </div>

      <div style={{ flex: 1, minHeight: 0, margin: '8px 0' }}>
        <LiveMap active={active} mode={mode} reducedMotion={reducedMotion} />
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="3D plants are illustrations scaled from measured green cover. Clicks are on-screen task ticks only."
      />
    </div>
  );
}
