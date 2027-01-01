"""Tests for the AgriVyaan Potato Disease Knowledge Base (Early Blight + Late Blight)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.db import set_supabase
from app.main import create_app
from app.security import create_token
from app.services.disease_kb import (
    CHEMICAL_UNAVAILABLE_MSG,
    evaluate_environmental_context,
    lookup_kb_for_prediction,
    map_model_label,
)


class FakeResponse:
    def __init__(self, data=None):
        self.data = data


class FakeQuery:
    def __init__(self, store, table):
        self.store = store
        self.table = table
        self._filters = []
        self._op = "select"
        self._payload = None
        self._limit = None

    def select(self, *args, **kwargs):
        self._op = "select"
        return self

    def insert(self, payload):
        self._op = "insert"
        self._payload = payload
        return self

    def update(self, payload):
        self._op = "update"
        self._payload = payload
        return self

    def eq(self, col, val):
        self._filters.append(("eq", col, val))
        return self

    def in_(self, col, vals):
        self._filters.append(("in", col, list(vals)))
        return self

    def order(self, *args, **kwargs):
        return self

    def limit(self, n):
        self._limit = n
        return self

    def _match(self, row):
        for op, col, val in self._filters:
            rv = row.get(col)
            if op == "eq" and rv != val and str(rv) != str(val):
                return False
            if op == "in" and rv not in val and str(rv) not in [str(x) for x in val]:
                return False
        return True

    def execute(self):
        rows = self.store.setdefault(self.table, [])
        if self._op == "insert":
            items = self._payload if isinstance(self._payload, list) else [self._payload]
            rows.extend(items)
            return FakeResponse(items)
        if self._op == "update":
            out = []
            for r in rows:
                if self._match(r):
                    r.update(self._payload)
                    out.append(dict(r))
            return FakeResponse(out)
        matched = [dict(r) for r in rows if self._match(r)]
        if self._limit is not None:
            matched = matched[: self._limit]
        return FakeResponse(matched)


class FakeSupabase:
    def __init__(self):
        self.store = {}

    def table(self, name):
        return FakeQuery(self.store, name)


@pytest.fixture()
def kb_env():
    fake = FakeSupabase()
    farmer_id = "11111111-1111-1111-1111-111111111111"
    admin_id = "44444444-4444-4444-4444-444444444444"
    fake.store["users"] = [
        {"fid": farmer_id, "role": "farmer", "phone_no": "9999999991"},
        {"fid": admin_id, "role": "admin", "phone_no": "9999999994"},
    ]
    fake.store["fields"] = [
        {"fieldid": 101, "fid": farmer_id, "name": "North Plot", "crop_type": "Potato"},
    ]
    set_supabase(fake)
    app = create_app()
    client = TestClient(app)
    tokens = {
        "farmer": create_token(fid=farmer_id, role="farmer", token_type="access"),
        "admin": create_token(fid=admin_id, role="admin", token_type="access"),
    }
    return client, fake, tokens


def test_label_mapping_handles_variants_healthy_and_unknown():
    assert map_model_label("early_blight")["slug"] == "potato-early-blight"
    assert map_model_label("Early Blight")["slug"] == "potato-early-blight"
    assert map_model_label("late_blight")["slug"] == "potato-late-blight"
    assert map_model_label("Phytophthora infestans")["slug"] == "potato-late-blight"
    assert map_model_label("Healthy")["status"] == "healthy"
    assert map_model_label("healthy")["slug"] is None
    assert map_model_label("tomato_mosaic")["status"] == "unsupported"
    assert map_model_label("tomato_mosaic")["slug"] is None


def test_lookup_kb_healthy_and_low_confidence_and_chemical_safety():
    # Healthy does not retrieve disease treatment
    assert lookup_kb_for_prediction(predicted_class="Healthy", model_score=0.95, inference_status="healthy_leaf") is None

    # Low-confidence Early Blight preserves uncertainty and suppresses chemical recommendations
    res = lookup_kb_for_prediction(
        predicted_class="Early Blight",
        model_score=0.41,
        inference_status="uncertain",
        weather_data={"temperature_c": 27.0, "rainfall_mm": 3.0, "source": "open_meteo"},
    )
    assert res is not None
    assert res["is_uncertain"] is True
    assert res["requires_field_inquiry"] is True
    assert res["chemical_recommendation_active"] is False
    assert res["chemical_guidance_message"] == CHEMICAL_UNAVAILABLE_MSG
    assert res["disease"]["scientific_name"] == "Alternaria solani"
    assert res["disease"]["sources"][0]["organisation"].startswith("Tamil Nadu Agricultural University")


def test_weather_context_never_confirms_disease():
    ctx = evaluate_environmental_context("potato-late-blight", {"temperature_c": 18.0, "humidity_pct": 94.0})
    assert ctx["matches_favourable_conditions"] is True
    assert "do not confirm disease" in ctx["disclaimer"].lower()


def test_disease_kb_endpoints_and_admin_permissions(kb_env):
    client, fake, tokens = kb_env
    # List both diseases
    r = client.get("/api/disease-kb/diseases", headers={"Authorization": f"Bearer {tokens['farmer']}"})
    assert r.status_code == 200
    assert r.json()["total"] == 2
    names = {d["disease_name"] for d in r.json()["items"]}
    assert names == {"Early Blight", "Late Blight"}

    # Lookup by model label
    eb = client.get("/api/disease-kb/diseases/by-label/early_blight", headers={"Authorization": f"Bearer {tokens['farmer']}"})
    assert eb.status_code == 200
    assert eb.json()["disease"]["scientific_name"] == "Alternaria solani"

    # Healthy returns null disease
    h = client.get("/api/disease-kb/diseases/by-label/Healthy", headers={"Authorization": f"Bearer {tokens['farmer']}"})
    assert h.status_code == 200
    assert h.json()["disease"] is None

    # Unknown label returns 404
    unk = client.get("/api/disease-kb/diseases/by-label/unknown_rust", headers={"Authorization": f"Bearer {tokens['farmer']}"})
    assert unk.status_code == 404

    # Farmer cannot modify KB
    forb = client.patch(
        "/api/disease-kb/diseases/kb-potato-early-blight",
        json={"verification_status": "verified"},
        headers={"Authorization": f"Bearer {tokens['farmer']}"},
    )
    assert forb.status_code == 403

    # Seed a legacy unverified chemical row into fake DB; verify non-admin never sees it as approved
    fake.store["crop_disease_knowledge"] = [
        {"id": "kb-1", "crop_name": "Potato", "disease_name": "Early Blight", "slug": "potato-early-blight", "scientific_name": "Alternaria solani", "short_description": "test"}
    ]
    fake.store["crop_disease_chemical_guidance"] = [
        {
            "id": "chem-1",
            "disease_knowledge_id": "kb-1",
            "active_ingredient": "Mancozeb",
            "verification_status": "needs_verification",
            "is_legacy_reference": True,
        }
    ]
    cg = client.get("/api/disease-kb/diseases/potato-early-blight/chemical-guidance", headers={"Authorization": f"Bearer {tokens['farmer']}"})
    assert cg.status_code == 200
    assert cg.json()["status"] == "unavailable"
    assert cg.json()["items"] == []

    # Admin verifies chemical guidance with CIBRC registration
    ver = client.patch(
        "/api/disease-kb/chemical-guidance/chem-1/verify",
        json={
            "formulation": "75% WP",
            "approved_application_method": "Foliar spray",
            "label_directions": "Follow CIBRC label instructions.",
            "registration_reference": "CIBRC-REG-2026",
            "source_url": "https://cibrc.gov.in/",
        },
        headers={"Authorization": f"Bearer {tokens['admin']}"},
    )
    assert ver.status_code == 200
    assert ver.json()["guidance"]["verification_status"] == "verified"


def test_field_inquiry_generates_disease_specific_questions(kb_env):
    client, _, tokens = kb_env
    res = client.post(
        "/api/field-inquiries/generate",
        json={
            "field_id": 101,
            "zone_id": "B5",
            "aerial_analysis": {"anomaly_score": 0.65, "canopy_cover": 0.55},
            "closeup_analysis": {"predicted_class": "Late Blight", "model_score": 0.42, "inference_status": "uncertain"},
            "use_llm_simplification": False,
        },
        headers={"Authorization": f"Bearer {tokens['farmer']}"},
    )
    assert res.status_code == 200
    q_texts = " ".join(q["question_text"] for q in res.json()["questions"]).lower()
    assert "water-soaked" in q_texts
    assert "white growth" in q_texts
