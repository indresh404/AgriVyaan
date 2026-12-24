import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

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
    scene.fog = new THREE.FogExp2(0x08120c, 0.028);

    const camera = new THREE.PerspectiveCamera(42, (el.clientWidth || 640) / (el.clientHeight || 360), 0.1, 100);
    camera.position.set(0, 7.2, 11.5);
    camera.lookAt(0, 0, 0);

    const amb = new THREE.AmbientLight(0xe5f7e8, 0.9);
    const hemi = new THREE.HemisphereLight(0xa7e8b6, 0x261d14, 0.65);
    const dir = new THREE.DirectionalLight(0xfff1d0, 1.35);
    dir.position.set(7, 14, 9);
    scene.add(amb, hemi, dir);

    // Ground plane with subtle row ridges
    const groundGeo = new THREE.PlaneGeometry(20, 14);
    const groundMat = new THREE.MeshLambertMaterial({ color: 0x241c14 });
    const ground = new THREE.Mesh(groundGeo, groundMat);
    ground.rotation.x = -Math.PI / 2;
    scene.add(ground);

    // Instanced potato plants along rows
    const rows = 10;
    const cols = 28;
    const count = rows * cols;
    const plantGeo = new THREE.ConeGeometry(0.24, 0.48, 6);
    const plantMat = new THREE.MeshLambertMaterial({ color: 0x4ca85a });
    const plants = new THREE.InstancedMesh(plantGeo, plantMat, count);
    const plantMatrixHelper = new THREE.Object3D();
    const cHealthy = new THREE.Color(0x52b862);
    const cWeak = new THREE.Color(0xb89648);
    let idx = 0;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const x = -8.5 + (c / (cols - 1)) * 17.0;
        const z = -4.8 + (r / (rows - 1)) * 9.6;
        const isWeakPatch = x > 1.2 && x < 5.0 && z > -1.6 && z < 2.2;
        plantMatrixHelper.position.set(x, 0.24, z);
        const s = isWeakPatch ? 0.62 : 0.95 + ((r + c) % 3) * 0.08;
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

    // Drone rig: loads real f450_drone.glb with procedural fallback while loading
    const drone = new THREE.Group();
    const fallbackBody = new THREE.Mesh(
      new THREE.BoxGeometry(0.65, 0.14, 0.65),
      new THREE.MeshLambertMaterial({ color: 0xf2b84b })
    );
    drone.add(fallbackBody);

    const beamGeo = new THREE.ConeGeometry(1.35, 3.4, 24, 1, true);
    const beamMat = new THREE.MeshBasicMaterial({
      color: 0x74d987,
      transparent: true,
      opacity: 0.16,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    const beam = new THREE.Mesh(beamGeo, beamMat);
    beam.position.y = -1.75;
    drone.add(beam);

    // Ground scan ring tracking under the drone
    const ringGeo = new THREE.RingGeometry(1.15, 1.32, 32);
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0x74d987,
      transparent: true,
      opacity: 0.55,
      side: THREE.DoubleSide,
    });
    const scanRing = new THREE.Mesh(ringGeo, ringMat);
    scanRing.rotation.x = -Math.PI / 2;
    scanRing.position.y = 0.03;
    scene.add(scanRing);

    drone.position.set(-5, 3.4, -2);
    scene.add(drone);

    let disposed = false;
    const loader = new GLTFLoader();
    loader.load(
      '/assets/f450_drone.glb',
      (gltf) => {
        if (disposed) return;
        const model = gltf.scene;
        const box = new THREE.Box3().setFromObject(model);
        const size = new THREE.Vector3();
        const center = new THREE.Vector3();
        box.getSize(size);
        box.getCenter(center);
        const maxDim = Math.max(size.x, size.y, size.z, 0.001);
        const scale = 1.9 / maxDim;
        model.scale.setScalar(scale);
        model.position.set(-center.x * scale, -center.y * scale, -center.z * scale);
        drone.remove(fallbackBody);
        drone.add(model);
      },
      undefined,
      () => { /* Keep procedural fallback if GLB unavailable */ }
    );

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
    let prevX = drone.position.x;
    let prevZ = drone.position.z;
    const tick = () => {
      if (!document.hidden && !reducedMotion) {
        t += 0.014;
        const nx = Math.sin(t * 0.65) * 6.0;
        const nz = Math.sin(t * 1.3) * 2.6;
        const vx = nx - prevX;
        const vz = nz - prevZ;
        prevX = nx;
        prevZ = nz;

        drone.position.x = nx;
        drone.position.z = nz;
        drone.position.y = 3.35 + Math.sin(t * 2.2) * 0.14;
        drone.rotation.y = Math.atan2(vx, vz);
        drone.rotation.z = THREE.MathUtils.clamp(-vx * 2.8, -0.22, 0.22);
        drone.rotation.x = THREE.MathUtils.clamp(vz * 2.8, -0.18, 0.18);

        scanRing.position.x = nx;
        scanRing.position.z = nz;
        const pulse = 1 + Math.sin(t * 4) * 0.08;
        scanRing.scale.set(pulse, pulse, 1);

        camera.position.x = Math.sin(t * 0.18) * 1.1 + pointerX * 1.1;
        camera.position.y = 7.2 - pointerY * 0.6;
        camera.lookAt(nx * 0.2, 0.4, nz * 0.2);
      }
      renderer?.render(scene, camera);
      if (!reducedMotion) {
        raf = requestAnimationFrame(tick);
      }
    };
    tick();

    return () => {
      disposed = true;
      cancelAnimationFrame(raf);
      el.removeEventListener('pointermove', onMove);
      window.removeEventListener('resize', onResize);
      groundGeo.dispose();
      groundMat.dispose();
      plantGeo.dispose();
      plantMat.dispose();
      beamGeo.dispose();
      beamMat.dispose();
      ringGeo.dispose();
      ringMat.dispose();
      renderer?.dispose();
      el.innerHTML = '';
    };
  }, [active, reducedMotion]);

  if (fallback) {
    return (
      <div className="w-full h-full rounded-xl bg-[radial-gradient(circle_at_50%_40%,rgba(116,217,135,0.22),rgba(8,18,12,0.9))] border border-[var(--pres-border)] flex items-center justify-center text-xs text-[var(--pres-text-muted)]">
        Illustrative potato rows &amp; F450 survey flight path (2D fallback)
      </div>
    );
  }

  return <div ref={containerRef} className="w-full h-full rounded-xl overflow-hidden" aria-label="3D F450 drone flying over illustrative potato rows" />;
};
