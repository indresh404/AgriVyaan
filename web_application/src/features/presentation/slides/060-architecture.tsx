import { ArchitectureDiagram } from '../components/ArchitectureDiagram';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'System Architecture',
    title: 'Offline-capable core with online additions',
    sub: 'Photo analysis, change tracking, and the self-contained report run locally; weather and Sarvam voice/OCR enrich the run when online.',
  },
  hi: {
    pill: 'सिस्टम आर्किटेक्चर',
    title: 'ऑफ़लाइन-सक्षम कोर और ऑनलाइन सेवाएं',
    sub: 'फोटो विश्लेषण और रिपोर्ट स्थानीय स्तर पर चलते हैं; इंटरनेट होने पर मौसम और आवाज़ सेवाएं जुड़ती हैं।',
  },
};

export const meta: SlideMeta = {
  title: 'System architecture',
  steps: 2,
  adSeconds: 12,
  ad: 'short',
  notes: 'Toggle between Offline path and Online additions. Hover any node to show its role.',
};

export default function SlideArchitecture({ active, lang, reducedMotion }: SlideProps) {
  const c = copy[lang];
  return (
    <div className="flex flex-col h-full justify-between gap-4">
      <div>
        <span className="pres-pill info mb-1.5">{c.pill}</span>
        <h2 className="m-0 font-bold text-white" style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h2)' }}>
          {c.title}
        </h2>
        <p className="text-sm text-[var(--pres-text-muted)] m-0 mt-1 max-w-3xl">{c.sub}</p>
      </div>

      <div className="flex-1 flex flex-col justify-center">
        <ArchitectureDiagram active={active} reducedMotion={reducedMotion} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
        <div className="pres-glass p-3">
          <strong className="text-[var(--pres-accent)]">1. Capture (Optix)</strong>
          <p className="text-[var(--pres-text-muted)] m-0 mt-1">Whole-crop RGB image + targeted close-ups + KML boundary.</p>
        </div>
        <div className="pres-glass p-3">
          <strong className="text-[var(--pres-accent-warm)]">2. Local Engine</strong>
          <p className="text-[var(--pres-text-muted)] m-0 mt-1">ExG/HSV cells, weak-area ranking, spot candidates, and 180-day memory.</p>
        </div>
        <div className="pres-glass p-3">
          <strong className="text-[var(--pres-info)]">3. Online Additions</strong>
          <p className="text-[var(--pres-text-muted)] m-0 mt-1">Open-Meteo ET0 &amp; blight-weather hours, Sarvam OCR &amp; voice summary.</p>
        </div>
      </div>

      <SourceFooter extraNote="AgriVyaan engine & web architecture" />
    </div>
  );
}
