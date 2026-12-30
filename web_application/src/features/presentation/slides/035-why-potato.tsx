import { useEffect, useRef, useState } from 'react';
import { motion } from 'motion/react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { ExternalLink, MapPin, RotateCcw, SprayCan } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Why We Chose Potato & Field Survey',
  steps: 2,
  adSeconds: 18,
  ad: 'full',
  sources: ['potato_production_india', 'potato_area_india', 'blight_loss_range'],
  notes:
    'Slide 4 (4.1–4.2): UP, WB & Bihar produce ~71% of India’s potatoes (2024–25, 3rd Adv. Est.). Shows 9 common potato diseases in a 3×3 grid highlighting Early & Late Blight, real Leaflet satellite zoom to 25.951682, 82.183633, auto-cycling survey photos, and 7 farmer interview findings.',
};

const FIELD_LAT = 25.951682;
const FIELD_LON = 82.183633;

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
        marginTop: 4,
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
          <span>{tag.label}{tag.year ? ` (${tag.year})` : ''}</span>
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

// ---------------------------------------------------------------------------
// Real Leaflet Satellite Map with Smooth 3-Stage FlyTo Zoom
// ---------------------------------------------------------------------------
function RealSatelliteZoomMap({
  active,
  reducedMotion,
  initialStage = 0,
  autoPlay = true,
}: {
  active: boolean;
  reducedMotion: boolean;
  initialStage?: number;
  autoPlay?: boolean;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const [mapStage, setMapStage] = useState<number>(initialStage);
  const [playTick, setPlayTick] = useState(0);

  // Initialize Leaflet map once
  useEffect(() => {
    const el = containerRef.current;
    if (!el || mapRef.current) return;

    const startView: [number, number] = initialStage === 2 ? [FIELD_LAT, FIELD_LON] : [22.5, 80.5];
    const startZoom = initialStage === 2 ? 17 : 4;

    const map = L.map(el, {
      center: startView,
      zoom: startZoom,
      zoomControl: false,
      attributionControl: false,
      scrollWheelZoom: false,
    });

    // Esri World Imagery (real satellite tiles)
    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19,
    }).addTo(map);

    // Fixed-size DOM markers (pixel-constant during zoom, unlike SVG circleMarkers)
    const fieldMarker = L.marker([FIELD_LAT, FIELD_LON], {
      icon: L.divIcon({
        className: 'field-marker',
        html: '<div class="field-marker-wrap"><span class="field-marker-pulse"></span><span class="field-marker-dot"></span></div>',
        iconSize: [18, 18],
        iconAnchor: [9, 9],
        tooltipAnchor: [0, -12],
      }),
      zIndexOffset: 500,
      keyboard: false,
    })
      .addTo(map)
      .bindTooltip('Surveyed Potato Field (25.951682, 82.183633)', { direction: 'top' });
    fieldMarker.getElement()?.setAttribute('aria-label', 'Surveyed potato field marker');

    // Major potato belt markers (UP, WB, Bihar) — fade out once zoomed into the field
    const beltPoints: Array<{ name: string; coords: [number, number]; color: string }> = [
      { name: 'Uttar Pradesh (Agra / Kannauj / Pratapgarh)', coords: [26.85, 80.95], color: '#6cd482' },
      { name: 'West Bengal (Hooghly / Bardhaman)', coords: [23.15, 87.85], color: '#f06d5b' },
      { name: 'Bihar (Nalanda / Patna)', coords: [25.35, 85.45], color: '#f0b342' },
    ];
    const beltLayer = L.layerGroup().addTo(map);
    beltPoints.forEach((pt) => {
      L.marker(pt.coords, {
        icon: L.divIcon({
          className: 'belt-marker',
          html: `<div class="belt-marker-wrap" style="background:${pt.color}"></div>`,
          iconSize: [12, 12],
          iconAnchor: [6, 6],
          tooltipAnchor: [0, -9],
        }),
        keyboard: false,
      })
        .addTo(beltLayer)
        .bindTooltip(pt.name, { direction: 'top' });
    });

    const updateBeltVisibility = () => {
      const show = map.getZoom() <= 8;
      beltLayer.eachLayer((l) => {
        const el = (l as L.Marker).getElement();
        if (!el) return;
        el.style.transition = 'opacity 280ms ease';
        el.style.opacity = show ? '1' : '0';
        el.style.pointerEvents = show ? 'auto' : 'none';
      });
    };
    updateBeltVisibility();
    map.on('zoomend', updateBeltVisibility);

    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [initialStage]);

  // Auto-play smooth 3-stage zoom sequence: India -> UP -> Field
  useEffect(() => {
    if (!active || !autoPlay) return;
    if (reducedMotion) {
      setMapStage(2);
      return;
    }
    setMapStage(0);
    const t1 = setTimeout(() => setMapStage(1), 1000);
    const t2 = setTimeout(() => setMapStage(2), 2500);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
    };
  }, [active, autoPlay, reducedMotion, playTick]);

  // FlyTo each stage only after the previous flight settles (no overlapping jumps)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const dur = reducedMotion ? 0 : mapStage === 0 ? 0.9 : mapStage === 1 ? 1.3 : 2.1;
    const opts = { duration: dur, easeLinearity: 0.25 };
    if (mapStage === 0) {
      map.flyTo([23.0, 81.5], 4, opts);
    } else if (mapStage === 1) {
      map.flyTo([26.4, 81.8], 7, opts);
    } else {
      map.flyTo([FIELD_LAT, FIELD_LON], 17, opts);
    }
  }, [mapStage, reducedMotion]);

  return (
    <div
      className="pres-glass"
      style={{
        position: 'relative',
        overflow: 'hidden',
        borderRadius: 14,
        height: '100%',
        minHeight: 240,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        padding: 10,
      }}
    >
      {/* Marker + tooltip styling: fixed pixel sizes during zoom, pulsing field dot */}
      <style>{`
        .leaflet-container { background: #07110b; font-family: inherit; }
        .field-marker, .belt-marker { background: transparent; border: none; }
        .field-marker-wrap { position: relative; width: 18px; height: 18px; display: flex; align-items: center; justify-content: center; }
        .field-marker-dot {
          width: 11px; height: 11px; border-radius: 999px; background: #f06d5b;
          border: 2.5px solid #ffffff; box-shadow: 0 2px 8px rgba(0, 0, 0, 0.55);
          position: relative; z-index: 2;
        }
        .field-marker-pulse {
          position: absolute; inset: 0; border-radius: 999px; border: 2px solid #f06d5b;
          animation: fieldMarkerPulse 1.9s ease-out infinite;
        }
        @keyframes fieldMarkerPulse {
          0% { transform: scale(0.55); opacity: 0.85; }
          100% { transform: scale(1.55); opacity: 0; }
        }
        .belt-marker-wrap {
          width: 12px; height: 12px; border-radius: 999px; border: 2px solid #ffffff;
          box-shadow: 0 1px 6px rgba(0, 0, 0, 0.5);
        }
        .leaflet-tooltip {
          font-size: 11px; font-weight: 600; border-radius: 8px; padding: 3px 8px;
          border: 1px solid rgba(255, 255, 255, 0.25); background: rgba(7, 17, 11, 0.92); color: #ffffff;
        }
        .leaflet-tooltip-top:before { border-top-color: rgba(7, 17, 11, 0.92); }
        @media (prefers-reduced-motion: reduce) {
          .field-marker-pulse { animation: none; opacity: 0.55; transform: scale(1); }
        }
      `}</style>

      {/* Fallback static map image behind Leaflet tiles (visible while tiles load or offline) */}
      <img
        src="/assets/survey/map_1.png"
        alt="Satellite fallback map centered on 25.951682, 82.183633"
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          opacity: 0.35,
          pointerEvents: 'none',
        }}
      />

      {/* Real Leaflet Container */}
      <div
        ref={containerRef}
        style={{
          position: 'absolute',
          inset: 0,
          zIndex: 1,
        }}
      />

      {/* Top Controls */}
      <div style={{ position: 'relative', zIndex: 400, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', gap: 4 }}>
          {[
            { idx: 0, label: '1. India' },
            { idx: 1, label: '2. Uttar Pradesh' },
            { idx: 2, label: '3. Field (Zoom 17)' },
          ].map((b) => (
            <button
              key={b.idx}
              type="button"
              onClick={() => setMapStage(b.idx)}
              style={{
                fontSize: '0.67rem',
                fontWeight: 700,
                padding: '3px 8px',
                borderRadius: 999,
                cursor: 'pointer',
                border: `1px solid ${mapStage === b.idx ? 'var(--ok)' : 'var(--border-strong)'}`,
                background: mapStage === b.idx ? 'var(--ok)' : 'rgba(7, 17, 11, 0.82)',
                color: mapStage === b.idx ? 'var(--accent-contrast)' : '#f1f5f9',
                backdropFilter: 'blur(4px)',
              }}
            >
              {b.label}
            </button>
          ))}
        </div>

        {autoPlay && (
          <button
            type="button"
            onClick={() => setPlayTick((k) => k + 1)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 4,
              fontSize: '0.67rem',
              fontWeight: 700,
              padding: '3px 8px',
              borderRadius: 999,
              background: 'rgba(7, 17, 11, 0.82)',
              border: '1px solid var(--border-strong)',
              color: 'var(--accent)',
              cursor: 'pointer',
              backdropFilter: 'blur(4px)',
            }}
          >
            <RotateCcw size={10} /> Replay Zoom
          </button>
        )}
      </div>

      {/* Bottom Coordinate HUD */}
      <div
        style={{
          position: 'relative',
          zIndex: 400,
          marginTop: 'auto',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 8,
          padding: '7px 10px',
          borderRadius: 10,
          background: 'rgba(7, 17, 11, 0.85)',
          border: '1px solid var(--border-strong)',
          backdropFilter: 'blur(6px)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <MapPin size={14} color="var(--bad)" />
          <div>
            <div className="tabular-nums" style={{ fontSize: '0.76rem', fontWeight: 700, color: '#fff' }}>
              25.951682, 82.183633
            </div>
            <div style={{ fontSize: '0.65rem', color: '#cbd5e1' }}>
              Pratapgarh, UP · Esri Satellite View
            </div>
          </div>
        </div>

        <a
          href="https://www.google.com/maps?q=25.951682,82.183633"
          target="_blank"
          rel="noopener noreferrer"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4,
            fontSize: '0.66rem',
            fontWeight: 700,
            padding: '3px 9px',
            borderRadius: 999,
            background: 'rgba(108, 212, 130, 0.18)',
            border: '1px solid var(--ok)',
            color: 'var(--ok)',
            textDecoration: 'none',
          }}
        >
          Open Maps <ExternalLink size={10} />
        </a>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 4.1 Vertical Bar Chart of Potato-Producing States + All 6 Diseases + Scrolling Photos
// ---------------------------------------------------------------------------
interface DiseaseItem {
  name: string;
  src: string;
  desc: string;
  focus: boolean;
  color: string;
}

// 6 potato diseases with real field photos; focus on Early & Late Blight
const ALL_DISEASES: DiseaseItem[] = [
  { name: 'Bacterial Wilt', src: '/assets/crop/Bacterial Wilt.jpeg', desc: 'Wilting; brown stem base', focus: false, color: 'var(--muted)' },
  { name: 'Black Scurf', src: '/assets/crop/Black Scurf.jpeg', desc: 'Dark crust on tubers', focus: false, color: 'var(--muted)' },
  { name: 'Common Scab', src: '/assets/crop/Common Scab.jpeg', desc: 'Rough corky patches', focus: false, color: 'var(--muted)' },
  { name: 'Septoria Leaf Spot', src: '/assets/crop/Septoria Leaf Spot.jpeg', desc: 'Small brown leaf spots', focus: false, color: 'var(--muted)' },
  { name: 'Early Blight', src: '/assets/crop/Early Blight.jpeg', desc: 'Concentric target rings', focus: true, color: 'var(--warn)' },
  { name: 'Late Blight', src: '/assets/crop/Late Blight.jpeg', desc: 'Water-soaked rapid spread', focus: true, color: 'var(--bad)' },
];

function Stage41Overview({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [barAnim, setBarAnim] = useState(reducedMotion ? 1 : 0);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setBarAnim(1);
      return;
    }
    setBarAnim(0);
    const id = requestAnimationFrame(() => setBarAnim(1));
    return () => cancelAnimationFrame(id);
  }, [active, reducedMotion]);

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1.25fr) minmax(0, 0.95fr)', gap: 12 }}>
        {/* Left: Vertical Bar Chart (States) + All 6 Diseases Gallery */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, minHeight: 0 }}>
          {/* Vertical Bar Chart: Top 3 Potato States (~71%) */}
          <div className="pres-glass" style={{ padding: '10px 12px', display: 'grid', gridTemplateColumns: 'minmax(0, 0.95fr) minmax(0, 1.15fr)', gap: 10, alignItems: 'center' }}>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4 }}>
                <span style={{ fontSize: '0.82rem', fontWeight: 700 }}>Potato Production (2024–25)</span>
                <EvidenceBadge kind="sourced" />
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--muted)', lineHeight: 1.35 }}>
                <b style={{ color: 'var(--ok)' }}>UP, West Bengal &amp; Bihar</b> grow <b>~71%</b> of India&apos;s potatoes (3rd Adv. Est.).
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '3px 10px', marginTop: 6, fontSize: '0.68rem', color: 'var(--muted)' }}>
                <span><b style={{ color: 'var(--ok)' }}>UP</b> Agra · Kannauj · Pratapgarh</span>
                <span><b style={{ color: 'var(--bad)' }}>WB</b> Hooghly · Bardhaman</span>
                <span><b style={{ color: 'var(--warn)' }}>Bihar</b> Nalanda · Patna</span>
              </div>
            </div>

            {/* Vertical Bar Chart */}
            <div style={{ display: 'flex', alignItems: 'flex-end', justifyContent: 'space-around', height: 112, padding: '8px 10px 4px', borderRadius: 10, background: 'rgba(255,255,255,0.03)', border: '1px solid var(--border)' }}>
              {[
                { label: 'UP + WB + Bihar', pct: 71, color: 'var(--ok)' },
                { label: 'Rest of India', pct: 29, color: 'rgba(148, 163, 184, 0.55)' },
              ].map((bar, idx) => (
                <div key={bar.label} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', height: '100%', justifyContent: 'flex-end', gap: 4, width: '44%' }}>
                  <span className="tabular-nums" style={{ fontSize: '0.82rem', fontWeight: 800, color: idx === 0 ? 'var(--ok)' : 'var(--muted)' }}>
                    ~{bar.pct}%
                  </span>
                  <div
                    style={{
                      width: '62%',
                      height: `${barAnim * bar.pct * 0.95}%`,
                      minHeight: 8,
                      borderRadius: '6px 6px 2px 2px',
                      background: bar.color,
                      transition: reducedMotion ? 'none' : `height 900ms cubic-bezier(0.22, 1, 0.36, 1) ${idx * 140}ms`,
                    }}
                  />
                  <span style={{ fontSize: '0.64rem', fontWeight: 700, color: 'var(--text)', textAlign: 'center', whiteSpace: 'nowrap' }}>
                    {bar.label}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* 9 Potato Diseases — 3×3 grid, focus on Early & Late Blight */}
          <style>{`
            .disease-tile { transition: transform 220ms ease, box-shadow 220ms ease, border-color 220ms ease; }
            .disease-tile:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0, 0, 0, 0.12); }
            @media (prefers-reduced-motion: reduce) {
              .disease-tile, .disease-tile:hover { transition: none; transform: none; }
            }
          `}</style>
          <div className="pres-glass" style={{ padding: '9px 11px', flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 6, background: 'var(--surface-solid)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: '0.82rem', fontWeight: 700 }}>
                Potato Diseases <span style={{ color: 'var(--muted)', fontWeight: 600 }}>· 6 diseases</span>
              </span>
              <span style={{ fontSize: '0.66rem', color: 'var(--muted)' }}>
                Focus: <b style={{ color: 'var(--warn)' }}>Early</b> &amp; <b style={{ color: 'var(--bad)' }}>Late Blight</b>
              </span>
            </div>

            <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gridTemplateRows: 'repeat(2, minmax(0, 1fr))', gap: 7 }}>
              {ALL_DISEASES.map((d) => (
                <div
                  key={d.name}
                  className="disease-tile"
                  style={{
                    position: 'relative',
                    borderRadius: 9,
                    overflow: 'hidden',
                    display: 'flex',
                    flexDirection: 'column',
                    minHeight: 0,
                    opacity: d.focus ? 1 : 0.65,
                    border: d.focus ? `2px solid ${d.color}` : '1px solid var(--border)',
                    background: 'var(--surface-solid)',
                    boxShadow: d.focus ? `0 0 0 2px color-mix(in srgb, ${d.color} 20%, transparent)` : 'none',
                  }}
                >
                  <div style={{ position: 'relative', flex: 1, minHeight: 0, overflow: 'hidden' }}>
                    <img
                      src={d.src}
                      alt={`${d.name} potato disease`}
                      style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', display: 'block', filter: d.focus ? 'none' : 'grayscale(45%)' }}
                    />
                    {d.focus && (
                      <span style={{ position: 'absolute', top: 3, left: 3, fontSize: '0.5rem', fontWeight: 800, letterSpacing: '0.04em', textTransform: 'uppercase', padding: '1px 5px', borderRadius: 999, background: d.color, color: 'var(--accent-contrast)' }}>
                        Focus
                      </span>
                    )}
                  </div>
                  <div style={{ padding: '3px 6px 4px', flexShrink: 0, lineHeight: 1.15 }}>
                    <div style={{ fontSize: '0.66rem', fontWeight: 800, color: d.focus ? d.color : 'var(--text)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {d.name}
                    </div>
                    <div style={{ fontSize: '0.56rem', color: 'var(--muted)', marginTop: 1, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {d.desc}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right: Real Leaflet Satellite Zoom Map */}
        <RealSatelliteZoomMap active={active} reducedMotion={reducedMotion} initialStage={0} autoPlay />
      </div>

      <SourceTagBar
        tags={[
          { label: 'GoI Agricultural Statistics at a Glance (Table 2.49b)', url: 'https://desagri.gov.in/', year: '2024–25' },
          { label: 'Univ. of Minnesota Extension – Potato Diseases', url: 'https://extension.umn.edu/vegetables/growing-potatoes', year: 'Guide' },
          { label: 'Survey Field (25.951682, 82.183633)', url: 'https://www.google.com/maps?q=25.951682,82.183633', year: 'Field Visit' },
        ]}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// 4.2 Field Observations & Farmer Interviews (Short Authentic Quotes)
// ---------------------------------------------------------------------------
interface ObservationItem {
  id: number;
  title: string;
  quote: string;
  visualType: 'map' | 'photo' | 'spray';
  photoSrc?: string;
  photoLabel?: string;
  source?: SourceTag;
}

const OBSERVATIONS: ObservationItem[] = [
  {
    id: 1,
    title: 'Field too large to check daily',
    quote: '“The land is large — we can’t check every plant every day.”',
    visualType: 'photo',
    photoSrc: '/assets/survey/full_field1.jpeg',
    photoLabel: 'Pratapgarh Potato Field (25.95°N, 82.18°E)',
  },
  {
    id: 2,
    title: 'Any spot damage → spray whole farm',
    quote: '“We see damage, don’t know the disease — so we spray the whole farm.”',
    visualType: 'spray',
  },
  {
    id: 3,
    title: 'Healthy plants get sprayed too',
    quote: '“Healthy plants may get damaged too, but we still spray the whole field.”',
    visualType: 'spray',
  },
  {
    id: 4,
    title: 'Rely on “Kaka”, not experts',
    quote: '“We call ‘Kaka’ (experienced farmer) to ask whether and how much to spray.”',
    visualType: 'map',
  },
  {
    id: 5,
    title: 'Water balance is critical',
    quote: '“A little excess or shortage of water damages potato.”',
    visualType: 'photo',
    photoSrc: '/assets/survey/full_field2.jpeg',
    photoLabel: 'Soil & furrow moisture check',
    source: { label: 'NABARD – Water Productivity', url: 'https://www.nabard.org/' },
  },
  {
    id: 6,
    title: 'Unexpected rain → blight risk',
    quote: '“Unexpected rain causes waterlogging and favours late blight.”',
    visualType: 'photo',
    photoSrc: '/assets/survey/full_field3.jpeg',
    photoLabel: 'Wet foliage & rain damage risk',
    source: { label: 'Teagasc – Potato Irrigation', url: 'https://www.teagasc.ie/' },
  },
  {
    id: 7,
    title: 'Experts costly & hard to find',
    quote: '“We don’t call experts: high cost, and we don’t know where to find them.”',
    visualType: 'map',
  },
];

// ---------------------------------------------------------------------------
// 4.2 Auto-cycling left media: all 8 survey photos + spray + map
// ---------------------------------------------------------------------------
interface MediaItem {
  kind: 'photo' | 'spray' | 'map';
  src?: string;
  label: string;
  obsId?: number;
}

const MEDIA: MediaItem[] = [
  { kind: 'photo', src: '/assets/survey/full_field1.jpeg', label: 'Pratapgarh potato field (25.95°N, 82.18°E)', obsId: 1 },
  { kind: 'photo', src: '/assets/survey/1.jpeg', label: 'Potato leaf close-up 1' },
  { kind: 'photo', src: '/assets/survey/2.jpeg', label: 'Potato leaf close-up 2' },
  { kind: 'spray', label: 'Whole-field blanket spraying', obsId: 2 },
  { kind: 'photo', src: '/assets/survey/full_field2.jpeg', label: 'Field furrows — soil & moisture', obsId: 5 },
  { kind: 'photo', src: '/assets/survey/3.jpeg', label: 'Potato leaf close-up 3' },
  { kind: 'photo', src: '/assets/survey/full_field3.jpeg', label: 'Field after rain — late blight risk', obsId: 6 },
  { kind: 'photo', src: '/assets/survey/4.jpeg', label: 'Field inspection 4' },
  { kind: 'photo', src: '/assets/survey/5.jpeg', label: 'Field inspection 5' },
  { kind: 'map', src: '/presentation/assets/map_1.webp', label: 'Survey field — satellite view', obsId: 4 },
];

function SprayIllustration({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const anim = active && !reducedMotion;
  const nozzleX = [90, 140, 190, 240, 290, 340, 390];
  const plantX = [92, 140, 188, 236, 284, 332, 380];
  return (
    <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '14px 16px 54px', background: '#0c2015' }}>
      <svg
        viewBox="0 0 480 300"
        style={{ width: '100%', height: '100%' }}
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-label="Whole-field blanket spraying: droplets fall on healthy plants and the affected plant alike"
      >
        <text x="240" y="22" textAnchor="middle" fontSize="13" fontWeight="800" fill="var(--warn)">
          Whole-field spray
        </text>
        {/* Spray boom */}
        <rect x="64" y="32" width="352" height="9" rx="4.5" fill="var(--warn)" opacity="0.9" />
        {nozzleX.map((x, i) => (
          <g key={x}>
            <circle cx={x} cy="45" r="3.6" fill="#9ad7ff" />
            {anim ? (
              <motion.circle
                cx={x}
                cy="54"
                r="3.2"
                fill="#9ad7ff"
                initial={false}
                animate={{ cy: [54, 132], opacity: [0.95, 0] }}
                transition={{ duration: 1.15, repeat: Infinity, delay: i * 0.12, ease: 'easeIn' }}
              />
            ) : (
              <circle cx={x} cy="88" r="3" fill="#9ad7ff" opacity="0.7" />
            )}
          </g>
        ))}

        {/* Field with red dashed “sprayed everywhere” border */}
        <rect x="48" y="132" width="384" height="108" rx="12" fill="rgba(108, 212, 130, 0.16)" stroke="var(--ok)" strokeWidth="1.4" />
        <rect x="42" y="126" width="396" height="120" rx="14" fill="none" stroke="var(--bad)" strokeWidth="1.6" strokeDasharray="7 5" />

        {/* Plants: healthy + one affected */}
        {plantX.map((x, i) => {
          const affected = i === 4;
          return (
            <g key={x}>
              <line x1={x} y1="186" x2={x} y2="208" stroke={affected ? 'var(--bad)' : 'var(--ok)'} strokeWidth="2" />
              <ellipse cx={x - 9} cy="192" rx="10" ry="5.5" fill={affected ? 'rgba(240, 109, 91, 0.55)' : 'rgba(108, 212, 130, 0.55)'} />
              <ellipse cx={x + 9} cy="192" rx="10" ry="5.5" fill={affected ? 'rgba(240, 109, 91, 0.55)' : 'rgba(108, 212, 130, 0.55)'} />
              <circle cx={x} cy="186" r="12.5" fill={affected ? 'rgba(240, 109, 91, 0.88)' : 'rgba(108, 212, 130, 0.75)'} stroke={affected ? 'var(--bad)' : 'var(--ok)'} strokeWidth="1.8" />
              {affected && anim && (
                <motion.circle
                  cx={x}
                  cy="186"
                  fill="none"
                  stroke="var(--bad)"
                  strokeWidth="2"
                  initial={false}
                  animate={{ r: [16, 28], opacity: [0.8, 0] }}
                  transition={{ duration: 1.8, repeat: Infinity, ease: 'easeOut' }}
                />
              )}
            </g>
          );
        })}
        <text x={plantX[4]} y="221" textAnchor="middle" fontSize="10" fontWeight="700" fill="var(--bad)">
          Affected
        </text>
        <text x={plantX[0]} y="221" textAnchor="middle" fontSize="10" fontWeight="700" fill="var(--ok)">
          Healthy
        </text>

        <text x="240" y="282" textAnchor="middle" fontSize="13" fontWeight="800" fill="#f8fafc">
          Healthy + affected plants both get sprayed
        </text>
      </svg>
    </div>
  );
}

function Stage42Observations({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [slideIndex, setSlideIndex] = useState(0);
  const [selectedObs, setSelectedObs] = useState(0);
  const cur = MEDIA[slideIndex] || MEDIA[0];

  // Auto-advance through all survey visuals (paused for reduced motion)
  useEffect(() => {
    if (!active || reducedMotion) return;
    const id = window.setTimeout(() => {
      const next = (slideIndex + 1) % MEDIA.length;
      setSlideIndex(next);
      const linked = MEDIA[next].obsId;
      if (linked) setSelectedObs(linked - 1);
    }, 3000);
    return () => window.clearTimeout(id);
  }, [active, reducedMotion, slideIndex]);

  const goToSlide = (idx: number) => {
    setSlideIndex(idx);
    const linked = MEDIA[idx].obsId;
    if (linked) setSelectedObs(linked - 1);
  };

  const jumpToObs = (obs: ObservationItem, idx: number) => {
    setSelectedObs(idx);
    const mediaIdx = MEDIA.findIndex((m) => m.obsId === obs.id);
    if (mediaIdx >= 0) setSlideIndex(mediaIdx);
  };

  const fadeMs = reducedMotion ? 'none' : 'opacity 480ms ease, transform 700ms cubic-bezier(0.22, 1, 0.36, 1)';

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 8, margin: '6px 0' }}>
      <style>{`
        .obs-btn { transition: border-color 200ms ease, background 200ms ease, transform 200ms ease; }
        .obs-btn:hover { transform: translateX(2px); }
        .media-thumb { transition: opacity 180ms ease, border-color 180ms ease, transform 180ms ease; }
        .media-thumb:hover { transform: translateY(-2px); }
        @media (prefers-reduced-motion: reduce) {
          .obs-btn, .obs-btn:hover, .media-thumb, .media-thumb:hover { transition: none; transform: none; }
        }
      `}</style>

      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1.18fr) minmax(0, 1fr)', gridTemplateRows: 'minmax(0, 1fr)', gap: 14 }}>
        {/* Left: auto-cycling media panel */}
        <div style={{ minHeight: 0, height: '100%', display: 'flex', flexDirection: 'column', gap: 8 }}>
          <div
            style={{
              position: 'relative',
              flex: 1,
              minHeight: 0,
              borderRadius: 14,
              overflow: 'hidden',
              background: '#07110b',
              border: '1px solid var(--border-strong)',
            }}
          >
            {MEDIA.map((m, idx) =>
              m.kind === 'photo' && m.src ? (
                <img
                  key={m.src}
                  src={m.src}
                  alt={m.label}
                  style={{
                    position: 'absolute',
                    inset: 0,
                    width: '100%',
                    height: '100%',
                    objectFit: 'contain',
                    display: 'block',
                    zIndex: idx === slideIndex ? 2 : 1,
                    opacity: idx === slideIndex ? 1 : 0,
                    transform: idx === slideIndex ? 'scale(1)' : 'scale(1.035)',
                    transition: fadeMs,
                  }}
                />
              ) : null,
            )}

            {/* Spray illustration layer */}
            <div
              style={{
                position: 'absolute',
                inset: 0,
                zIndex: cur.kind === 'spray' ? 3 : 0,
                opacity: cur.kind === 'spray' ? 1 : 0,
                pointerEvents: cur.kind === 'spray' ? 'auto' : 'none',
                transition: reducedMotion ? 'none' : 'opacity 420ms ease',
              }}
            >
              <SprayIllustration active={active && cur.kind === 'spray'} reducedMotion={reducedMotion} />
            </div>

            {/* Map layer stays mounted so Leaflet is ready instantly */}
            <div
              style={{
                position: 'absolute',
                inset: 0,
                zIndex: cur.kind === 'map' ? 4 : 0,
                opacity: cur.kind === 'map' ? 1 : 0,
                pointerEvents: cur.kind === 'map' ? 'auto' : 'none',
                transition: reducedMotion ? 'none' : 'opacity 420ms ease',
              }}
              aria-hidden={cur.kind !== 'map'}
            >
              <RealSatelliteZoomMap active={active && cur.kind === 'map'} reducedMotion={reducedMotion} initialStage={2} autoPlay={false} />
            </div>

            {/* Caption (hidden on the map slide; the map has its own HUD) */}
            {cur.kind !== 'map' && (
              <div
                style={{
                  position: 'absolute',
                  left: 10,
                  right: 10,
                  bottom: 10,
                  zIndex: 10,
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: 8,
                  padding: '7px 11px',
                  borderRadius: 10,
                  background: 'rgba(7, 17, 11, 0.86)',
                  border: '1px solid rgba(255, 255, 255, 0.16)',
                  color: '#fff',
                  pointerEvents: 'none',
                }}
              >
                <span style={{ fontSize: '0.76rem', fontWeight: 700 }}>{cur.label}</span>
                <span className="tabular-nums" style={{ fontSize: '0.68rem', color: '#cbd5e1', fontWeight: 700, whiteSpace: 'nowrap' }}>
                  {slideIndex + 1} / {MEDIA.length}
                </span>
              </div>
            )}
          </div>

          {/* Thumbnail rail for every visual */}
          <div style={{ display: 'grid', gridTemplateColumns: `repeat(${MEDIA.length}, minmax(0, 1fr))`, gap: 5 }}>
            {MEDIA.map((m, idx) => {
              const isCur = idx === slideIndex;
              return (
                <button
                  key={m.label}
                  type="button"
                  className="media-thumb"
                  onClick={() => goToSlide(idx)}
                  title={m.label}
                  aria-label={`Show ${m.label}`}
                  aria-pressed={isCur}
                  style={{
                    padding: 0,
                    height: 46,
                    borderRadius: 6,
                    overflow: 'hidden',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    background: '#0c2015',
                    border: `1.5px solid ${isCur ? 'var(--ok)' : 'var(--border)'}`,
                    opacity: isCur ? 1 : 0.72,
                    boxShadow: isCur ? '0 0 0 2px color-mix(in srgb, var(--ok) 25%, transparent)' : 'none',
                  }}
                >
                  {m.kind === 'photo' && m.src ? (
                    <img src={m.src} alt="" style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }} />
                  ) : m.kind === 'spray' ? (
                    <SprayCan size={17} color="var(--warn)" />
                  ) : (
                    <MapPin size={17} color="var(--ok)" />
                  )}
                </button>
              );
            })}
          </div>
        </div>

        {/* Right: 7 concise farmer statements */}
        <div
          style={{
            padding: 10,
            display: 'flex',
            flexDirection: 'column',
            gap: 5,
            overflowY: 'auto',
            minHeight: 0,
            borderRadius: 14,
            background: 'var(--surface-solid)',
            border: '1px solid var(--border)',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 2, gap: 8 }}>
            <span style={{ fontSize: '0.74rem', fontWeight: 800, color: 'var(--accent)', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              7 Farmer Findings
            </span>
            <span style={{ fontSize: '0.66rem', color: 'var(--subtle)' }}>Auto tour · click to jump</span>
          </div>

          {OBSERVATIONS.map((obs, idx) => {
            const isSel = idx === selectedObs;
            return (
              <button
                key={obs.id}
                type="button"
                className="obs-btn"
                onClick={() => jumpToObs(obs, idx)}
                aria-pressed={isSel}
                style={{
                  textAlign: 'left',
                  padding: '6px 9px',
                  borderRadius: 9,
                  cursor: 'pointer',
                  border: `1px solid ${isSel ? 'var(--ok)' : 'var(--border)'}`,
                  background: isSel
                    ? 'color-mix(in srgb, var(--ok) 9%, var(--surface-solid))'
                    : 'color-mix(in srgb, var(--text) 2%, var(--surface-solid))',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                  <span
                    className="tabular-nums"
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      width: 19,
                      height: 19,
                      borderRadius: 999,
                      flexShrink: 0,
                      fontSize: '0.64rem',
                      fontWeight: 800,
                      background: isSel ? 'var(--ok)' : 'color-mix(in srgb, var(--text) 8%, var(--surface-solid))',
                      color: isSel ? 'var(--accent-contrast)' : 'var(--muted)',
                    }}
                  >
                    {obs.id}
                  </span>
                  <span style={{ fontSize: '0.78rem', fontWeight: 700, color: isSel ? 'var(--ok)' : 'var(--text)', flex: 1 }}>
                    {obs.title}
                  </span>
                  {obs.source && (
                    <span style={{ fontSize: '0.61rem', color: 'var(--warn)', fontWeight: 600, whiteSpace: 'nowrap' }}>{obs.source.label}</span>
                  )}
                </div>
                {isSel && (
                  <div style={{ fontSize: '0.74rem', color: 'var(--muted)', marginTop: 4, paddingLeft: 8, borderLeft: '2px solid var(--ok)', lineHeight: 1.38 }}>
                    {obs.quote}
                  </div>
                )}
              </button>
            );
          })}
        </div>
      </div>

      <SourceTagBar
        tags={[
          { label: 'Pratapgarh Field Visit (25.951682, 82.183633)', url: 'https://www.google.com/maps?q=25.951682,82.183633' },
          { label: 'NABARD – Water Productivity of Potato', url: 'https://www.nabard.org/' },
          { label: 'Teagasc – Potato Irrigation', url: 'https://www.teagasc.ie/' },
        ]}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main Slide 4 Component (4.1 & 4.2)
// ---------------------------------------------------------------------------
export default function Slide035WhyPotato({ active, step, reducedMotion, t }: SlideProps) {
  const [localStep, setLocalStep] = useState<number>(step);

  useEffect(() => {
    setLocalStep(Math.max(0, Math.min(1, step)));
  }, [step]);

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%' }}>
      {/* Header */}
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <span className="pres-pill">
            {t(
              localStep === 0 ? 'Slide 4 · 4.1 — Potato Crop, Diseases & Field Map' : 'Slide 4 · 4.2 — Field Observations & Interviews',
              localStep === 0 ? 'स्लाइड 4 · 4.1 — आलू फसल, रोग और मानचित्र' : 'स्लाइड 4 · 4.2 — खेत अवलोकन और साक्षात्कार'
            )}
          </span>
          <div style={{ display: 'flex', gap: 6 }}>
            {[
              { idx: 0, label: '4.1 Crop, Diseases & Map' },
              { idx: 1, label: '4.2 Farmer Interviews' },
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
          text={localStep === 0 ? 'Potato belts → Early & Late Blight → Survey Field' : 'What farmers told us'}
          highlightWord={localStep === 0 ? 'Blight' : 'farmers'}
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
        />
      </div>

      {/* Stage 4.1 */}
      {localStep === 0 && <Stage41Overview active={active} reducedMotion={reducedMotion} />}

      {/* Stage 4.2 */}
      {localStep === 1 && <Stage42Observations active={active} reducedMotion={reducedMotion} />}

      <SourceFooter
        sources={meta.sources}
        extraNote="Slide 4: Field observations and farmer interviews (Pratapgarh, UP); not a statistical survey."
      />
    </div>
  );
}
