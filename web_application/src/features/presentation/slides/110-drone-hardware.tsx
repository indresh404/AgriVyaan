import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { ArrowLeft, Cpu, RotateCcw } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: '6.4 Drone & Hardware',
  steps: 2,
  adSeconds: 14,
  ad: 'full',
  needs3D: true,
  sources: ['battery_coverage_est'],
  notes:
    'Slide 6.4: Interactive 3D F450 drone (f450_drone.glb) with 7 component callouts and an inline SVG Hardware Architecture view limited strictly to the 7 listed components.',
};

interface DroneCallout {
  id: string;
  label: string;
  side: 'left' | 'right' | 'center';
  order: number; // reveal order 0..6 alternating left/right
  color: string;
  // SVG leader line endpoints in 0..1000 x 0..500 space
  from: [number, number];
  to: [number, number];
}

const CALLOUTS: DroneCallout[] = [
  { id: 'frame', label: 'F450 frame', side: 'left', order: 0, color: 'var(--ok)', from: [215, 110], to: [390, 195] },
  { id: 'pixhawk', label: 'Pixhawk 2.4.8 flight controller', side: 'right', order: 1, color: 'var(--warn)', from: [785, 110], to: [525, 225] },
  { id: 'motors', label: 'A2212 brushless motors', side: 'left', order: 2, color: 'var(--accent-cool)', from: [215, 230], to: [350, 175] },
  { id: 'gps', label: 'GPS module', side: 'right', order: 3, color: 'var(--ok)', from: [785, 230], to: [545, 175] },
  { id: 'escs', label: '30A ESCs', side: 'left', order: 4, color: 'var(--warn)', from: [215, 350], to: [410, 265] },
  { id: 'battery', label: '3S 2200 mAh LiPo battery', side: 'right', order: 5, color: 'var(--bad)', from: [785, 350], to: [520, 290] },
  { id: 'camera', label: 'RGB Camera (up to 1086×1448 px survey capture)', side: 'center', order: 6, color: 'var(--accent-cool)', from: [500, 445], to: [500, 320] },
];

