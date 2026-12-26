"""Aerial anomaly detector with initial AOI generation, merging, and redundancy removal."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np

from app.services.vision.anomaly import score_zone_anomalies
from app.services.vision.indices import exg as compute_exg, vari as compute_vari
from app.services.vision.quality import assess_quality


@dataclass
class DetectedAOI:
    aoi_id: str
    cells: List[Tuple[int, int]]  # (row, col)
    center_row: float
    center_col: float
    center_x_m: float
    center_y_m: float
    area_m2: float
    priority_score: float


@dataclass
class DetectionOutput:
    quality_passed: bool
    blur_score: float
    mean_brightness: float
    predicted_mask: np.ndarray  # (rows, cols) bool (final merged AOIs)
    initial_mask: np.ndarray  # (rows, cols) bool (before merging/pruning)
    anomaly_score_grid: np.ndarray  # (rows, cols) float
    initial_aoi_count: int
    initial_aoi_area_m2: float
    merged_aoi_count: int
    merged_aoi_area_m2: float
    aoi_reduction_pct: float
    aois: List[DetectedAOI] = field(default_factory=list)


def _extract_aois(
    mask: np.ndarray,
    score_grid: np.ndarray,
    *,
    cell_size_m: float,
    prefix: str = "AOI",
) -> List[DetectedAOI]:
    num_labels, labels_img = cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)
    aois: List[DetectedAOI] = []
    cell_area_m2 = cell_size_m * cell_size_m
    for lbl in range(1, num_labels):
        coords = np.argwhere(labels_img == lbl)
        if len(coords) == 0:
            continue
        cells_list = [(int(r), int(c)) for r, c in coords]
        mean_r = float(np.mean(coords[:, 0]))
        mean_c = float(np.mean(coords[:, 1]))
        mean_score = float(np.mean([score_grid[r, c] for r, c in cells_list]))
        aois.append(
            DetectedAOI(
                aoi_id=f"{prefix}-{lbl:02d}",
                cells=cells_list,
                center_row=mean_r,
                center_col=mean_c,
                center_x_m=round((mean_c + 0.5) * cell_size_m, 2),
                center_y_m=round((mean_r + 0.5) * cell_size_m, 2),
                area_m2=round(len(cells_list) * cell_area_m2, 2),
                priority_score=round(mean_score, 4),
            )
        )
    aois.sort(key=lambda a: (a.priority_score, a.area_m2), reverse=True)
    return aois


def run_aerial_detector(
    bgr: np.ndarray,
    *,
    rows: int,
    cols: int,
    cell_size_m: float,
    aoi_threshold: float,
    max_aois: int,
    merge_distance_m: float = 7.5,
) -> DetectionOutput:
    """Run ExG/VARI/HSV + z-score anomaly detection, then merge overlapping/redundant AOIs."""
    q = assess_quality(bgr, blur_threshold=20.0, dark_mean=25.0, bright_mean=235.0)
    ih, iw = bgr.shape[:2]
    px_h = ih // rows
    px_w = iw // cols

    crop_bgr = bgr[: rows * px_h, : cols * px_w]
    exg_map = compute_exg(crop_bgr)
    vari_map = compute_vari(crop_bgr)
    hsv_map = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    h_ch, s_ch, v_ch = hsv_map[:, :, 0], hsv_map[:, :, 1], hsv_map[:, :, 2]

    yellow_mask = ((h_ch >= 18) & (h_ch <= 34) & (s_ch >= 35) & (v_ch >= 40)).astype(np.float32)
    brown_mask = (((h_ch < 18) | (h_ch >= 165)) & (s_ch >= 35) & (v_ch >= 25) & (v_ch <= 190)).astype(np.float32)

    exg_cells = exg_map.reshape(rows, px_h, cols, px_w).mean(axis=(1, 3))
    vari_cells = vari_map.reshape(rows, px_h, cols, px_w).mean(axis=(1, 3))
    yellow_cells = yellow_mask.reshape(rows, px_h, cols, px_w).mean(axis=(1, 3))
    brown_cells = brown_mask.reshape(rows, px_h, cols, px_w).mean(axis=(1, 3))

    zone_features: List[Dict[str, Any]] = []
    for r in range(rows):
        for c in range(cols):
            zone_features.append(
                {
                    "zone_id": f"{r}_{c}",
                    "row": r,
                    "col": c,
                    "exg_mean": float(exg_cells[r, c]),
                    "vari_mean": float(vari_cells[r, c]),
                    "yellow_pct": float(yellow_cells[r, c]),
                    "brown_pct": float(brown_cells[r, c]),
                }
            )

    anomalies = score_zone_anomalies(zone_features)
    score_grid = np.zeros((rows, cols), dtype=np.float32)
    for zf, anom in zip(zone_features, anomalies):
        score_grid[zf["row"], zf["col"]] = float(anom.anomaly_score)

    initial_mask = score_grid >= float(aoi_threshold)
    initial_aois = _extract_aois(initial_mask, score_grid, cell_size_m=cell_size_m, prefix="INIT")
    cell_area_m2 = cell_size_m * cell_size_m
    initial_area_m2 = round(float(np.count_nonzero(initial_mask)) * cell_area_m2, 2)

    # Merge nearby AOIs & remove isolated single-cell low-priority noise
    merged_aois: List[DetectedAOI] = []
    for aoi in initial_aois:
        if len(aoi.cells) == 1 and aoi.priority_score < (aoi_threshold + 0.08):
            continue  # redundant single-cell noise
        merged_into = None
        for existing in merged_aois:
            dist = math.hypot(aoi.center_x_m - existing.center_x_m, aoi.center_y_m - existing.center_y_m)
            if dist <= merge_distance_m:
                merged_into = existing
                break
        if merged_into is not None:
            combined_cells = list(set(merged_into.cells) | set(aoi.cells))
            merged_into.cells = combined_cells
            merged_into.center_row = float(np.mean([r for r, _ in combined_cells]))
            merged_into.center_col = float(np.mean([c for _, c in combined_cells]))
            merged_into.center_x_m = round((merged_into.center_col + 0.5) * cell_size_m, 2)
            merged_into.center_y_m = round((merged_into.center_row + 0.5) * cell_size_m, 2)
            merged_into.area_m2 = round(len(combined_cells) * cell_area_m2, 2)
            merged_into.priority_score = round(
                float(np.mean([score_grid[r, c] for r, c in combined_cells])), 4
            )
        else:
            merged_aois.append(
                DetectedAOI(
                    aoi_id=f"AOI-{len(merged_aois) + 1:02d}",
                    cells=list(aoi.cells),
                    center_row=aoi.center_row,
                    center_col=aoi.center_col,
                    center_x_m=aoi.center_x_m,
                    center_y_m=aoi.center_y_m,
                    area_m2=aoi.area_m2,
                    priority_score=aoi.priority_score,
                )
            )

    merged_aois.sort(key=lambda a: (a.priority_score, a.area_m2), reverse=True)
    if len(merged_aois) > max_aois:
        merged_aois = merged_aois[:max_aois]

    predicted_mask = np.zeros((rows, cols), dtype=bool)
    for idx, a in enumerate(merged_aois):
        a.aoi_id = f"AOI-{idx + 1:02d}"
        for r, c in a.cells:
            predicted_mask[r, c] = True

    merged_area_m2 = round(float(np.count_nonzero(predicted_mask)) * cell_area_m2, 2)
    aoi_reduction_pct = (
        round(100.0 * (initial_area_m2 - merged_area_m2) / initial_area_m2, 2)
        if initial_area_m2 > 0
        else 0.0
    )

    return DetectionOutput(
        quality_passed=q.passed,
        blur_score=round(q.blur_score, 2),
        mean_brightness=round(q.mean_brightness, 2),
        predicted_mask=predicted_mask,
        initial_mask=initial_mask,
        anomaly_score_grid=score_grid,
        initial_aoi_count=len(initial_aois),
        initial_aoi_area_m2=initial_area_m2,
        merged_aoi_count=len(merged_aois),
        merged_aoi_area_m2=merged_area_m2,
        aoi_reduction_pct=aoi_reduction_pct,
        aois=merged_aois,
    )
