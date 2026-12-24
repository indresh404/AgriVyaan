import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as THREE from 'three';

interface GuideTarget {
  id: string;
  category: string;
  x: number;
  y: number;
  radius_m: number;
  position_error_m?: number;
  plain_text?: string;
  photo?: string;
  polygon_frame_m?: [number, number][];
}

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
  config?: { arrival_radius_m?: number; arrow_ease?: number; phone_offset_px?: number };
  ground?: {
    image?: string;
    width_px?: number;
    height_px?: number;
    px_per_m?: number;
    origin_x_m?: number;
    origin_y_m?: number;
    approximate?: boolean;
    frame?: { polygon_frame_m?: [number, number][] };
    cells?: { x_m: number; y_m: number; green_pct: number; dry_pct: number; soil_pct: number }[];
  };
  targets?: GuideTarget[];
  categories?: GuideCategory[];
}

interface LiveMapProps {
  active: boolean;
  mode: 'present' | 'ad';
  reducedMotion?: boolean;
}

function distM(ax: number, ay: number, bx: number, by: number): number {
  return Math.hypot(bx - ax, by - ay);
}

function bearingDeg(ax: number, ay: number, bx: number, by: number): number {
  return ((Math.atan2(bx - ax, by - ay) * 180) / Math.PI + 360) % 360;
}

function dirText(b: number): string {
  const dirs: [number, string][] = [
    [0, 'north'], [45, 'north-east'], [90, 'east'], [135, 'south-east'],
    [180, 'south'], [225, 'south-west'], [270, 'west'], [315, 'north-west'], [360, 'north'],
  ];
  let best = dirs[0];
  let bestD = 999;
  for (const d of dirs) {
    const diff = Math.min(Math.abs(b - d[0]), 360 - Math.abs(b - d[0]));
    if (diff < bestD) { bestD = diff; best = d; }
  }
  return `Go ${best[1]}`;
}

