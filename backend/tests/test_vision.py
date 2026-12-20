import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from app.services.vision.quality import assess_quality, laplacian_blur_score, mean_brightness
from app.services.vision.indices import compute_zone_features, exg, hsv_color_fractions, plant_mask


def make_green_image(h=100, w=100):
    # BGR: green
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (30, 180, 30)  # B,G,R
    return img


def make_yellow_patch_image(h=100, w=100):
    img = make_green_image(h, w)
    # add a yellow patch (BGR ~ 0,255,255)
    img[30:60, 30:60] = (0, 220, 220)
    return img


def make_blurry_image(h=100, w=100):
    img = make_green_image(h, w)
    return cv2.GaussianBlur(img, (31, 31), 0)


def test_laplacian_blur_score_sharp_greater_than_blurry():
    sharp = make_yellow_patch_image()
    blurry = make_blurry_image()
    assert laplacian_blur_score(sharp) > laplacian_blur_score(blurry)


def test_quality_gate_rejects_blurry():
    blurry = make_blurry_image()
    result = assess_quality(blurry, blur_threshold=50.0)
    # very blurry image should fail
    assert result.blur_score < 50.0
    assert result.passed is False
    assert any("blurry" in r for r in result.reasons)


def test_quality_gate_accepts_sharp_image():
    sharp = make_yellow_patch_image()
    result = assess_quality(sharp, blur_threshold=10.0, dark_mean=10.0, bright_mean=245.0)
    assert result.passed is True


def test_exg_green_higher_than_brown():
    green = make_green_image()
    brown = np.zeros((100, 100, 3), dtype=np.uint8)
    brown[:, :] = (30, 60, 90)  # BGR brownish
    assert float(np.mean(exg(green))) > float(np.mean(exg(brown)))


def test_yellow_patch_increases_yellow_fraction():
    green = make_green_image()
    yellow = make_yellow_patch_image()
    frac_green = hsv_color_fractions(green)["yellow_pct"]
    frac_yellow = hsv_color_fractions(yellow)["yellow_pct"]
    assert frac_yellow > frac_green


def test_compute_zone_features_returns_expected_keys():
    img = make_yellow_patch_image()
    f = compute_zone_features(img)
    assert f.total_pixel_count == 100 * 100
    assert 0.0 <= f.canopy_cover <= 1.0
    assert f.yellow_pct >= 0.0
    assert f.green_pct >= 0.0
