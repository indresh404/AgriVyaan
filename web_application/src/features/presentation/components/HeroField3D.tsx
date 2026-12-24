import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';

interface HeroField3DProps {
  active: boolean;
  reducedMotion?: boolean;
}

export const HeroField3D: React.FC<HeroField3DProps> = ({ active, reducedMotion = false }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [fallback, setFallback] = useState<boolean>(false);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || !active) return;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
    } catch {
      setFallback(true);
      return;
    }

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    renderer.setPixelRatio(dpr);
    renderer.setSize(el.clientWidth || 640, el.clientHeight || 360);
    el.innerHTML = '';
    el.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, (el.clientWidth || 640) / (el.clientHeight || 360), 0.1, 100);
    camera.position.set(0, 7.5, 11.5);
    camera.lookAt(0, 0, 0);

    const amb = new THREE.AmbientLight(0xdff5e3, 0.75);
    const dir = new THREE.DirectionalLight(0xfff1d0, 1.1);
    dir.position.set(6, 12, 8);
    scene.add(amb, dir);

    // Ground plane
    const groundGeo = new THREE.PlaneGeometry(18, 12);
    const groundMat = new THREE.MeshLambertMaterial({ color: 0x261d14 });
    const ground = new THREE.Mesh(groundGeo, groundMat);
    ground.rotation.x = -Math.PI / 2;
    scene.add(ground);

    // Instanced potato plants along rows
    const rows = 9;
    const cols = 24;
    const count = rows * cols;
    const plantGeo = new THREE.ConeGeometry(0.24, 0.45, 6);
    const plantMat = new THREE.MeshLambertMaterial({ color: 0x4ca85a });
    const plants = new THREE.InstancedMesh(plantGeo, plantMat, count);
    const plantMatrixHelper = new THREE.Object3D();
    const cHealthy = new THREE.Color(0x52b862);
    const cWeak = new THREE.Color(0xb89648);
    let idx = 0;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const x = -8.0 + (c / (cols - 1)) * 16.0;
        const z = -4.5 + (r / (rows - 1)) * 9.0;
        const isWeakPatch = x > 1.5 && x < 5.2 && z > -1.5 && z < 2.0;
        plantMatrixHelper.position.set(x, 0.22, z);
        const s = isWeakPatch ? 0.62 : 1.0;
        plantMatrixHelper.scale.set(s, s, s);
        plantMatrixHelper.updateMatrix();
        plants.setMatrixAt(idx, plantMatrixHelper.matrix);
        plants.setColorAt(idx, isWeakPatch ? cWeak : cHealthy);
        idx++;
      }
    }
    plants.instanceMatrix.needsUpdate = true;
    if (plants.instanceColor) plants.instanceColor.needsUpdate = true;
    scene.add(plants);

    // Small quadcopter drone + faint scan trail
    const drone = new THREE.Group();
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.14, 0.55), new THREE.MeshLambertMaterial({ color: 0xf2b84b }));
    drone.add(body);
    const beamGeo = new THREE.ConeGeometry(1.1, 3.2, 16, 1, true);
    const beamMat = new THREE.MeshBasicMaterial({ color: 0x74d987, transparent: true, opacity: 0.16, side: THREE.DoubleSide });
    const beam = new THREE.Mesh(beamGeo, beamMat);
    beam.position.y = -1.6;
    drone.add(beam);
    drone.position.set(-5, 3.4, -2);
    scene.add(drone);

    let pointerX = 0;
    let pointerY = 0;
    const onMove = (e: PointerEvent) => {
      const rect = el.getBoundingClientRect();
      pointerX = ((e.clientX - rect.left) / (rect.width || 1) - 0.5) * 2;
      pointerY = ((e.clientY - rect.top) / (rect.height || 1) - 0.5) * 2;
    };
    el.addEventListener('pointermove', onMove);

    const onResize = () => {
      if (!renderer || !el) return;
      const w = el.clientWidth || 640;
      const h = el.clientHeight || 360;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener('resize', onResize);

    let raf = 0;
    let t = 0;
    const tick = () => {
      if (!document.hidden && !reducedMotion) {
        t += 0.012;
        drone.position.x = Math.sin(t * 0.7) * 5.8;
        drone.position.z = Math.cos(t * 0.45) * 2.6;
        camera.position.x = Math.sin(t * 0.2) * 0.8 + pointerX * 0.9;
        camera.position.y = 7.5 - pointerY * 0.5;
        camera.lookAt(0, 0, 0);
      }
      renderer?.render(scene, camera);
      if (!reducedMotion) {
        raf = requestAnimationFrame(tick);
      }
    };
    tick();

    return () => {
      cancelAnimationFrame(raf);
      el.removeEventListener('pointermove', onMove);
      window.removeEventListener('resize', onResize);
      groundGeo.dispose();
      groundMat.dispose();
      plantGeo.dispose();
      plantMat.dispose();
      beamGeo.dispose();
      beamMat.dispose();
      renderer?.dispose();
      el.innerHTML = '';
    };
  }, [active, reducedMotion]);

  if (fallback) {
    return (
      <div className="w-full h-full rounded-xl bg-[radial-gradient(circle_at_50%_40%,rgba(116,217,135,0.22),rgba(8,18,12,0.9))] border border-[var(--pres-border)] flex items-center justify-center text-xs text-[var(--pres-text-muted)]">
        Illustrative potato rows &amp; survey flight path (2D fallback)
      </div>
    );
  }

  return <div ref={containerRef} className="w-full h-full rounded-xl overflow-hidden" aria-label="Illustrative 3D potato crop and drone survey path" />;
};