export const LiveMap: React.FC<LiveMapProps> = ({ active, mode, reducedMotion = false }) => {
  const [data, setData] = useState<GuideData | null>(null);
  const [viewMode, setViewMode] = useState<'2d' | '3d'>('2d');
  const [activeCat, setActiveCat] = useState<string>('all');
  const [doneIds, setDoneIds] = useState<string[]>([]);
  const [cursorLocal, setCursorLocal] = useState<{ x: number; y: number } | null>(null);
  const [cursorPx, setCursorPx] = useState<{ x: number; y: number }>({ x: 180, y: 120 });
  const [hovering, setHovering] = useState<boolean>(false);
  const [ripples, setRipples] = useState<{ x: number; y: number; t: number; cat: string }[]>([]);
  const [statusMsg, setStatusMsg] = useState<string>('');

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const threeHostRef = useRef<HTMLDivElement>(null);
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
      .catch(() => { /* offline or missing */ });
    return () => { cancelled = true; };
  }, []);

  const targets = data?.targets || [];
  const categories = data?.categories || [];
  const arrivalR = Number(data?.config?.arrival_radius_m || 3.0);

  const catTargets = useCallback(
    (cat: string) => targets.filter((t) => (cat === 'all' ? true : t.category === cat)),
    [targets]
  );

  const remaining = useCallback(
    (cat: string) => catTargets(cat).filter((t) => !doneIds.includes(t.id)),
    [catTargets, doneIds]
  );

  const nearest = (() => {
    if (!cursorLocal) return null;
    const rem = remaining(activeCat);
    let best: GuideTarget | null = null;
    let bestD = Infinity;
    for (const t of rem) {
      const d = distM(cursorLocal.x, cursorLocal.y, t.x, t.y);
      if (d < bestD) { bestD = d; best = t; }
    }
    return best ? { target: best, distance: bestD, bearing: bearingDeg(cursorLocal.x, cursorLocal.y, best.x, best.y) } : null;
  })();

  const arrivedTarget = (() => {
    if (!nearest) return null;
    const r = Math.max(arrivalR, Number(nearest.target.radius_m || 0));
    return nearest.distance <= r ? nearest.target : null;
  })();

  const triggerAction = useCallback(
    (t: GuideTarget) => {
      if (doneIds.includes(t.id)) return;
      setDoneIds((prev) => [...prev, t.id]);
      setRipples((prev) => [...prev, { x: t.x, y: t.y, t: performance.now(), cat: t.category }]);
      setStatusMsg('Done. Next place.');
    },
    [doneIds]
  );

  // Automatic scripted walk in 'ad' mode
  useEffect(() => {
    if (!active || mode !== 'ad' || !data || targets.length === 0) return;
    setDoneIds([]);
    setActiveCat('water_needed');
    const target = targets.find((t) => t.category === 'water_needed') || targets[0];
    if (!target) return;

    const startX = (data.ground?.origin_x_m || 0) + 2;
    const startY = (data.ground?.origin_y_m || 15) - 2;
    let frame = 0;
    const total = 180;
    let acted = false;
    let raf = 0;

    const stepWalk = () => {
      frame++;
      const p = Math.min(1, frame / total);
      const ease = 1 - Math.pow(1 - p, 3);
      const curX = startX + (target.x - startX) * ease;
      const curY = startY + (target.y - startY) * ease;
      setCursorLocal({ x: curX, y: curY });
      setHovering(true);
      const shell = shellRef.current;
      if (shell && data.ground) {
        const ppm = data.ground.px_per_m || 20;
        const imgW = (data.ground.width_px || 600);
        const imgH = (data.ground.height_px || 400);
        const sx = (curX - (data.ground.origin_x_m || 0)) * ppm;
        const sy = ((data.ground.origin_y_m || 0) - curY) * ppm;
        setCursorPx({
          x: (sx / imgW) * shell.clientWidth,
          y: (sy / imgH) * shell.clientHeight,
        });
      }
      if (p >= 1 && !acted) {
        acted = true;
        setTimeout(() => triggerAction(target), 450);
      }
      if (frame < total + 40) {
        raf = requestAnimationFrame(stepWalk);
      }
    };
    raf = requestAnimationFrame(stepWalk);
    return () => cancelAnimationFrame(raf);
  }, [active, mode, data, targets, triggerAction]);

  // 2D Canvas render
  useEffect(() => {
    if (viewMode !== '2d' || !active) return;
    const canvas = canvasRef.current;
    const g = data?.ground;
    if (!canvas || !g) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let raf = 0;
    const draw = () => {
      const w = canvas.clientWidth || 640;
      const h = canvas.clientHeight || 360;
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = '#1b1712';
      ctx.fillRect(0, 0, w, h);

      const img = groundImgRef.current;
      const imgW = g.width_px || img?.width || 600;
      const imgH = g.height_px || img?.height || 400;
      const scale = Math.min((w - 24) / imgW, (h - 24) / imgH);
      const offX = (w - imgW * scale) / 2;
      const offY = (h - imgH * scale) / 2;

      if (img && img.complete) {
        ctx.drawImage(img, offX, offY, imgW * scale, imgH * scale);
      }

      const ppm = g.px_per_m || 20;
      const ox = g.origin_x_m || 0;
      const oy = g.origin_y_m || 0;
      const toCanvas = (xm: number, ym: number) => [
        offX + (xm - ox) * ppm * scale,
        offY + (oy - ym) * ppm * scale,
      ];

      // Thin boundary line only
      const poly = g.frame?.polygon_frame_m || [];
      if (poly.length >= 3) {
        ctx.beginPath();
        poly.forEach((pt, i) => {
          const [px, py] = toCanvas(pt[0], pt[1]);
          if (i === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        });
        ctx.closePath();
        ctx.strokeStyle = 'rgba(243,247,242,0.55)';
        ctx.lineWidth = 1.5;
        ctx.stroke();
      }

      // Soft arrival ring only when arrived
      if (arrivedTarget) {
        const [ax, ay] = toCanvas(arrivedTarget.x, arrivedTarget.y);
        ctx.beginPath();
        ctx.arc(ax, ay, Math.max(16, arrivedTarget.radius_m * ppm * scale), 0, Math.PI * 2);
        ctx.strokeStyle = 'rgba(116, 217, 135, 0.85)';
        ctx.lineWidth = 2.5;
        ctx.stroke();
      }

      // Completed marks & water ripples
      const now = performance.now();
      for (const t of targets) {
        if (!doneIds.includes(t.id)) continue;
        const [tx, ty] = toCanvas(t.x, t.y);
        ctx.beginPath();
        ctx.arc(tx, ty, 12, 0, Math.PI * 2);
        ctx.fillStyle = t.category === 'water_needed' ? 'rgba(59,130,246,0.38)' : 'rgba(116,217,135,0.35)';
        ctx.fill();
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 1.5;
        ctx.stroke();
      }

      for (const rp of ripples) {
        const age = (now - rp.t) / 1000;
        if (age > 1.4 || reducedMotion) continue;
        const [rx, ry] = toCanvas(rp.x, rp.y);
        ctx.beginPath();
        ctx.arc(rx, ry, 10 + age * 28, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(91,184,245,${Math.max(0, 1 - age / 1.4)})`;
        ctx.lineWidth = 2;
        ctx.stroke();
      }

      // North arrow & 5m scale bar
      ctx.fillStyle = 'rgba(243,247,242,0.85)';
      ctx.font = 'bold 11px Inter, sans-serif';
      ctx.fillText('N ↑', w - 34, 24);
      const barPx = 5 * ppm * scale;
      ctx.fillRect(16, h - 18, barPx, 2.5);
      ctx.fillText('5 m', 16, h - 23);

      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [viewMode, active, data, arrivedTarget, targets, doneIds, ripples, reducedMotion]);

  // 3D WebGL view
  useEffect(() => {
    if (viewMode !== '3d' || !active) return;
    const host = threeHostRef.current;
    const g = data?.ground;
    if (!host || !g) return;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      setViewMode('2d');
      return;
    }

    const w = host.clientWidth || 640;
    const h = host.clientHeight || 360;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h);
    host.innerHTML = '';
    host.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, w / h, 0.1, 200);
    const span = 28;
    camera.position.set(0, span * 0.7, span * 0.85);
    camera.lookAt(0, 0, 0);

    scene.add(new THREE.AmbientLight(0xffffff, 0.85));
    const dir = new THREE.DirectionalLight(0xfff5dc, 0.9);
    dir.position.set(10, 18, 12);
    scene.add(dir);

    const texLoader = new THREE.TextureLoader();
    const tex = texLoader.load('/presentation/data/ground.webp');
    const planeW = (g.width_px || 600) / (g.px_per_m || 20);
    const planeH = (g.height_px || 400) / (g.px_per_m || 20);
    const groundGeo = new THREE.PlaneGeometry(planeW, planeH);
    const groundMat = new THREE.MeshLambertMaterial({ map: tex });
    const groundMesh = new THREE.Mesh(groundGeo, groundMat);
    groundMesh.rotation.x = -Math.PI / 2;
    scene.add(groundMesh);

    // Illustrative plants scaled from measured green cover
    const cells = g.cells || [];
    const maxPlants = Math.min(2000, cells.length * 4);
    if (maxPlants > 0) {
      const pGeo = new THREE.ConeGeometry(0.22, 0.42, 5);
      const pMat = new THREE.MeshLambertMaterial({ color: 0x52b862 });
      const inst = new THREE.InstancedMesh(pGeo, pMat, maxPlants);
      const helper = new THREE.Object3D();
      const ox = g.origin_x_m || 0;
      const oy = g.origin_y_m || 0;
      let idx = 0;
      for (const c of cells) {
        if (idx >= maxPlants) break;
        const green = Math.max(0.15, (c.green_pct || 40) / 100);
        const lx = c.x_m - ox - planeW / 2;
        const lz = (oy - c.y_m) - planeH / 2;
        helper.position.set(lx, 0.2, lz);
        helper.scale.setScalar(0.5 + green * 0.8);
        helper.updateMatrix();
        inst.setMatrixAt(idx, helper.matrix);
        idx++;
      }
      inst.count = idx;
      inst.instanceMatrix.needsUpdate = true;
      scene.add(inst);
    }

    let raf = 0;
    const renderLoop = () => {
      if (!document.hidden) {
        renderer?.render(scene, camera);
      }
      raf = requestAnimationFrame(renderLoop);
    };
    raf = requestAnimationFrame(renderLoop);

    return () => {
      cancelAnimationFrame(raf);
      groundGeo.dispose();
      groundMat.dispose();
      tex.dispose();
      renderer?.dispose();
      host.innerHTML = '';
    };
  }, [viewMode, active, data]);

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (mode === 'ad') return;
    const shell = shellRef.current;
    const g = data?.ground;
    if (!shell || !g) return;
    const rect = shell.getBoundingClientRect();
    const px = e.clientX - rect.left;
    const py = e.clientY - rect.top;
    setCursorPx({ x: px, y: py });
    setHovering(true);

    const imgW = g.width_px || 600;
    const imgH = g.height_px || 400;
    const scale = Math.min((rect.width - 24) / imgW, (rect.height - 24) / imgH);
    const offX = (rect.width - imgW * scale) / 2;
    const offY = (rect.height - imgH * scale) / 2;
    const sx = (px - offX) / scale;
    const sy = (py - offY) / scale;
    const ppm = g.px_per_m || 20;
    setCursorLocal({
      x: (g.origin_x_m || 0) + sx / ppm,
      y: (g.origin_y_m || 0) - sy / ppm,
    });
  };

  const handleMapClick = () => {
    if (arrivedTarget) {
      triggerAction(arrivedTarget);
    } else if (nearest) {
      setStatusMsg('Move closer to the place first');
    }
  };

  const activeCatMeta = categories.find((c) => c.id === activeCat);
  const arrowCssDeg = nearest ? ((90 - nearest.bearing) % 360 + 360) % 360 : 0;
  const totalInCat = catTargets(activeCat).length;
  const doneInCat = catTargets(activeCat).filter((t) => doneIds.includes(t.id)).length;

  return (
    <div className="flex flex-col gap-2.5 h-full">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setViewMode('2d')}
            className={`px-2.5 py-1 rounded-lg text-xs font-semibold border ${
              viewMode === '2d' ? 'bg-[var(--pres-accent)] text-[#08120c] border-transparent' : 'border-[var(--pres-border)] text-[var(--pres-text-muted)]'
            }`}
          >
            2D
          </button>
          <button
            type="button"
            onClick={() => setViewMode('3d')}
            className={`px-2.5 py-1 rounded-lg text-xs font-semibold border ${
              viewMode === '3d' ? 'bg-[var(--pres-accent)] text-[#08120c] border-transparent' : 'border-[var(--pres-border)] text-[var(--pres-text-muted)]'
            }`}
          >
            3D
          </button>
          <span className="w-px h-4 bg-[var(--pres-border)] mx-1" />
          <button
            type="button"
            onClick={() => setActiveCat('all')}
            className={`px-2.5 py-1 rounded-lg text-xs font-semibold border ${
              activeCat === 'all' ? 'bg-white/20 text-white border-[var(--pres-border-strong)]' : 'border-[var(--pres-border)] text-[var(--pres-text-muted)]'
            }`}
          >
            All ({targets.length})
          </button>
          {categories.map((cat) => {
            const cnt = catTargets(cat.id).length;
            const rem = remaining(cat.id).length;
            const isDone = cnt > 0 && rem === 0;
            return (
              <button
                key={cat.id}
                type="button"
                disabled={cnt === 0}
                onClick={() => setActiveCat(cat.id)}
                title={cnt === 0 ? 'None found in this survey' : cat.label}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold border inline-flex items-center gap-1.5 ${
                  cnt === 0
                    ? 'opacity-40 cursor-not-allowed border-[var(--pres-border)] text-[var(--pres-text-subtle)]'
                    : activeCat === cat.id
                    ? 'bg-white/20 text-white border-[var(--pres-border-strong)]'
                    : 'border-[var(--pres-border)] text-[var(--pres-text-muted)]'
                }`}
              >
                <span style={{ color: cat.color }}>{cat.icon}</span>
                <span>{cat.label}</span>
                <span className="tabular-nums">{cnt}</span>
                {isDone && <span className="text-[var(--pres-accent)]">✓</span>}
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => { setDoneIds([]); setStatusMsg(''); }}
            className="px-2.5 py-1 rounded-lg text-xs border border-[var(--pres-border)] text-[var(--pres-text-muted)] hover:text-white"
          >
            Reset
          </button>
          <button
            type="button"
            onClick={() => setDoneIds((prev) => prev.slice(0, -1))}
            className="px-2.5 py-1 rounded-lg text-xs border border-[var(--pres-border)] text-[var(--pres-text-muted)] hover:text-white"
          >
            Undo
          </button>
        </div>
      </div>

      {/* Map Viewport */}
      <div
        ref={shellRef}
        onPointerMove={handlePointerMove}
        onPointerLeave={() => setHovering(false)}
        onClick={handleMapClick}
        className="relative flex-1 min-h-[260px] rounded-xl overflow-hidden border border-[var(--pres-border)] bg-[#1b1712] cursor-crosshair"
      >
        {viewMode === '2d' ? (
          <canvas ref={canvasRef} className="w-full h-full block" />
        ) : (
          <div ref={threeHostRef} className="w-full h-full" />
        )}

        {/* Hover Phone Overlay */}
        {hovering && (
          <div
            className="pointer-events-none absolute w-[132px] rounded-2xl border-2 border-white/25 bg-[#0a140e]/92 backdrop-blur-md p-2.5 text-center shadow-2xl flex flex-col items-center gap-1.5"
            style={{
              left: `${Math.min((shellRef.current?.clientWidth || 600) - 148, cursorPx.x + 22)}px`,
              top: `${Math.min((shellRef.current?.clientHeight || 340) - 220, cursorPx.y + 18)}px`,
              transition: reducedMotion ? 'none' : 'left 0.08s linear, top 0.08s linear',
            }}
          >
            <div className="w-8 h-1 rounded-full bg-white/20 mb-0.5" />
            <div className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-white/10 text-[var(--pres-accent)] truncate max-w-full">
              {activeCatMeta?.label || 'All places'}
            </div>
            {nearest ? (
              <>
                <svg
                  viewBox="0 0 40 40"
                  className="w-10 h-10 my-0.5"
                  style={{ transform: `rotate(${arrowCssDeg}deg)`, transition: reducedMotion ? 'none' : 'transform 0.12s ease-out' }}
                >
                  <path d="M8 20 L30 20 M22 12 L30 20 L22 28" fill="none" stroke="#74d987" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
                <div className="text-base font-bold tabular-nums text-white leading-none">
                  {Math.round(nearest.distance)} m
                </div>
                <div className="text-[11px] text-[var(--pres-accent-warm)] leading-tight">
                  {arrivedTarget
                    ? (categories.find((c) => c.id === arrivedTarget.category)?.arrival_text || 'You are here. Click to act.')
                    : statusMsg || dirText(nearest.bearing)}
                </div>
              </>
            ) : (
              <div className="text-[11px] text-[var(--pres-accent)] py-4">
                All places done ({doneInCat}/{totalInCat})
              </div>
            )}
            <div className="text-[10px] text-[var(--pres-text-subtle)] mt-auto pt-1 border-t border-white/10 w-full flex justify-between">
              <span>{doneInCat}/{totalInCat}</span>
              <span>N ↑</span>
            </div>
          </div>
        )}
      </div>

      <p className="text-[11px] text-[var(--pres-text-subtle)] m-0">
        Ground image is the real survey photo; plants in 3D are illustrative; ground is flat. Task clicks are on-screen ticks only.
      </p>
    </div>
  );
};
