"""Image quality gate for the engine.

Wraps the existing app.services.vision.quality functions and adds size and
glare checks. A poor image is recorded and shown, never hidden.
"""
from __future__ import annotations

from typing import Any, Dict

import cv2
import numpy as np

from .util import app_import, rnd

_app_quality = app_import("app.services.vision.quality")


def glare_fraction(image_bgr: np.ndarray, v_threshold: int = 250) -> float:
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    v = hsv[:, :, 2]
    if v.size == 0:
        return 0.0
    return float(np.count_nonzero(v >= int(v_threshold)) / v.size)


def assess_image(
    image_bgr: np.ndarray,
    cfg,
    *,
    blur_threshold: float | None = None,
    min_side_px: int = 0,
) -> Dict[str, Any]:
    """Quality result: pass/fail, blur, brightness, glare, resolution and reasons.

    blur_threshold / min_side_px override the config sections when a stage
    (for example close-ups) needs its own starting values.
    """
    qcfg = cfg.section("quality")
    thr = float(blur_threshold if blur_threshold is not None else qcfg.get("blur_threshold", 35.0))
    dark = float(qcfg.get("dark_mean", 25.0))
    bright = float(qcfg.get("bright_mean", 235.0))
    glare_v = int(qcfg.get("glare_pixel_v", 250))
    glare_max = float(qcfg.get("glare_pct_max", 0.08))

    height, width = image_bgr.shape[:2]
    base = _app_quality.assess_quality(image_bgr, blur_threshold=thr, dark_mean=dark, bright_mean=bright)
    glare = glare_fraction(image_bgr, glare_v)
    reasons = list(base.reasons)
    if glare > glare_max:
        reasons.append(f"glare (bright pixel share {glare:.3f} > {glare_max})")
    if min_side_px and min(width, height) < int(min_side_px):
        reasons.append(f"too_small ({width}x{height}, shortest side < {int(min_side_px)} px)")

    checks = [
        {"name": "blur", "passed": base.blur_score >= thr, "value": round(base.blur_score, 1), "threshold": thr,
         "detail": "variance of the Laplacian"},
        {"name": "exposure_dark", "passed": base.mean_brightness >= dark, "value": round(base.mean_brightness, 1), "threshold": dark,
         "detail": "mean brightness"},
        {"name": "exposure_bright", "passed": base.mean_brightness <= bright, "value": round(base.mean_brightness, 1), "threshold": bright,
         "detail": "mean brightness"},
        {"name": "glare", "passed": glare <= glare_max, "value": round(glare, 4), "threshold": glare_max,
         "detail": "share of pixels with V >= glare_pixel_v"},
        {"name": "size", "passed": (not min_side_px) or min(width, height) >= int(min_side_px),
         "value": [int(width), int(height)], "threshold": int(min_side_px), "detail": "shortest side px"},
    ]
    return {
        "passed": len(reasons) == 0,
        "blur_score": rnd(base.blur_score, 2),
        "blur_threshold": thr,
        "mean_brightness": rnd(base.mean_brightness, 2),
        "glare_pct": rnd(glare * 100.0, 3),
        "width_px": int(width),
        "height_px": int(height),
        "checks": checks,
        "reasons": reasons,
        "label": "passed" if not reasons else "failed: " + "; ".join(reasons),
    }
