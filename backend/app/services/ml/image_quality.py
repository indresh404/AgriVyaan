"""Lightweight deterministic image quality validation for close-up leaf photos.

Quality checks evaluate technical capture quality (format, size, corruption,
dimensions, blur, exposure) and CANNOT verify whether the image contains a
potato leaf.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
SUPPORTED_PIL_FORMATS = {"JPEG", "PNG", "WEBP"}
SUPPORTED_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "application/octet-stream",  # mobile clients sometimes send generic MIME
}

POOR_QUALITY_MESSAGE = (
    "Image quality is insufficient. Capture a focused potato leaf photograph in good daylight."
)
IDENTITY_LIMITATION_NOTE = (
    "Image quality checks evaluate technical capture quality only and do not establish crop identity."
)


@dataclass
class ImageQualityResult:
    passed: bool
    status: str  # passed | poor_quality | invalid_image
    message: str
    reasons: List[str] = field(default_factory=list)
    width_px: Optional[int] = None
    height_px: Optional[int] = None
    file_size_bytes: int = 0
    detected_format: Optional[str] = None
    blur_score: Optional[float] = None
    mean_brightness: Optional[float] = None
    thresholds: Dict[str, Any] = field(default_factory=dict)
    note: str = IDENTITY_LIMITATION_NOTE
    rgb_image: Optional[Image.Image] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "status": self.status,
            "message": self.message,
            "reasons": list(self.reasons),
            "width_px": self.width_px,
            "height_px": self.height_px,
            "file_size_bytes": self.file_size_bytes,
            "detected_format": self.detected_format,
            "blur_score": round(self.blur_score, 2) if self.blur_score is not None else None,
            "mean_brightness": (
                round(self.mean_brightness, 2) if self.mean_brightness is not None else None
            ),
            "thresholds": dict(self.thresholds),
            "note": self.note,
        }


def assess_closeup_image_quality(
    image_bytes: bytes,
    *,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
    max_upload_mb: int = 10,
    min_width_px: int = 128,
    min_height_px: int = 128,
    blur_threshold: float = 60.0,
    dark_mean: float = 35.0,
    bright_mean: float = 225.0,
) -> ImageQualityResult:
    """Validate uploaded image bytes and check blur, exposure, and dimensions."""
    thresholds = {
        "max_upload_mb": max_upload_mb,
        "min_width_px": min_width_px,
        "min_height_px": min_height_px,
        "blur_laplacian_min": blur_threshold,
        "brightness_min": dark_mean,
        "brightness_max": bright_mean,
    }
    file_size = len(image_bytes or b"")
    if file_size == 0:
        return ImageQualityResult(
            passed=False,
            status="invalid_image",
            message="Uploaded image file is empty.",
            reasons=["empty_file"],
            file_size_bytes=0,
            thresholds=thresholds,
        )

    max_bytes = max_upload_mb * 1024 * 1024
    if file_size > max_bytes:
        return ImageQualityResult(
            passed=False,
            status="invalid_image",
            message=f"Image exceeds the maximum upload size of {max_upload_mb} MB.",
            reasons=[f"file_too_large ({file_size} > {max_bytes} bytes)"],
            file_size_bytes=file_size,
            thresholds=thresholds,
        )

    if filename:
        ext = Path(filename).suffix.lower()
        if ext and ext not in SUPPORTED_EXTENSIONS:
            return ImageQualityResult(
                passed=False,
                status="invalid_image",
                message="Unsupported image file type. Upload a JPG, JPEG, PNG, or WEBP image.",
                reasons=[f"unsupported_extension ({ext})"],
                file_size_bytes=file_size,
                thresholds=thresholds,
            )

    if content_type:
        ct = content_type.split(";")[0].strip().lower()
        if ct and ct not in SUPPORTED_MIME_TYPES:
            return ImageQualityResult(
                passed=False,
                status="invalid_image",
                message="Unsupported content type. Upload a JPG, JPEG, PNG, or WEBP image.",
                reasons=[f"unsupported_content_type ({ct})"],
                file_size_bytes=file_size,
                thresholds=thresholds,
            )

    # Verify structural integrity and actual image format with Pillow
    try:
        with Image.open(io.BytesIO(image_bytes)) as probe:
            detected_format = (probe.format or "").upper()
            probe.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        return ImageQualityResult(
            passed=False,
            status="invalid_image",
            message="The uploaded file is corrupted or not a valid image.",
            reasons=[f"corrupted_image ({type(exc).__name__})"],
            file_size_bytes=file_size,
            thresholds=thresholds,
        )

    if detected_format not in SUPPORTED_PIL_FORMATS:
        return ImageQualityResult(
            passed=False,
            status="invalid_image",
            message="Unsupported image format. Upload a JPG, PNG, or WEBP image.",
            reasons=[f"unsupported_format ({detected_format or 'unknown'})"],
            file_size_bytes=file_size,
            detected_format=detected_format or None,
            thresholds=thresholds,
        )

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            rgb_img = img.convert("RGB")
            rgb_img.load()
    except Exception as exc:
        return ImageQualityResult(
            passed=False,
            status="invalid_image",
            message="The uploaded image could not be decoded.",
            reasons=[f"decode_failed ({type(exc).__name__})"],
            file_size_bytes=file_size,
            detected_format=detected_format,
            thresholds=thresholds,
        )

    width_px, height_px = rgb_img.size
    reasons: List[str] = []

    if width_px < min_width_px or height_px < min_height_px:
        reasons.append(
            f"dimensions_too_small ({width_px}x{height_px} < {min_width_px}x{min_height_px})"
        )

    np_rgb = np.asarray(rgb_img)
    gray = cv2.cvtColor(np_rgb, cv2.COLOR_RGB2GRAY)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean_brightness = float(np.mean(gray))

    if blur_score < blur_threshold:
        reasons.append(f"excessive_blur (laplacian_var={blur_score:.1f} < {blur_threshold})")
    if mean_brightness < dark_mean:
        reasons.append(f"very_dark (mean_brightness={mean_brightness:.1f} < {dark_mean})")
    if mean_brightness > bright_mean:
        reasons.append(f"overexposed (mean_brightness={mean_brightness:.1f} > {bright_mean})")

    if reasons:
        return ImageQualityResult(
            passed=False,
            status="poor_quality",
            message=POOR_QUALITY_MESSAGE,
            reasons=reasons,
            width_px=width_px,
            height_px=height_px,
            file_size_bytes=file_size,
            detected_format=detected_format,
            blur_score=blur_score,
            mean_brightness=mean_brightness,
            thresholds=thresholds,
            rgb_image=rgb_img,
        )

    return ImageQualityResult(
        passed=True,
        status="passed",
        message="Image quality checks passed.",
        reasons=[],
        width_px=width_px,
        height_px=height_px,
        file_size_bytes=file_size,
        detected_format=detected_format,
        blur_score=blur_score,
        mean_brightness=mean_brightness,
        thresholds=thresholds,
        rgb_image=rgb_img,
    )
