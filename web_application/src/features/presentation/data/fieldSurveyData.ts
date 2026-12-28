export interface TimelineEvent {
  date: string;
  kind: 'historical_entered' | 'farmer_note' | 'operator_walk' | 'captured_evidence';
  badge: string;
  title: string;
  detail: string;
  zones?: { zone: string; greenPct: number; seenCount: number }[];
  evidenceZones?: string[];
}

export const SURVEY_OVERVIEW = {
  areaM2: 646.87,
  acres: 0.16,
  weakAreasCount: 7,
  weakAreaTotalM2: 28,
  weakAreaPct: 4.33,
  greenCoverPct: 42.46,
  closeupsAnalysed: 3,
  closeupsWithSpotCandidates: 3,
  largestAffectedSharePct: 3.081,
  homographyErrorM: 0.02,
} as const;

export const FIELD_MEMORY_TIMELINE: TimelineEvent[] = [
  {
    date: '20 Dec 2026',
    kind: 'historical_entered',
    badge: 'Historical · Entered',
    title: 'Baseline Zone Observations (Seen 3×)',
    detail: 'Entered historical observations across 6 recurring zones. Green % reflects canopy cover, not disease probability.',
    zones: [
      { zone: 'E2', greenPct: 25.351, seenCount: 3 },
      { zone: 'F5', greenPct: 30.150, seenCount: 3 },
      { zone: 'C5', greenPct: 30.320, seenCount: 3 },
      { zone: 'E5', greenPct: 31.712, seenCount: 3 },
      { zone: 'B6', greenPct: 40.583, seenCount: 3 },
      { zone: 'D2', greenPct: 44.995, seenCount: 3 },
    ],
  },
  {
    date: '22 Dec 2026',
    kind: 'farmer_note',
    badge: 'Farmer Note · Entered',
    title: 'Whole Crop Watered in the Morning',
    detail: 'Operator watering record entered approximately 5 days before the survey.',
  },
  {
    date: '24 Dec 2026',
    kind: 'operator_walk',
    badge: 'Field Walk · Entered',
    title: 'Operator Walked the Crop',
    detail: 'Manual field walk logged approximately 3 days before the survey.',
  },
  {
    date: '27 Dec 2026',
    kind: 'captured_evidence',
    badge: 'Captured Evidence',
    title: 'Close-Up Inspection Photographs Captured',
    detail: 'Close-up inspection photographs captured for priority zones.',
    evidenceZones: ['B4', 'C5', 'F5', 'E5', 'E2'],
  },
];

export interface BatteryWaypoint {
  order: number;
  zone: string;
  legDistanceM: number;
  travelTimeS: number;
  hoverTimeS: number;
  reason: string;
}

export const BATTERY_PLAN_CONFIG = {
  usableFlightMin: 4.5,
  cruiseSpeedMs: 4.0,
  hoverPerSpotS: 18,
  returnReservePct: 30,
  batteries: 2,
  sequence: ['B4', 'E2', 'F5', 'C5', 'E5'] as const,
  routeDistanceM: 81.7,
  estimatedRouteTimeS: 110.4,
  availableBudgetS: 189,
  estimatedReserveMarginS: 78.6,
} as const;

export const BATTERY_WAYPOINTS: BatteryWaypoint[] = [
  { order: 1, zone: 'B4', legDistanceM: 14.2, travelTimeS: 3.6, hoverTimeS: 18, reason: 'Top fusion priority · weak canopy + close-up target' },
  { order: 2, zone: 'E2', legDistanceM: 18.5, travelTimeS: 4.6, hoverTimeS: 18, reason: 'Lowest historical green cover (25.351%, seen 3×)' },
  { order: 3, zone: 'F5', legDistanceM: 21.0, travelTimeS: 5.3, hoverTimeS: 18, reason: 'Historical low green (30.150%, seen 3×) + close-up' },
  { order: 4, zone: 'C5', legDistanceM: 15.8, travelTimeS: 4.0, hoverTimeS: 18, reason: 'Historical low green (30.320%, seen 3×) + close-up' },
  { order: 5, zone: 'E5', legDistanceM: 12.2, travelTimeS: 3.0, hoverTimeS: 18, reason: 'Historical low green (31.712%, seen 3×) + close-up' },
];

