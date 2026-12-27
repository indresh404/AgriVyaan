import React, { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { CheckCircle2, Droplets, RotateCcw, Search, Undo2 } from 'lucide-react';
import {
  dirText,
  findNearestTarget,
  isWebGLAvailable,
  screenArrowAngle,
  type TargetPoint,
} from '../mapGeometry';

const Map3DCanvas = lazy(() => import('./Map3DCanvas'));

interface GuideCategory {
  id: string;
  label: string;
  icon: string;
  color: string;
  pattern: string;
  arrival_text: string;
  action_text: string;
}

interface GuideData {
  config?: { arrival_radius_m?: number; max_targets_per_category?: number };
  ground?: {
    width_px?: number;
    height_px?: number;
    px_per_m?: number;
    origin_x_m?: number;
    origin_y_m?: number;
    frame?: { polygon_frame_m?: [number, number][] };
    polygon_frame_m?: [number, number][];
    cells?: { x_m: number; y_m: number; green_pct: number }[];
  };
  targets?: TargetPoint[];
  categories?: GuideCategory[];
}

interface LiveMapProps {
  active: boolean;
  mode: 'present' | 'ad';
  reducedMotion?: boolean;
}

export const LiveMap: React.FC<LiveMapProps> = ({ active, mode, reducedMotion = false }) => {
  const [data, setData] = useState<GuideData | null>(null);
  const [viewMode, setViewMode] = useState<'2d' | '3d'>('2d');
  const [webglOk] = useState<boolean>(() => isWebGLAvailable());
  const [activeCat, setActiveCat] = useState<string>('all');
  const [doneIds, setDoneIds] = useState<string[]>([]);
  const [cursorLocal, setCursorLocal] = useState<{ x: number; y: number } | null>(null);
  const [cursorPx, setCursorPx] = useState<{ x: number; y: number }>({ x: 180, y: 120 });
  const [hovering, setHovering] = useState<boolean>(false);
  const [ripples, setRipples] = useState<{ x: number; y: number; t: number; cat: string }[]>([]);
  const [statusMsg, setStatusMsg] = useState<string>('');

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const groundImgRef = useRef<HTMLImageElement | null>(null);
  const shellRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    fetch('/presentation/data/guide.json')
      .then((r) => r.json())
      .then((json: GuideData) => {
        if (cancelled) return;
        setData(json);
        const img = new Image();
        img.onload = () => {
          groundImgRef.current = img;
        };
        img.src = '/presentation/data/ground.webp';
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  // Limit to at most 2 targets per category
  const targets = useMemo(() => {
    const raw = data?.targets || [];
    const maxPerCat = data?.config?.max_targets_per_category || 2;
    const counts: Record<string, number> = {};
    return raw.filter((t) => {
      counts[t.category] = (counts[t.category] || 0) + 1;
      return counts[t.category] <= maxPerCat;
    });
  }, [data]);

  const categories = useMemo(() => {
    const raw = data?.categories || [];
    return raw.map((c) =>
      c.id === 'pest_damaged'
        ? { ...c, label: 'Possible damage (dark spots, not identified)' }
        : c,
    );
  }, [data]);

  const arrivalR = Number(data?.config?.arrival_radius_m || 3.0);

  const catTargets = useCallback(
    (cat: string) => targets.filter((t) => (cat === 'all' ? true : t.category === cat)),
    [targets],
  );

  const remaining = useCallback(
    (cat: string) => catTargets(cat).filter((t) => !doneIds.includes(t.id)),
    [catTargets, doneIds],
  );

  const nearest = useMemo(
    () => findNearestTarget(cursorLocal, remaining(activeCat), arrivalR),
    [cursorLocal, remaining, activeCat, arrivalR],
  );

  const arrivedTarget = nearest?.arrived ? nearest.target : null;
  const allDone = targets.length > 0 && remaining(activeCat).length === 0;

  const completeTarget = useCallback(
    (target: TargetPoint) => {
      setDoneIds((prev) => (prev.includes(target.id) ? prev : [...prev, target.id]));
      setRipples((prev) => [...prev, { x: target.x, y: target.y, t: performance.now(), cat: target.category }]);
      const cat = categories.find((c) => c.id === target.category);
      setStatusMsg(cat?.action_text || 'Marked complete');
    },
    [categories],
  );

  // Scripted cursor path during auto-play mode
  useEffect(() => {
    if (mode !== 'ad' || !active || reducedMotion || targets.length === 0) return;
    let stepIdx = 0;
    const timer = window.setInterval(() => {
      const rem = remaining(activeCat);
      if (rem.length === 0) return;
      const t = rem[stepIdx % rem.length];
      setHovering(true);
      setCursorLocal({ x: t.x, y: t.y });
      const g = data?.ground;
      const canvas = canvasRef.current;
      if (g && canvas) {
        const ppm = g.px_per_m || 20;
        const w = canvas.width;
        const h = canvas.height;
        const gw = g.width_px || 811;
        const gh = g.height_px || 624;
        const scale = Math.min(w / gw, h / gh);
        const ox = (w - gw * scale) / 2;
        const oy = (h - gh * scale) / 2;
        const px = ox + ((t.x - (g.origin_x_m || 0)) * ppm) * scale;
        const py = oy + (gh - (t.y - (g.origin_y_m || 0)) * ppm) * scale;
        setCursorPx({ x: px, y: py });
      }
      window.setTimeout(() => completeTarget(t), 700);
      stepIdx++;
    }, 2200);
    return () => window.clearInterval(timer);
  }, [mode, active, reducedMotion, targets.length, remaining, activeCat, data, completeTarget]);

  // 2D Canvas render loop
  useEffect(() => {
    if (viewMode !== '2d' || !active) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let raf = 0;
    const draw = () => {
      const host = shellRef.current;
      if (host) {
        const rect = host.getBoundingClientRect();
        if (canvas.width !== Math.round(rect.width) || canvas.height !== Math.round(rect.height)) {
          canvas.width = Math.max(320, Math.round(rect.width));
          canvas.height = Math.max(220, Math.round(rect.height));
        }
      }
      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      const g = data?.ground;
      const gw = g?.width_px || 811;
      const gh = g?.height_px || 624;
      const ppm = g?.px_per_m || 20;
      const originX = g?.origin_x_m || 0;
      const originY = g?.origin_y_m || 0;
      const scale = Math.min(w / gw, h / gh);
      const ox = (w - gw * scale) / 2;
      const oy = (h - gh * scale) / 2;

      const toCanvas = (mx: number, my: number): [number, number] => [
        ox + ((mx - originX) * ppm) * scale,
        oy + (gh - (my - originY) * ppm) * scale,
      ];

      if (groundImgRef.current) {
        ctx.drawImage(groundImgRef.current, ox, oy, gw * scale, gh * scale);
      }

      const poly = g?.polygon_frame_m || g?.frame?.polygon_frame_m;
      if (poly && poly.length >= 3) {
        ctx.beginPath();
        poly.forEach(([px, py], i) => {
          const [cx, cy] = toCanvas(px, py);
          if (i === 0) ctx.moveTo(cx, cy);
          else ctx.lineTo(cx, cy);
        });
        ctx.closePath();
        ctx.strokeStyle = 'rgba(255,255,255,0.68)';
        ctx.lineWidth = 1.6;
        ctx.stroke();
      }

      if (arrivedTarget) {
        const [ax, ay] = toCanvas(arrivedTarget.x, arrivedTarget.y);
        ctx.beginPath();
        ctx.arc(ax, ay, Math.max(16, arrivedTarget.radius_m * ppm * scale), 0, Math.PI * 2);
        ctx.strokeStyle = 'rgba(108, 212, 130, 0.9)';
        ctx.lineWidth = 2.6;
        ctx.stroke();
      }

      const now = performance.now();
      for (const t of targets) {
        if (!doneIds.includes(t.id)) continue;
        const [tx, ty] = toCanvas(t.x, t.y);
        ctx.beginPath();
        ctx.arc(tx, ty, 11, 0, Math.PI * 2);
        ctx.fillStyle = t.category === 'water_needed' ? 'rgba(59,143,217,0.45)' : 'rgba(108,212,130,0.45)';
        ctx.fill();
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 1.6;
        ctx.stroke();
      }

      for (const rp of ripples) {
        const age = (now - rp.t) / 1000;
        if (age > 1.3 || reducedMotion) continue;
        const [rx, ry] = toCanvas(rp.x, rp.y);
        ctx.beginPath();
        ctx.arc(rx, ry, 10 + age * 26, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(91,184,245,${Math.max(0, 1 - age / 1.3)})`;
        ctx.lineWidth = 2;
        ctx.stroke();
      }

      ctx.fillStyle = 'rgba(243,247,242,0.9)';
      ctx.font = 'bold 11px Inter, sans-serif';
      ctx.fillText('N ↑', w - 34, 22);
      const barPx = 5 * ppm * scale;
      ctx.fillRect(14, h - 16, barPx, 2.5);
      ctx.fillText('5 m', 14, h - 22);

      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [viewMode, active, data, arrivedTarget, targets, doneIds, ripples, reducedMotion]);

  const handlePointerMove = (clientX: number, clientY: number) => {
    const canvas = canvasRef.current;
    const g = data?.ground;
    if (!canvas || !g) return;
    const rect = canvas.getBoundingClientRect();
    const px = clientX - rect.left;
    const py = clientY - rect.top;
    setCursorPx({ x: px, y: py });
    setHovering(true);

    const w = canvas.width;
    const h = canvas.height;
    const gw = g.width_px || 811;
    const gh = g.height_px || 624;
    const ppm = g.px_per_m || 20;
    const scale = Math.min(w / gw, h / gh);
    const ox = (w - gw * scale) / 2;
    const oy = (h - gh * scale) / 2;
    const mx = (px - ox) / (ppm * scale) + (g.origin_x_m || 0);
    const my = (gh - (py - oy) / scale) / ppm + (g.origin_y_m || 0);
    setCursorLocal({ x: mx, y: my });
  };

  const arrowDeg = nearest
    ? screenArrowAngle(cursorLocal?.x || 0, cursorLocal?.y || 0, nearest.target.x, nearest.target.y)
    : 0;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%' }}>
      {/* Category & View Controls */}
      <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          <button
            type="button"
            onClick={() => setActiveCat('all')}
            className="pres-pill"
            style={{
              cursor: 'pointer',
              background: activeCat === 'all' ? 'var(--accent)' : 'var(--surface)',
              color: activeCat === 'all' ? 'var(--accent-contrast)' : 'var(--text)',
            }}
          >
            All ({targets.length})
          </button>
          {categories.map((c) => {
            const Icon = c.icon === 'water' ? Droplets : c.icon === 'leaf' ? CheckCircle2 : Search;
            return (
              <button
                key={c.id}
                type="button"
                onClick={() => setActiveCat(c.id)}
                className="pres-pill"
                style={{
                  cursor: 'pointer',
                  borderColor: activeCat === c.id ? c.color : 'var(--border)',
                  background: activeCat === c.id ? c.color : 'var(--surface)',
                  color: activeCat === c.id ? '#ffffff' : 'var(--text)',
                }}
              >
                <Icon size={13} aria-hidden="true" />
                <span>{c.label}</span>
              </button>
            );
          })}
        </div>

        <div style={{ display: 'flex', gap: 6 }}>
          <button
            type="button"
            onClick={() => setDoneIds((prev) => prev.slice(0, -1))}
            disabled={doneIds.length === 0}
            className="pres-pill"
            style={{ cursor: 'pointer', opacity: doneIds.length === 0 ? 0.4 : 1 }}
            aria-label="Undo last check"
          >
            <Undo2 size={13} aria-hidden="true" /> Undo
          </button>
          <button
            type="button"
            onClick={() => {
              setDoneIds([]);
              setStatusMsg('');
            }}
            className="pres-pill"
            style={{ cursor: 'pointer' }}
            aria-label="Reset all checks"
          >
            <RotateCcw size={13} aria-hidden="true" /> Reset
          </button>
          {webglOk && (
            <button
              type="button"
              onClick={() => setViewMode((v) => (v === '2d' ? '3d' : '2d'))}
              className="pres-pill cool"
              style={{ cursor: 'pointer' }}
            >
              {viewMode === '2d' ? '3D view' : '2D map'}
            </button>
          )}
        </div>
      </div>

      {/* Map Canvas / 3D Container */}
      <div
        ref={shellRef}
        tabIndex={0}
        aria-label="Interactive crop walk-through map. Move pointer or use arrow keys to walk to targets, press Enter to mark checked."
        onKeyDown={(e) => {
          const stepM = 2.0;
          const base = cursorLocal || { x: 8, y: -12 };
          if (e.key === 'ArrowUp') { e.preventDefault(); setHovering(true); setCursorLocal({ x: base.x, y: base.y + stepM }); }
          else if (e.key === 'ArrowDown') { e.preventDefault(); setHovering(true); setCursorLocal({ x: base.x, y: base.y - stepM }); }
          else if (e.key === 'ArrowLeft') { e.preventDefault(); setHovering(true); setCursorLocal({ x: base.x - stepM, y: base.y }); }
          else if (e.key === 'ArrowRight') { e.preventDefault(); setHovering(true); setCursorLocal({ x: base.x + stepM, y: base.y }); }
          else if ((e.key === 'Enter' || e.key === ' ') && arrivedTarget) {
            e.preventDefault();
            completeTarget(arrivedTarget);
          }
        }}
        onMouseMove={(e) => handlePointerMove(e.clientX, e.clientY)}
        onMouseLeave={() => setHovering(false)}
        onTouchMove={(e) => {
          const touch = e.touches[0];
          if (touch) handlePointerMove(touch.clientX, touch.clientY);
        }}
        onClick={() => {
          if (arrivedTarget) completeTarget(arrivedTarget);
        }}
        style={{
          position: 'relative',
          flex: 1,
          minHeight: 280,
          borderRadius: 14,
          overflow: 'hidden',
          border: '1px solid var(--border)',
          background: '#0b140e',
          cursor: viewMode === '2d' ? 'crosshair' : 'grab',
        }}
      >
        {viewMode === '2d' ? (
          <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} />
        ) : (
          <Suspense fallback={<div style={{ padding: 20, color: 'var(--muted)' }}>Loading 3D view…</div>}>
            <Map3DCanvas
              active={active && viewMode === '3d'}
              widthPx={data?.ground?.width_px || 811}
              heightPx={data?.ground?.height_px || 624}
              pxPerM={data?.ground?.px_per_m || 20}
              originXM={data?.ground?.origin_x_m || 0}
              originYM={data?.ground?.origin_y_m || 0}
              cells={data?.ground?.cells || []}
              onFallback2D={() => setViewMode('2d')}
            />
          </Suspense>
        )}

        {/* Floating Phone UI following cursor */}
        {viewMode === '2d' && hovering && nearest && !allDone && (
          <div
            className="pres-glass"
            style={{
              position: 'absolute',
              left: Math.min(Math.max(12, cursorPx.x + 18), (shellRef.current?.clientWidth || 500) - 210),
              top: Math.min(Math.max(12, cursorPx.y - 24), (shellRef.current?.clientHeight || 320) - 108),
              width: 196,
              padding: '9px 11px',
              pointerEvents: 'none',
              fontSize: '0.76rem',
              borderColor: arrivedTarget ? 'var(--ok)' : 'var(--border-strong)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span
                style={{
                  display: 'inline-block',
                  transform: `rotate(${Math.round(arrowDeg)}deg)`,
                  fontWeight: 800,
                  color: 'var(--accent)',
                  fontSize: '1rem',
                }}
              >
                ↑
              </span>
              <div>
                <div style={{ fontWeight: 700 }}>
                  {arrivedTarget ? 'Arrived — click to mark' : dirText(nearest.bearing)}
                </div>
                <div className="tabular-nums" style={{ color: 'var(--muted)', fontSize: '0.7rem' }}>
                  approximate position about {Math.round(nearest.distance)} m
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Completion summary */}
        {allDone && (
          <div
            className="pres-glass"
            style={{
              position: 'absolute',
              right: 14,
              top: 14,
              padding: '10px 14px',
              borderColor: 'var(--ok)',
              fontSize: '0.82rem',
            }}
          >
            <strong>All {catTargets(activeCat).length} targets checked.</strong> Click Reset to walk again.
          </div>
        )}
      </div>

      {statusMsg && (
        <div style={{ fontSize: '0.78rem', color: 'var(--accent)', fontWeight: 600 }}>
          Last action: {statusMsg} (on-screen task tick only)
        </div>
      )}
    </div>
  );
};
