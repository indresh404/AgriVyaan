"""Automated tests for potato leaf disease classification, quality gate, fusion, and reports."""
from __future__ import annotations

import io
import os
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

os.environ.setdefault("JWT_SECRET", "test-secret-key-at-least-32-characters-long")
os.environ.setdefault("ENABLE_HF_CLASSIFIER", "false")

from app.config import get_settings
from app.main import create_app
from app.routers.reports import _build_report_json, render_report_html
from app.services.fusion.disease_fusion import fuse_closeup_evidence
from app.services.ml.image_quality import POOR_QUALITY_MESSAGE, assess_closeup_image_quality
from app.services.ml.potato_classifier import (
    ClassificationResult,
    ClassScore,
    PotatoDiseaseClassifier,
    reset_potato_classifier_for_tests,
)


def _make_sharp_leaf_bytes(fmt: str = "JPEG", size: tuple[int, int] = (256, 256)) -> bytes:
    """Create a deterministic, sharp synthetic leaf-like RGB image that passes blur/exposure checks."""
    img = Image.new("RGB", size, (180, 190, 175))
    draw = ImageDraw.Draw(img)
    # High-contrast leaf veins/edges so Laplacian variance is well above threshold
    draw.ellipse((40, 30, size[0] - 40, size[1] - 30), fill=(48, 130, 52), outline=(20, 60, 22), width=3)
    for y in range(50, size[1] - 50, 16):
        draw.line((60, y, size[0] - 60, y + 8), fill=(110, 175, 95), width=2)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_blurry_bytes() -> bytes:
    arr = np.full((256, 256, 3), 120, dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="JPEG")
    return buf.getvalue()


def _make_dark_bytes() -> bytes:
    img = Image.new("RGB", (256, 256), (10, 10, 10))
    draw = ImageDraw.Draw(img)
    for y in range(0, 256, 12):
        draw.line((0, y, 256, y), fill=(25, 25, 25), width=1)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


class _FakeClassifier:
    model_id = "ixrbhii/potato-disease-convnext"
    revision = "c14b0e9b3410078e16d9df8a001e8d5caad90f06"

    def __init__(self, *, loaded: bool = True, top_score: float = 0.87, top_label: str = "Late Blight"):
        self._loaded = loaded
        self._top_score = top_score
        self._top_label = top_label

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def health_metadata(self):
        return {
            "model_loaded": self._loaded,
            "model_id": self.model_id,
            "model_architecture": "convnext_small",
            "model_revision": self.revision,
            "device": "cpu",
            "dtype": "float32",
            "inference_ready": self._loaded,
            "model_status": "ready" if self._loaded else "unavailable",
            "source_mode": "test_mock",
            "load_time_ms": 12.3,
            "supported_classes": ["Early Blight", "Healthy", "Late Blight"],
            "confidence_threshold": 0.45,
            "error": None if self._loaded else "mock unavailable",
        }

    def predict(self, image: Image.Image) -> ClassificationResult:
        rem = round((1.0 - self._top_score) / 2.0, 6)
        others = [c for c in ["Early Blight", "Healthy", "Late Blight"] if c != self._top_label]
        scores = [
            ClassScore(label=self._top_label, score=self._top_score),
            ClassScore(label=others[0], score=rem),
            ClassScore(label=others[1], score=rem),
        ]
        is_uncertain = self._top_score < 0.45
        if is_uncertain:
            status = "uncertain"
        elif self._top_label == "Healthy":
            status = "healthy_leaf"
        else:
            status = "possible_disease"
        return ClassificationResult(
            predicted_class=self._top_label,
            model_score=self._top_score,
            status=status,
            requires_verification=True,
            is_uncertain=is_uncertain,
            class_scores=scores,
            inference_time_ms=42.0,
            model_id=self.model_id,
            model_architecture="convnext_small",
            model_revision=self.revision,
            device="cpu",
            confidence_threshold=0.45,
            warnings=["Mocked unit test prediction."],
        )


@pytest.fixture()
def client():
    app = create_app()
    yield TestClient(app)
    reset_potato_classifier_for_tests(None)


def test_quality_gate_checks():
    sharp = _make_sharp_leaf_bytes()
    res_ok = assess_closeup_image_quality(sharp, filename="leaf.jpg", content_type="image/jpeg")
    assert res_ok.passed is True
    assert res_ok.status == "passed"

    res_ext = assess_closeup_image_quality(sharp, filename="notes.txt", content_type="text/plain")
    assert res_ext.passed is False
    assert res_ext.status == "invalid_image"

    res_corrupt = assess_closeup_image_quality(b"not-an-image", filename="bad.jpg", content_type="image/jpeg")
    assert res_corrupt.passed is False
    assert res_corrupt.status == "invalid_image"

    res_big = assess_closeup_image_quality(sharp, filename="leaf.jpg", max_upload_mb=0)
    assert res_big.passed is False
    assert res_big.status == "invalid_image"

    res_blur = assess_closeup_image_quality(_make_blurry_bytes(), filename="blur.jpg")
    assert res_blur.passed is False
    assert res_blur.status == "poor_quality"
    assert res_blur.message == POOR_QUALITY_MESSAGE

    res_dark = assess_closeup_image_quality(_make_dark_bytes(), filename="dark.jpg")
    assert res_dark.passed is False
    assert res_dark.status == "poor_quality"
    assert res_dark.message == POOR_QUALITY_MESSAGE


