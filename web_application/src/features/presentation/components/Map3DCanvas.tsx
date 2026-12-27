import React, { useEffect, useRef } from 'react';
import * as THREE from 'three';

interface Map3DCanvasProps {
  active: boolean;
  widthPx: number;
  heightPx: number;
  pxPerM: number;
  originXM: number;
  originYM: number;
  cells: { x_m: number; y_m: number; green_pct: number }[];
  onFallback2D: () => void;
}

export const Map3DCanvas: React.FC<Map3DCanvasProps> = ({
  active,
  widthPx,
  heightPx,
  pxPerM,
  originXM,
  originYM,
  cells,
  onFallback2D,
}) => {
  const hostRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!active) return;
    const host = hostRef.current;
    if (!host) return;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      onFallback2D();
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
    const planeW = widthPx / pxPerM;
    const planeH = heightPx / pxPerM;
    const groundGeo = new THREE.PlaneGeometry(planeW, planeH);
    const groundMat = new THREE.MeshLambertMaterial({ map: tex });
    const groundMesh = new THREE.Mesh(groundGeo, groundMat);
    groundMesh.rotation.x = -Math.PI / 2;
    scene.add(groundMesh);

    const maxPlants = Math.min(1800, cells.length * 4);
    let inst: THREE.InstancedMesh | null = null;
    let pGeo: THREE.ConeGeometry | null = null;
    let pMat: THREE.MeshLambertMaterial | null = null;

    if (maxPlants > 0) {
      pGeo = new THREE.ConeGeometry(0.22, 0.42, 5);
      pMat = new THREE.MeshLambertMaterial({ color: 0x52b862 });
      inst = new THREE.InstancedMesh(pGeo, pMat, maxPlants);
      const helper = new THREE.Object3D();
      let idx = 0;
      for (const c of cells) {
        const count = Math.max(1, Math.round((c.green_pct / 100) * 4));
        for (let k = 0; k < count && idx < maxPlants; k++) {
          const jx = ((idx * 37) % 10 - 5) * 0.14;
          const jz = ((idx * 53) % 10 - 5) * 0.14;
          const wx = c.x_m - originXM - planeW / 2 + jx;
          const wz = -(c.y_m - originYM) - planeH / 2 + jz;
          const scaleY = 0.6 + (c.green_pct / 100) * 0.8;
          helper.position.set(wx, 0.2 * scaleY, wz);
          helper.scale.set(1, scaleY, 1);
          helper.updateMatrix();
          inst.setMatrixAt(idx++, helper.matrix);
        }
      }
      inst.count = idx;
      scene.add(inst);
    }

    let raf = 0;
    let angle = 0;
    const tick = () => {
      angle += 0.0025;
      camera.position.x = Math.sin(angle) * span * 0.72;
      camera.position.z = Math.cos(angle) * span * 0.82;
      camera.lookAt(0, 0, 0);
      renderer?.render(scene, camera);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    return () => {
      cancelAnimationFrame(raf);
      groundGeo.dispose();
      groundMat.dispose();
      tex.dispose();
      pGeo?.dispose();
      pMat?.dispose();
      renderer?.dispose();
      host.innerHTML = '';
    };
  }, [active, widthPx, heightPx, pxPerM, originXM, originYM, cells, onFallback2D]);

  return (
    <div
      ref={hostRef}
      style={{ width: '100%', height: '100%', minHeight: 280 }}
      aria-label="3D view with illustrative plants scaled from measured green cover"
    />
  );
};

export default Map3DCanvas;