// ---------------------------------------------------------------------------
// Interactive Three.js 3D F450 Viewer (Preserves Rotation across View Toggle)
// ---------------------------------------------------------------------------
function F450ModelViewer({
  active,
  reducedMotion,
  hidden,
}: {
  active: boolean;
  reducedMotion: boolean;
  hidden: boolean;
}) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState<boolean>(false);

  useEffect(() => {
    const el = mountRef.current;
    if (!el) return;

    const width = el.clientWidth || 640;
    const height = el.clientHeight || 420;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 100);
    camera.position.set(2.4, 1.65, 2.75);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    el.appendChild(renderer.domElement);

    const ambient = new THREE.AmbientLight(0xffffff, 1.25);
    scene.add(ambient);
    const keyLight = new THREE.DirectionalLight(0xffffff, 1.8);
    keyLight.position.set(4, 6, 4);
    scene.add(keyLight);
    const rimLight = new THREE.DirectionalLight(0x6cd482, 0.9);
    rimLight.position.set(-4, 2, -4);
    scene.add(rimLight);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.06;
    controls.enablePan = false;
    controls.minDistance = 1.4;
    controls.maxDistance = 5.5;
    controls.autoRotate = active && !reducedMotion;
    controls.autoRotateSpeed = 0.9;

    const loader = new GLTFLoader();
    let modelGroup: THREE.Object3D | null = null;

    loader.load(
      '/assets/f450_drone.glb',
      (gltf) => {
        modelGroup = gltf.scene;
        const box = new THREE.Box3().setFromObject(modelGroup);
        const size = new THREE.Vector3();
        const center = new THREE.Vector3();
        box.getSize(size);
        box.getCenter(center);
        const maxDim = Math.max(size.x, size.y, size.z) || 1;
        const scale = 2.05 / maxDim;
        modelGroup.scale.setScalar(scale);
        modelGroup.position.sub(center.multiplyScalar(scale));
        scene.add(modelGroup);
        setLoaded(true);
      },
      undefined,
      () => {
        setLoadError('3D model preview unavailable');
      }
    );

    const onResize = () => {
      if (!el) return;
      const w = el.clientWidth || 640;
      const h = el.clientHeight || 420;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener('resize', onResize);

    let raf = 0;
    const animate = () => {
      raf = requestAnimationFrame(animate);
      controls.autoRotate = active && !reducedMotion && !hidden;
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('resize', onResize);
      controls.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === el) {
        el.removeChild(renderer.domElement);
      }
    };
  }, [active, reducedMotion, hidden]);

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%' }}>
      <div
        ref={mountRef}
        style={{ width: '100%', height: '100%', cursor: 'grab' }}
        aria-label="Interactive 3D F450 drone model; drag to rotate"
      />
      {!loaded && !loadError && (
        <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '0.82rem', color: 'var(--muted)', pointerEvents: 'none' }}>
          Loading 3D F450 Drone…
        </div>
      )}
      {loadError && (
        <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <img src="/presentation/assets/drone.webp" alt="F450 drone prototype" style={{ maxHeight: '75%', maxWidth: '75%', objectFit: 'contain' }} />
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Hardware Architecture SVG Block Diagram (Strictly 7 Components)
// ---------------------------------------------------------------------------
function HardwareArchitectureDiagram({
  reducedMotion,
  onBack,
}: {
  reducedMotion: boolean;
  onBack: () => void;
}) {
  const [stage, setStage] = useState(reducedMotion ? 5 : 0);

  useEffect(() => {
    if (reducedMotion) {
      setStage(5);
      return;
    }
    setStage(1);
    const t1 = setTimeout(() => setStage(2), 300);
    const t2 = setTimeout(() => setStage(3), 650);
    const t3 = setTimeout(() => setStage(4), 1000);
    const t4 = setTimeout(() => setStage(5), 1350);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      clearTimeout(t3);
      clearTimeout(t4);
    };
  }, [reducedMotion]);

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
        <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
          High-level hardware overview (7 onboard components; not a wiring schematic).
        </div>
        <button
          type="button"
          onClick={onBack}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 6,
            padding: '6px 14px',
            borderRadius: 999,
            fontSize: '0.76rem',
            fontWeight: 700,
            cursor: 'pointer',
            background: 'var(--ok)',
            color: 'var(--accent-contrast)',
            border: 'none',
          }}
        >
          <ArrowLeft size={14} /> Back to 3D Drone
        </button>
      </div>

      <div
        style={{
          flex: 1,
          minHeight: 0,
          borderRadius: 14,
          background: 'var(--surface-solid)',
          border: '1px solid var(--border-strong)',
          padding: 12,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <svg viewBox="0 0 880 420" style={{ width: '100%', height: '100%', maxHeight: 400 }} role="img" aria-label="F450 Hardware Architecture block diagram with Pixhawk 2.4.8, GPS, 4x 30A ESCs and A2212 motors, 3S 2200 mAh LiPo battery, and camera">
          <defs>
            <marker id="hwArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
              <path d="M0 1 L9 5 L0 9 Z" fill="var(--ok)" />
            </marker>
          </defs>
          <style>{`
            @keyframes hwDash { to { stroke-dashoffset: -24; } }
            .hw-flow { stroke-dasharray: 6 6; animation: hwDash 1.8s linear infinite; }
          `}</style>

          {/* Outer F450 Frame Physical Grouping (Stage 4) */}
          <g style={{ opacity: stage >= 4 ? 1 : 0.15, transition: 'opacity 400ms ease' }}>
            <rect x="26" y="18" width="828" height="330" rx="18" fill="rgba(108, 212, 130, 0.04)" stroke="var(--ok)" strokeWidth="2" strokeDasharray="8 6" />
            <text x="44" y="42" fontSize="13" fontWeight="800" fill="var(--ok)">
              F450 Frame (Physical Airframe Grouping)
            </text>
          </g>

          {/* Left: GPS Module (Stage 2) */}
          <g style={{ opacity: stage >= 2 ? 1 : 0.15, transition: 'opacity 400ms ease' }}>
            <rect x="64" y="122" width="190" height="84" rx="12" fill="var(--bg-elevated)" stroke="var(--ok)" strokeWidth="2" />
            <text x="159" y="158" textAnchor="middle" fontSize="14" fontWeight="800" fill="var(--text)">GPS Module</text>
            <text x="159" y="178" textAnchor="middle" fontSize="11" fill="var(--muted)">Position &amp; Heading Input</text>
          </g>

          {/* Arrow GPS -> Pixhawk (Stage 5) */}
          <line
            x1="254"
            y1="164"
            x2="334"
            y2="164"
            stroke="var(--ok)"
            strokeWidth="2.4"
            markerEnd="url(#hwArrow)"
            className={reducedMotion || stage < 5 ? undefined : 'hw-flow'}
            style={{ opacity: stage >= 5 ? 1 : 0.15, transition: 'opacity 400ms ease' }}
          />

          {/* Center: Pixhawk 2.4.8 Flight Controller (Stage 1) */}
          <g style={{ opacity: stage >= 1 ? 1 : 0.15, transition: 'opacity 400ms ease' }}>
            <rect x="340" y="106" width="210" height="116" rx="14" fill="rgba(240, 179, 66, 0.14)" stroke="var(--warn)" strokeWidth="2.5" />
            <text x="445" y="152" textAnchor="middle" fontSize="16" fontWeight="800" fill="var(--warn)">Pixhawk 2.4.8</text>
            <text x="445" y="174" textAnchor="middle" fontSize="13" fontWeight="700" fill="var(--text)">Flight Controller</text>
            <text x="445" y="196" textAnchor="middle" fontSize="10.5" fill="var(--muted)">Stabilisation &amp; Waypoint Control</text>
          </g>

          {/* Right: 4x 30A ESCs + 4x A2212 Brushless Motors (Stage 3) */}
          <g style={{ opacity: stage >= 3 ? 1 : 0.15, transition: 'opacity 400ms ease' }}>
            <line
              x1="550"
              y1="164"
              x2="612"
              y2="164"
              stroke="var(--ok)"
              strokeWidth="2.4"
              markerEnd="url(#hwArrow)"
              className={reducedMotion || stage < 5 ? undefined : 'hw-flow'}
            />
            <rect x="618" y="64" width="214" height="200" rx="14" fill="var(--bg-elevated)" stroke="var(--accent-cool)" strokeWidth="2" />
            <text x="725" y="88" textAnchor="middle" fontSize="12.5" fontWeight="800" fill="var(--accent-cool)">Propulsion (×4 Pairs)</text>
            {[0, 1, 2, 3].map((i) => {
              const yy = 104 + i * 38;
              return (
                <g key={i}>
                  <rect x="632" y={yy} width="82" height="28" rx="6" fill="rgba(240, 179, 66, 0.15)" stroke="var(--warn)" strokeWidth="1.2" />
                  <text x="673" y={yy + 18} textAnchor="middle" fontSize="10.5" fontWeight="700" fill="var(--text)">30A ESC #{i + 1}</text>
                  <line x1="714" y1={yy + 14} x2="730" y2={yy + 14} stroke="var(--ok)" strokeWidth="1.5" />
                  <rect x="732" y={yy} width="86" height="28" rx="6" fill="rgba(77, 184, 201, 0.15)" stroke="var(--accent-cool)" strokeWidth="1.2" />
                  <text x="775" y={yy + 18} textAnchor="middle" fontSize="10.5" fontWeight="700" fill="var(--text)">A2212 #{i + 1}</text>
                </g>
              );
            })}
          </g>

          {/* Separate Image-Capture Section: Camera (Stage 2) */}
          <g style={{ opacity: stage >= 2 ? 1 : 0.15, transition: 'opacity 400ms ease' }}>
            <rect x="64" y="250" width="190" height="76" rx="12" fill="var(--bg-elevated)" stroke="var(--accent-cool)" strokeWidth="1.8" strokeDasharray="5 3" />
            <text x="159" y="282" textAnchor="middle" fontSize="13.5" fontWeight="800" fill="var(--accent-cool)">RGB Camera Payload</text>
            <text x="159" y="302" textAnchor="middle" fontSize="10" fill="var(--muted)">Survey capture: up to 1086×1448 px</text>
          </g>

          {/* Bottom Power Section: 3S 2200 mAh LiPo Battery (Stage 4) */}
          <g style={{ opacity: stage >= 4 ? 1 : 0.15, transition: 'opacity 400ms ease' }}>
            <line x1="445" y1="358" x2="445" y2="226" stroke="var(--bad)" strokeWidth="2.2" strokeDasharray="5 4" />
            <rect x="315" y="358" width="260" height="48" rx="11" fill="rgba(240, 109, 91, 0.12)" stroke="var(--bad)" strokeWidth="2" />
            <text x="445" y="382" textAnchor="middle" fontSize="13.5" fontWeight="800" fill="var(--bad)">3S 2200 mAh LiPo Battery</text>
            <text x="445" y="398" textAnchor="middle" fontSize="10" fill="var(--muted)">Onboard Power Source</text>
          </g>

          {/* Legend */}
          <g transform="translate(618, 368)">
            <line x1="0" y1="8" x2="26" y2="8" stroke="var(--ok)" strokeWidth="2.2" />
            <text x="34" y="12" fontSize="10.5" fill="var(--muted)">Conceptual control flow</text>
            <line x1="0" y1="28" x2="26" y2="28" stroke="var(--ok)" strokeWidth="2" strokeDasharray="5 4" />
            <text x="34" y="32" fontSize="10.5" fill="var(--muted)">Physical frame grouping</text>
          </g>
        </svg>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main Slide 6.4 Component
// ---------------------------------------------------------------------------
export default function Slide110DroneHardware({ active, step, reducedMotion, t }: SlideProps) {
  const [viewMode, setViewMode] = useState<'3d' | 'architecture'>('3d');
  const [revealedCount, setRevealedCount] = useState<number>(reducedMotion ? 7 : 1);
  const [replayKey, setReplayKey] = useState<number>(0);

  useEffect(() => {
    if (!active || viewMode !== '3d') return;
    if (reducedMotion || step >= 1) {
      setRevealedCount(7);
      return;
    }
    setRevealedCount(1);
    const timers: ReturnType<typeof setTimeout>[] = [];
    for (let k = 2; k <= 7; k++) {
      timers.push(setTimeout(() => setRevealedCount(k), (k - 1) * 550));
    }
    return () => timers.forEach(clearTimeout);
  }, [active, step, viewMode, reducedMotion, replayKey]);

  const leftList = CALLOUTS.filter((c) => c.side === 'left');
  const rightList = CALLOUTS.filter((c) => c.side === 'right');
  const cameraCallout = CALLOUTS.find((c) => c.side === 'center')!;

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%' }}>
      {/* Header */}
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <span className="pres-pill">
            {t(
              viewMode === '3d' ? 'Slide 6.4 — Drone & Hardware (F450 Prototype)' : 'Slide 6.4b — Hardware Architecture',
              viewMode === '3d' ? 'स्लाइड 6.4 — ड्रोन और हार्डवेयर' : 'स्लाइड 6.4b — हार्डवेयर आर्किटेक्चर'
            )}
          </span>
          {viewMode === '3d' && (
            <button
              type="button"
              onClick={() => setReplayKey((k) => k + 1)}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 5,
                fontSize: '0.70rem',
                fontWeight: 700,
                padding: '4px 10px',
                borderRadius: 999,
                cursor: 'pointer',
                background: 'var(--surface-solid)',
                border: '1px solid var(--border-strong)',
                color: 'var(--accent)',
              }}
            >
              <RotateCcw size={11} /> Replay Callouts
            </button>
          )}
        </div>

        <AnimatedHeadline
          text={viewMode === '3d' ? 'F450 Scouting Drone (Drag to Inspect)' : 'F450 Hardware Architecture'}
          highlightWord={viewMode === '3d' ? 'Drone' : 'Architecture'}
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
        />
      </div>

      {/* Main Content (Keep 3D Viewer mounted so rotation angle is preserved!) */}
      <div style={{ flex: 1, minHeight: 0, position: 'relative', margin: '6px 0', display: 'flex', flexDirection: 'column' }}>
        {viewMode === 'architecture' && (
          <HardwareArchitectureDiagram reducedMotion={reducedMotion} onBack={() => setViewMode('3d')} />
        )}

        <div
          style={{
            display: viewMode === '3d' ? 'block' : 'none',
            flex: 1,
            minHeight: 0,
            position: 'relative',
            borderRadius: 16,
            background: 'var(--surface-solid)',
            border: '1px solid var(--border)',
            overflow: 'hidden',
          }}
        >
          {/* Central 3D Model */}
          <F450ModelViewer active={active} reducedMotion={reducedMotion} hidden={viewMode !== '3d'} />

          {/* SVG Leader Lines */}
          <svg
            viewBox="0 0 1000 500"
            preserveAspectRatio="none"
            style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none', zIndex: 2 }}
            aria-hidden="true"
          >
            {CALLOUTS.map((c) => {
              const vis = c.order < revealedCount;
              return (
                <g key={c.id} style={{ opacity: vis ? 0.9 : 0, transition: 'opacity 350ms ease' }}>
                  <line x1={c.from[0]} y1={c.from[1]} x2={c.to[0]} y2={c.to[1]} stroke={c.color} strokeWidth="1.6" strokeDasharray="4 3" />
                  <circle cx={c.to[0]} cy={c.to[1]} r="4.5" fill={c.color} />
                </g>
              );
            })}
          </svg>

          {/* Left 3 Callouts */}
          <div style={{ position: 'absolute', left: 16, top: '14%', bottom: '18%', width: 210, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', zIndex: 3, pointerEvents: 'none' }}>
            {leftList.map((c) => {
              const vis = c.order < revealedCount;
              return (
                <div
                  key={c.id}
                  style={{
                    padding: '9px 12px',
                    borderRadius: 11,
                    background: 'var(--bg-elevated)',
                    border: `1.5px solid ${c.color}`,
                    boxShadow: 'var(--shadow-sm)',
                    fontSize: '0.84rem',
                    fontWeight: 800,
                    color: 'var(--text)',
                    opacity: vis ? 1 : 0,
                    transform: vis ? 'translateX(0)' : 'translateX(-12px)',
                    transition: reducedMotion ? 'none' : 'opacity 360ms ease, transform 360ms ease',
                  }}
                >
                  {c.label}
                </div>
              );
            })}
          </div>

          {/* Right 3 Callouts */}
          <div style={{ position: 'absolute', right: 16, top: '14%', bottom: '18%', width: 230, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', zIndex: 3, pointerEvents: 'none' }}>
            {rightList.map((c) => {
              const vis = c.order < revealedCount;
              return (
                <div
                  key={c.id}
                  style={{
                    padding: '9px 12px',
                    borderRadius: 11,
                    background: 'var(--bg-elevated)',
                    border: `1.5px solid ${c.color}`,
                    boxShadow: 'var(--shadow-sm)',
                    fontSize: '0.84rem',
                    fontWeight: 800,
                    color: 'var(--text)',
                    opacity: vis ? 1 : 0,
                    transform: vis ? 'translateX(0)' : 'translateX(12px)',
                    transition: reducedMotion ? 'none' : 'opacity 360ms ease, transform 360ms ease',
                  }}
                >
                  {c.label}
                </div>
              );
            })}
          </div>

          {/* 7th Callout: Camera */}
          <div
            style={{
              position: 'absolute',
              left: '50%',
              bottom: 14,
              transform: 'translateX(-50%)',
              zIndex: 3,
              padding: '7px 14px',
              borderRadius: 999,
              background: 'var(--bg-elevated)',
              border: `1.5px solid ${cameraCallout.color}`,
              fontSize: '0.80rem',
              fontWeight: 800,
              color: cameraCallout.color,
              opacity: cameraCallout.order < revealedCount ? 1 : 0,
              transition: reducedMotion ? 'none' : 'opacity 360ms ease',
              pointerEvents: 'none',
            }}
          >
            {cameraCallout.label}
          </div>

          {/* Subtle View Hardware Architecture Button (Bottom Right) */}
          <button
            type="button"
            onClick={() => setViewMode('architecture')}
            style={{
              position: 'absolute',
              right: 14,
              bottom: 14,
              zIndex: 4,
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              padding: '6px 13px',
              borderRadius: 999,
              fontSize: '0.74rem',
              fontWeight: 700,
              cursor: 'pointer',
              background: 'rgba(108, 212, 130, 0.16)',
              border: '1.5px solid var(--ok)',
              color: 'var(--ok)',
            }}
          >
            <Cpu size={13} /> View Hardware Architecture
          </button>
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Slide 6.4: F450 prototype hardware (7 components); click 'View Hardware Architecture' for the block diagram."
      />
    </div>
  );
}