def test_predict_valid_potato_and_aoi_association(client):
    reset_potato_classifier_for_tests(_FakeClassifier(loaded=True, top_score=0.87, top_label="Late Blight"))
    resp = client.post(
        "/api/disease/predict",
        data={"crop_type": "potato", "field_id": "12", "aoi_id": "AOI-B4"},
        files={"image": ("leaf.jpg", _make_sharp_leaf_bytes(), "image/jpeg")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["crop_type"] == "potato"
    assert body["model_id"] == "ixrbhii/potato-disease-convnext"
    assert body["inference_status"] == "possible_disease"
    assert body["predicted_class"] == "Late Blight"
    assert body["model_score"] == 0.87
    assert len(body["class_scores"]) == 3
    assert body["requires_verification"] is True
    assert body["field_id"] == 12
    assert body["aoi_id"] == "AOI-B4"
    assert body["image_quality"]["passed"] is True
    assert any("No GPS coordinates" in w for w in body["warnings"])


def test_predict_unsupported_crop(client):
    reset_potato_classifier_for_tests(_FakeClassifier(loaded=True))
    resp = client.post(
        "/api/disease/predict",
        data={"crop_type": "tomato"},
        files={"image": ("leaf.jpg", _make_sharp_leaf_bytes(), "image/jpeg")},
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["inference_status"] == "unsupported_crop"
    assert body["error"]["code"] == "unsupported_crop"


def test_predict_invalid_coordinates(client):
    reset_potato_classifier_for_tests(_FakeClassifier(loaded=True))
    resp = client.post(
        "/api/disease/predict",
        data={"crop_type": "potato", "latitude": "95.0", "longitude": "77.0"},
        files={"image": ("leaf.jpg", _make_sharp_leaf_bytes(), "image/jpeg")},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "invalid_coordinates"


def test_predict_low_score_uncertain(client):
    reset_potato_classifier_for_tests(_FakeClassifier(loaded=True, top_score=0.38, top_label="Early Blight"))
    resp = client.post(
        "/api/disease/predict",
        data={"crop_type": "potato"},
        files={"image": ("leaf.jpg", _make_sharp_leaf_bytes(), "image/jpeg")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["inference_status"] == "uncertain"
    assert body["is_uncertain"] is True
    assert body["requires_verification"] is True


def test_predict_model_unavailable_returns_503(client):
    reset_potato_classifier_for_tests(_FakeClassifier(loaded=False))
    health = client.get("/api/disease/health")
    assert health.status_code == 503
    assert health.json()["model_loaded"] is False

    resp = client.post(
        "/api/disease/predict",
        data={"crop_type": "potato"},
        files={"image": ("leaf.jpg", _make_sharp_leaf_bytes(), "image/jpeg")},
    )
    assert resp.status_code == 503
    assert resp.json()["inference_status"] == "model_unavailable"


def test_real_local_model_inference_and_class_mapping():
    """Run real ConvNeXt-Small inference against the locally cached weights."""
    local_dir = Path(__file__).resolve().parents[1] / "models_cache" / "potato-disease-convnext"
    if not (local_dir / "model.safetensors").is_file():
        pytest.skip("Local model cache not downloaded; run scripts/download_potato_model.py first.")

    clf = PotatoDiseaseClassifier(local_model_dir=str(local_dir), offline_only=True)
    assert clf.load() is True
    meta = clf.health_metadata()
    assert meta["supported_classes"] == ["Early Blight", "Healthy", "Late Blight"]

    img = Image.open(io.BytesIO(_make_sharp_leaf_bytes())).convert("RGB")
    res = clf.predict(img)
    assert len(res.class_scores) == 3
    assert abs(sum(cs.score for cs in res.class_scores) - 1.0) < 1e-4
    assert res.class_scores[0].score >= res.class_scores[1].score >= res.class_scores[2].score
    assert res.predicted_class in {"Early Blight", "Healthy", "Late Blight"}


def test_evidence_fusion_and_report_html_compatibility():
    fused = fuse_closeup_evidence(
        aerial_evidence={"has_anomaly": True, "aoi_id": "AOI-B4", "aoi_priority": 0.78},
        closeup_evidence={
            "predicted_class": "Late Blight",
            "model_score": 0.87,
            "class_scores": [{"label": "Late Blight", "score": 0.87}],
            "image_quality": {"passed": True, "status": "passed"},
            "inference_status": "possible_disease",
            "model_id": "ixrbhii/potato-disease-convnext",
        },
        environmental_evidence={"weather_risk": 0.65, "humidity_pct": 88},
        human_verification={"status": "pending"},
    )
    assert "Operator verification required" in fused["summary"]
    assert fused["categories"]["closeup_model_evidence"]["model_score"] == 0.87
    assert fused["categories"]["environmental_evidence"]["weather_risk"] == 0.65

    rj = _build_report_json(
        {"scan_id": "scan-1", "fieldid": 1, "status": "processed", "summary": {"zone_priorities": []}},
        {"fieldid": 1, "name": "North Plot", "crop_type": "potato", "area_ha": 1.2},
        disease_records=[],
        model_ready=True,
    )
    assert rj["ai_leaf_disease_classification"]["status_message"] == "Model inference not performed."
    html = render_report_html({"report_id": "rep-1", "status": "under_review", "report_json": rj})
    assert "AI Leaf Disease Classification" in html
    assert "Model inference not performed." in html


def test_classification_display_rules_and_human_review_workflow(client):
    from app.deps import AuthUser, require_operator_or_admin

    # 1. Early Blight top class
    reset_potato_classifier_for_tests(_FakeClassifier(loaded=True, top_score=0.81, top_label="Early Blight"))
    r_eb = client.post(
        "/api/disease/predict",
        data={"crop_type": "potato"},
        files={"image": ("eb.jpg", _make_sharp_leaf_bytes(), "image/jpeg")},
    )
    assert r_eb.status_code == 200
    b_eb = r_eb.json()
    assert b_eb["assessment_label"] == "Possible Early Blight"
    assert b_eb["meets_threshold"] is True
    assert b_eb["review_status"] == "pending"
    assert len(b_eb["class_scores"]) == 3

    # 2. Late Blight top class
    reset_potato_classifier_for_tests(_FakeClassifier(loaded=True, top_score=0.77, top_label="Late Blight"))
    r_lb = client.post(
        "/api/disease/predict",
        data={"crop_type": "potato"},
        files={"image": ("lb.jpg", _make_sharp_leaf_bytes(), "image/jpeg")},
    )
    assert r_lb.status_code == 200
    b_lb = r_lb.json()
    assert b_lb["assessment_label"] == "Possible Late Blight"
    assert b_lb["meets_threshold"] is True
    pred_id = b_lb["prediction_id"]

    # 3. Healthy top class (retains all 3 scores, never promotes disease)
    reset_potato_classifier_for_tests(_FakeClassifier(loaded=True, top_score=0.68, top_label="Healthy"))
    r_ok = client.post(
        "/api/disease/predict",
        data={"crop_type": "potato"},
        files={"image": ("ok.jpg", _make_sharp_leaf_bytes(), "image/jpeg")},
    )
    assert r_ok.status_code == 200
    b_ok = r_ok.json()
    assert b_ok["predicted_class"] == "Healthy"
    assert b_ok["assessment_label"] == "No clear blight prediction."
    assert any(cs["label"] == "Healthy" and cs["score"] == 0.68 for cs in b_ok["class_scores"])

    # 4. Inconclusive (below provisional threshold)
    reset_potato_classifier_for_tests(_FakeClassifier(loaded=True, top_score=0.41, top_label="Early Blight"))
    r_inc = client.post(
        "/api/disease/predict",
        data={"crop_type": "potato"},
        files={"image": ("inc.jpg", _make_sharp_leaf_bytes(), "image/jpeg")},
    )
    assert r_inc.status_code == 200
    b_inc = r_inc.json()
    assert b_inc["assessment_label"] == "Inconclusive — human review required."
    assert b_inc["meets_threshold"] is False

    # 5. Inference fails -> Prediction unavailable, no placeholder scores
    class _BrokenClassifier(_FakeClassifier):
        def predict(self, image):
            raise RuntimeError("weights corrupted")

    reset_potato_classifier_for_tests(_BrokenClassifier(loaded=True))
    r_err = client.post(
        "/api/disease/predict",
        data={"crop_type": "potato"},
        files={"image": ("err.jpg", _make_sharp_leaf_bytes(), "image/jpeg")},
    )
    assert r_err.status_code == 500
    b_err = r_err.json()
    assert b_err["assessment_label"] == "Prediction unavailable."
    assert b_err["class_scores"] == []

    # 6. Reviewer confirm / reject / inconclusive preserves original model output
    client.app.dependency_overrides[require_operator_or_admin] = lambda: AuthUser(
        fid="op-1", role="operator", email="op@agrivyaan.local"
    )
    try:
        for decision, expected_frag in (
            ("confirmed", "not an expert agronomist diagnosis"),
            ("rejected", "Rejected by reviewer"),
            ("inconclusive", "Marked inconclusive"),
        ):
            vr = client.post(
                f"/api/disease/predictions/{pred_id}/verify",
                json={"verification_status": decision, "reviewer_role": "operator", "notes": "Checked leaf"},
            )
            assert vr.status_code == 200
            vb = vr.json()
            assert vb["reviewer_decision"] == decision
            assert vb["reviewed_at"] is not None
            assert expected_frag in vb["review_display_label"]
            # Original model output untouched
            assert vb["predicted_class"] == "Late Blight"
            assert vb["model_score"] == 0.77
            assert len(vb["class_scores"]) == 3
    finally:
        client.app.dependency_overrides.clear()