export interface ZoneRecord {
  id: string;
  col: number; // 0=A .. 5=F
  row: number; // 0=1 .. 5=6
  weakVegetation: boolean;
  inspectionPriority: 'High' | 'Medium' | 'Low' | 'Unverified';
  plannedOrder?: number;
  hasCapturedCloseup: boolean;
  closeupImage?: string;
  historicalGreenPct?: number;
  timesSeen?: number;
  latestEvent: string;
  evidenceNote: string;
}

const COLS = ['A', 'B', 'C', 'D', 'E', 'F'];

const HISTORICAL_MAP: Record<string, { greenPct: number; seen: number }> = {
  E2: { greenPct: 25.351, seen: 3 },
  F5: { greenPct: 30.150, seen: 3 },
  C5: { greenPct: 30.320, seen: 3 },
  E5: { greenPct: 31.712, seen: 3 },
  B6: { greenPct: 40.583, seen: 3 },
  D2: { greenPct: 44.995, seen: 3 },
};

const WEAK_ZONES = new Set(['B4', 'E2', 'F5', 'C5', 'E5', 'B6', 'D2']);
const CAPTURED_CLOSEUP_ZONES: Record<string, string> = {
  B4: '/presentation/survey/closeup_1-640.webp',
  C5: '/presentation/survey/closeup_2-640.webp',
  F5: '/presentation/survey/closeup_3-640.webp',
  E5: '/presentation/survey/closeup_3-640.webp',
  E2: '/presentation/survey/closeup_2-640.webp',
};
const PLANNED_ORDER: Record<string, number> = {
  B4: 1,
  E2: 2,
  F5: 3,
  C5: 4,
  E5: 5,
};

export const FIELD_ZONES: ZoneRecord[] = Array.from({ length: 36 }, (_, idx) => {
  const row = Math.floor(idx / 6);
  const col = idx % 6;
  const id = `${COLS[col]}${row + 1}`;
  const hist = HISTORICAL_MAP[id];
  const weakVegetation = WEAK_ZONES.has(id);
  const plannedOrder = PLANNED_ORDER[id];
  const closeupImage = CAPTURED_CLOSEUP_ZONES[id];
  const hasCapturedCloseup = Boolean(closeupImage);

  let inspectionPriority: ZoneRecord['inspectionPriority'] = 'Unverified';
  if (plannedOrder && plannedOrder <= 3) inspectionPriority = 'High';
  else if (plannedOrder || weakVegetation) inspectionPriority = 'Medium';

  let latestEvent = 'No zone-specific event recorded';
  if (hasCapturedCloseup && hist) {
    latestEvent = '27 Dec 2026: Close-up captured · 20 Dec 2026: Historical baseline';
  } else if (hasCapturedCloseup) {
    latestEvent = '27 Dec 2026: Close-up inspection photograph captured';
  } else if (hist) {
    latestEvent = '20 Dec 2026: Historical observation recorded (3×)';
  }

  let evidenceNote = 'Unverified zone — not prioritised in current flight plan.';
  if (hasCapturedCloseup) {
    evidenceNote = 'Close-up image captured (27 Dec). Possible spot candidates require human verification; not a confirmed diagnosis.';
  } else if (hist) {
    evidenceNote = `Historical entered green cover ${hist.greenPct.toFixed(3)}% (seen ${hist.seen}×).`;
  }

  return {
    id,
    col,
    row,
    weakVegetation,
    inspectionPriority,
    plannedOrder,
    hasCapturedCloseup,
    closeupImage,
    historicalGreenPct: hist?.greenPct,
    timesSeen: hist?.seen,
    latestEvent,
    evidenceNote,
  };
});
