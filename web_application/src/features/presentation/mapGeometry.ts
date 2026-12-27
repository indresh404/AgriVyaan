export interface TargetPoint {
  id: string;
  category: string;
  x: number;
  y: number;
  radius_m: number;
  position_error_m?: number;
  plain_text?: string;
}

export function distM(ax: number, ay: number, bx: number, by: number): number {
  return Math.hypot(bx - ax, by - ay);
}

export function bearingDeg(ax: number, ay: number, bx: number, by: number): number {
  return ((Math.atan2(bx - ax, by - ay) * 180) / Math.PI + 360) % 360;
}

/** Screen-space clockwise angle (deg) from up (0 deg = north / -Y in canvas). */
export function screenArrowAngle(ax: number, ay: number, bx: number, by: number): number {
  const dx = bx - ax;
  const dy = by - ay;
  // In crop meters, +Y is north (up on screen), +X is east (right on screen)
  return ((Math.atan2(dx, dy) * 180) / Math.PI + 360) % 360;
}

export function dirText(b: number): string {
  const dirs: [number, string][] = [
    [0, 'north'],
    [45, 'north-east'],
    [90, 'east'],
    [135, 'south-east'],
    [180, 'south'],
    [225, 'south-west'],
    [270, 'west'],
    [315, 'north-west'],
    [360, 'north'],
  ];
  let best = dirs[0];
  let bestD = 999;
  for (const d of dirs) {
    const diff = Math.min(Math.abs(b - d[0]), 360 - Math.abs(b - d[0]));
    if (diff < bestD) {
      bestD = diff;
      best = d;
    }
  }
  return `Go ${best[1]}`;
}

export function findNearestTarget<T extends TargetPoint>(
  cursor: { x: number; y: number } | null,
  candidates: T[],
  arrivalRadiusM: number,
): { target: T; distance: number; bearing: number; arrived: boolean } | null {
  if (!cursor || candidates.length === 0) return null;
  let best: T = candidates[0];
  let bestDist = distM(cursor.x, cursor.y, best.x, best.y);
  for (let i = 1; i < candidates.length; i++) {
    const d = distM(cursor.x, cursor.y, candidates[i].x, candidates[i].y);
    if (d < bestDist) {
      bestDist = d;
      best = candidates[i];
    }
  }
  const threshold = Math.max(arrivalRadiusM, best.radius_m || arrivalRadiusM);
  return {
    target: best,
    distance: bestDist,
    bearing: bearingDeg(cursor.x, cursor.y, best.x, best.y),
    arrived: bestDist <= threshold,
  };
}

export function isWebGLAvailable(): boolean {
  if (typeof window === 'undefined' || typeof document === 'undefined') return false;
  try {
    const canvas = document.createElement('canvas');
    return !!(window.WebGLRenderingContext && (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')));
  } catch {
    return false;
  }
}
