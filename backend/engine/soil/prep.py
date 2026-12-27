"""Soil card photo preparation (OpenCV) and capture-quality checks.

The original photo is never modified. Deskew / crop work on a copy. Checks
report blur, glare, contrast and resolution so the operator can re-take the
photo when needed. Every threshold is a STARTING VALUE in config.yaml.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from ..core.util import rnd


def _order_points(pts: np.ndarray) -> np.ndarray:
    pts = np.asarray(pts, dtype=np.float32).reshape(4, 2)
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).reshape(-1)
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], dtype=np.float32)


def _find_card_quad(image_bgr: np.ndarray) -> Optional[np.ndarray]:
    """Largest bright, paper-like quadrilateral (card) if one is clearly found."""
    h, w = image_bgr.shape[:2]
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, th = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9)))
    contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    cnt = max(contours, key=cv2.contourArea)
    img_area = float(h * w)
    if cv2.contourArea(cnt) / max(1.0, img_area) < 0.12:
        return None
    hull = cv2.convexHull(cnt)
    peri = cv2.arcLength(hull, True)
    for eps in (0.02, 0.03, 0.05, 0.08):
        approx = cv2.approxPolyDP(hull, eps * peri, True)
        if len(approx) == 4:
            return _order_points(approx.reshape(4, 2))
    rect = cv2.minAreaRect(cnt)
    return _order_points(cv2.boxPoints(rect))


def _rotate_bound(image: np.ndarray, angle_deg: float) -> np.ndarray:
    if abs(angle_deg) < 0.05:
        return image
    h, w = image.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle_deg, 1.0)
    cos, sin = abs(m[0, 0]), abs(m[0, 1])
    nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
    m[0, 2] += nw / 2.0 - w / 2.0
    m[1, 2] += nh / 2.0 - h / 2.0
    return cv2.warpAffine(image, m, (nw, nh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def prep_card(cfg, image_bgr: np.ndarray) -> Dict[str, Any]:
    """Deskew, crop to the card when found, and report capture quality checks."""
    pcfg = cfg.section("soil").get("prep", {})
    max_side = int(pcfg.get("max_side_px", 2000))
    min_side = int(pcfg.get("min_side_px", 700))
    blur_threshold = float(pcfg.get("blur_threshold", 60.0))
    glare_v = int(pcfg.get("glare_v", 245))
    glare_max = float(pcfg.get("glare_pct_max", 0.06))
    min_contrast = float(pcfg.get("min_contrast_std", 25.0))
    min_card_area = float(pcfg.get("card_area_min", 0.15))
    padding = int(pcfg.get("crop_padding_px", 8))

    if image_bgr is None or image_bgr.size == 0:
        raise ValueError("soil card image could not be read")
    h0, w0 = image_bgr.shape[:2]
    work = image_bgr.copy()
    resized = False
    scale = min(1.0, max_side / float(max(h0, w0)))
    if scale < 1.0:
        work = cv2.resize(work, (int(round(w0 * scale)), int(round(h0 * scale))), interpolation=cv2.INTER_AREA)
        resized = True

    flags: List[str] = []
    advice: List[str] = []
    quad = _find_card_quad(work)
    deskew_angle = 0.0
    cropped = False
    card_area_fraction = None
    if quad is not None:
        quad_area = float(cv2.contourArea(quad.reshape(-1, 1, 2)))
        card_area_fraction = quad_area / float(work.shape[0] * work.shape[1])
        (cx, cy), (rw, rh), angle = cv2.minAreaRect(quad.reshape(-1, 1, 2))
        deskew_angle = float(angle if angle <= 45 else angle - 90)
        rotated = _rotate_bound(work, deskew_angle)
        # re-find after rotation and crop with padding
        quad2 = _find_card_quad(rotated)
        if quad2 is not None:
            x0 = max(0, int(quad2[:, 0].min()) - padding)
            y0 = max(0, int(quad2[:, 1].min()) - padding)
            x1 = min(rotated.shape[1], int(quad2[:, 0].max()) + padding)
            y1 = min(rotated.shape[0], int(quad2[:, 1].max()) + padding)
            if x1 - x0 > 50 and y1 - y0 > 50:
                work = rotated[y0:y1, x0:x1]
                cropped = True
        if not cropped:
            work = rotated
    else:
        advice.append("Card outline was not found; the whole photo was kept. Fill the frame with the card and avoid a busy background.")

    gray = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    contrast_std = float(gray.std())
    hsv = cv2.cvtColor(work, cv2.COLOR_BGR2HSV)
    glare_pct = float(np.count_nonzero(hsv[:, :, 2] >= glare_v) / max(1, gray.size))
    h, w = gray.shape[:2]
    short_side = int(min(h, w))

    checks = {
        "resolution_ok": short_side >= min_side,
        "blur_ok": blur_score >= blur_threshold,
        "glare_ok": glare_pct <= glare_max,
        "contrast_ok": contrast_std >= min_contrast,
        "card_found": bool(quad is not None and card_area_fraction is not None and card_area_fraction >= min_card_area),
    }
    if not checks["resolution_ok"]:
        flags.append("low_resolution")
        advice.append(f"Photo short side is {short_side} px (below {min_side} px). Move closer or use a higher-resolution camera.")
    if not checks["blur_ok"]:
        flags.append("blurred")
        advice.append(f"Blur score {blur_score:.0f} is below {blur_threshold:.0f}. Hold still, tap to focus and re-take the photo.")
    if not checks["glare_ok"]:
        flags.append("glare")
        advice.append(f"Bright glare covers {glare_pct * 100:.1f}% of the image (limit {glare_max * 100:.0f}%). Tilt the card away from direct light.")
    if not checks["contrast_ok"]:
        flags.append("low_contrast")
        advice.append(f"Contrast looks low (std {contrast_std:.1f} below {min_contrast:.0f}). Use even light without shadow.")
    if not checks["card_found"]:
        flags.append("card_area_small")
        advice.append("The card fills too little of the photo. Place the card on a plain dark surface and fill the frame.")
    if not flags:
        advice.append("Photo quality checks passed. Check every value against the photo before confirming.")

    return {
        "image_bgr": work,
        "prep": {
            "original_px": [int(w0), int(h0)],
            "processed_px": [int(w), int(h)],
            "resized": resized,
            "cropped": cropped,
            "deskew_angle_deg": rnd(deskew_angle, 3),
            "card_area_fraction": rnd(card_area_fraction, 4) if card_area_fraction is not None else None,
            "blur_score": rnd(blur_score, 2),
            "contrast_std": rnd(contrast_std, 2),
            "glare_pct": rnd(glare_pct * 100.0, 3),
            "short_side_px": short_side,
            "checks": checks,
            "passed": len(flags) == 0,
            "flags": flags,
            "advice": advice,
            "thresholds": {
                "min_side_px": min_side, "blur_threshold": blur_threshold, "glare_pct_max": glare_max,
                "min_contrast_std": min_contrast, "card_area_min": min_card_area, "status": "STARTING VALUES",
            },
            "original_kept": True,
            "note": "The original photo is kept untouched; deskew and crop work on a copy.",
        },
    }
