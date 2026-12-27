"""Image quality gate (pure functions).

STARTING VALUES - calibrate on real aerial images.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import cv2
import numpy as np


@dataclass
class QualityResult:
    passed: bool
    blur_score: float
    mean_brightness: float
    reasons: list[str]


def laplacian_blur_score(image_bgr: np.ndarray) -> float:
    """Higher = sharper. Uses variance of Laplacian on grayscale."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def mean_brightness(image_bgr: np.ndarray) -> float:
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    return float(np.mean(gray))


def assess_quality(
    image_bgr: np.ndarray,
    *,
    blur_threshold: float = 120.0,
    dark_mean: float = 35.0,
    bright_mean: float = 220.0,
) -> QualityResult:
    """Assess whether an image is usable for analysis."""
    blur = laplacian_blur_score(image_bgr)
    bright = mean_brightness(image_bgr)
    reasons: list[str] = []
    if blur < blur_threshold:
        reasons.append(f"blurry (laplacian_variance={blur:.1f} < {blur_threshold})")
    if bright < dark_mean:
        reasons.append(f"too_dark (mean_brightness={bright:.1f} < {dark_mean})")
    if bright > bright_mean:
        reasons.append(f"too_bright (mean_brightness={bright:.1f} > {bright_mean})")
    return QualityResult(passed=len(reasons) == 0, blur_score=blur, mean_brightness=bright, reasons=reasons)


def is_blurry(image_bgr: np.ndarray, threshold: float = 120.0) -> bool:
    return laplacian_blur_score(image_bgr) < threshold
