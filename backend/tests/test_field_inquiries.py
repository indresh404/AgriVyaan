"""Comprehensive tests for the AgriVyaan Field Inquiry Engine."""
from __future__ import annotations

import io
from typing import Any, Dict, List

import pytest
from fastapi.testclient import TestClient

from app.db import set_supabase
from app.main import create_app
from app.security import create_token


class FakeResponse:
    def __init__(self, data=None, count=None):
        self.data = data
        self.count = count


class FakeQuery:
    def __init__(self, store: Dict[str, List[dict]], table: str):
        self.store = store
        self.table = table
        self._filters: List[tuple] = []
        self._op = "select"
        self._payload = None
        self._limit = None
        self._order_col = None
        self._order_desc = False
        self._range = None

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

    def delete(self):
        self._op = "delete"
        return self

    def eq(self, col, val):
        self._filters.append(("eq", col, val))
        return self

    def in_(self, col, vals):
        self._filters.append(("in", col, list(vals)))
        return self

    def lt(self, col, val):
        self._filters.append(("lt", col, val))
        return self

    def order(self, col, desc: bool = False, **kwargs):
        self._order_col = col
        self._order_desc = desc
        return self

    def range(self, start, end):
        self._range = (start, end)
        return self

    def limit(self, n):
        self._limit = n
        return self

    def _match(self, row: dict) -> bool:
        for op, col, val in self._filters:
            rv = row.get(col)
            if op == "eq":
                if rv != val and str(rv) != str(val):
                    return False
            elif op == "in":
                if rv not in val and str(rv) not in [str(x) for x in val]:
                    return False
            elif op == "lt":
                if rv is None or str(rv) >= str(val):
                    return False
        return True

    def execute(self):
        rows = self.store.setdefault(self.table, [])
        if self._op == "insert":
            items = self._payload if isinstance(self._payload, list) else [self._payload]
            inserted = []
            for item in items:
                copy = dict(item)
                if self.table == "fields" and "fieldid" not in copy:
                    copy["fieldid"] = len(rows) + 1
                rows.append(copy)
                inserted.append(copy)
            return FakeResponse(inserted)

        if self._op == "update":
            updated = []
            for r in rows:
                if self._match(r):
                    r.update(self._payload)
                    updated.append(dict(r))
            return FakeResponse(updated)

        if self._op == "delete":
            kept = []
            deleted = []
            for r in rows:
                if self._match(r):
                    deleted.append(r)
                else:
                    kept.append(r)
            self.store[self.table] = kept
            return FakeResponse(deleted)

        matched = [dict(r) for r in rows if self._match(r)]
        if self._order_col:
            matched.sort(key=lambda r: str(r.get(self._order_col) or ""), reverse=self._order_desc)
        if self._range is not None:
            s, e = self._range
            matched = matched[s : e + 1]
        if self._limit is not None:
            matched = matched[: self._limit]
        return FakeResponse(matched)


class FakeBucket:
    def __init__(self):
        self.files: Dict[str, bytes] = {}

    def upload(self, path: str, content: bytes, *args, **kwargs):
        self.files[path] = content
        return {"path": path}


class FakeStorage:
    def __init__(self):
        self.buckets: Dict[str, FakeBucket] = {}

    def from_(self, name: str):
        return self.buckets.setdefault(name, FakeBucket())


class FakeSupabase:
    def __init__(self):
        self.store: Dict[str, List[dict]] = {}
        self.storage = FakeStorage()

    def table(self, name: str):
        return FakeQuery(self.store, name)


@pytest.fixture()
def env():
    fake = FakeSupabase()
    farmer_id = "11111111-1111-1111-1111-111111111111"
    other_farmer_id = "22222222-2222-2222-2222-222222222222"
    operator_id = "33333333-3333-3333-3333-333333333333"
    admin_id = "44444444-4444-4444-4444-444444444444"

    fake.store["users"] = [
        {"fid": farmer_id, "role": "farmer", "phone_no": "9999999991", "name": "Farmer One"},
        {"fid": other_farmer_id, "role": "farmer", "phone_no": "9999999992", "name": "Farmer Two"},
        {"fid": operator_id, "role": "operator", "phone_no": "9999999993", "name": "Operator One"},
        {"fid": admin_id, "role": "admin", "phone_no": "9999999994", "name": "Admin One"},
    ]
    fake.store["fields"] = [
        {"fieldid": 101, "fid": farmer_id, "name": "North Plot", "crop_type": "Potato", "lat": 25.95, "long": 82.18},
        {"fieldid": 102, "fid": other_farmer_id, "name": "Other Plot", "crop_type": "Potato", "lat": 26.01, "long": 82.22},
    ]
    fake.store["bookings"] = [
        {"booking_id": 1, "fid": farmer_id, "fieldid": 101, "assigned_operator": operator_id, "status": "Scheduled"},
    ]

    set_supabase(fake)
    app = create_app()
    client = TestClient(app)

    tokens = {
        "farmer": create_token(fid=farmer_id, role="farmer", token_type="access"),
        "other_farmer": create_token(fid=other_farmer_id, role="farmer", token_type="access"),
        "operator": create_token(fid=operator_id, role="operator", token_type="access"),
        "admin": create_token(fid=admin_id, role="admin", token_type="access"),
    }
    return client, fake, tokens


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_conflicting_evidence_trigger_and_duplicate_prevention(env):
    client, fake, tokens = env
    payload = {
        "field_id": 101,
        "zone_id": "B5",
        "aerial_analysis": {"anomaly_score": 0.68, "canopy_cover": 0.52, "source": "stage1"},
        "closeup_analysis": {"predicted_class": "Early Blight", "model_score": 0.40, "inference_status": "uncertain"},
        "soil_data": {"ph": 6.5, "moisture_pct": 40.0, "source": "soil_health"},
        "weather_data": {"rainfall_mm": 3.0, "weather_risk": 0.15, "source": "open_meteo"},
        "use_llm_simplification": False,
    }
    r1 = client.post("/api/field-inquiries/generate", json=payload, headers=_auth(tokens["farmer"]))
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["triggered"] is True
    assert d1["deduplicated"] is False
    inq = d1["inquiry"]
    assert inq["inquiry_type"] == "conflicting_evidence"
    assert inq["location_source"] == "unavailable"
    assert len(d1["questions"]) >= 3
    assert all("farmer_explanation" in q and "operator_explanation" in q for q in d1["questions"])

    # Duplicate trigger for same zone + inquiry_type should deduplicate and append evidence
    r2 = client.post("/api/field-inquiries/generate", json=payload, headers=_auth(tokens["farmer"]))
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["triggered"] is True
    assert d2["deduplicated"] is True
    assert d2["inquiry"]["id"] == inq["id"]
    assert any(a["action_type"] == "evidence_appended" for a in fake.store["field_inquiry_audit_logs"])


def test_isolated_low_confidence_without_corroboration_does_not_trigger(env):
    client, _, tokens = env
    payload = {
        "field_id": 101,
        "zone_id": "A1",
        "aerial_analysis": {"anomaly_score": 0.10, "canopy_cover": 0.88},
        "closeup_analysis": {
            "predicted_class": "Early Blight",
            "model_score": 0.42,
            "inference_status": "uncertain",
            "class_scores": [{"label": "Early Blight", "score": 0.42}, {"label": "Healthy", "score": 0.15}],
            "image_quality": {"passed": True},
        },
        "soil_data": {"ph": 6.4, "moisture_pct": 40.0},
        "weather_data": {"weather_risk": 0.10},
    }
    res = client.post("/api/field-inquiries/generate", json=payload, headers=_auth(tokens["farmer"]))
    assert res.status_code == 200
    assert res.json()["triggered"] is False


def test_recurring_anomaly_ignores_manual_entered_notes(env):
    client, fake, tokens = env
    # Two manually entered notes should NOT trigger recurring_anomaly
    fake.store["crop_memory"] = [
        {"memory_id": "m1", "fieldid": 101, "event_type": "finding", "payload": {"zone_id": "C2", "origin": "entered"}},
        {"memory_id": "m2", "fieldid": 101, "event_type": "finding", "payload": {"zone_id": "C2", "origin": "entered"}},
    ]
    payload = {
        "field_id": 101,
        "zone_id": "C2",
        "aerial_analysis": {"anomaly_score": 0.42, "canopy_cover": 0.72},
        "soil_data": {"ph": 6.5},
        "weather_data": {"weather_risk": 0.2},
    }
    r1 = client.post("/api/field-inquiries/generate", json=payload, headers=_auth(tokens["farmer"]))
    assert r1.status_code == 200
    assert r1.json()["triggered"] is False

    # Now add 2 actual measured scans in crop_memory -> should trigger recurring_anomaly
    fake.store["crop_memory"].extend([
        {"memory_id": "m3", "fieldid": 101, "event_type": "zone_scores", "payload": {"origin": "captured", "zone_priorities": [{"zone_id": "C2", "priority": 0.55}]}},
        {"memory_id": "m4", "fieldid": 101, "event_type": "zone_scores", "payload": {"origin": "captured", "zone_priorities": [{"zone_id": "C2", "priority": 0.61}]}},
    ])
    r2 = client.post("/api/field-inquiries/generate", json=payload, headers=_auth(tokens["farmer"]))
    assert r2.status_code == 200
    assert r2.json()["triggered"] is True
    assert r2.json()["inquiry"]["inquiry_type"] == "recurring_anomaly"


def test_full_farmer_operator_conflict_reassessment_and_audit(env):
    client, fake, tokens = env
    gen = client.post(
        "/api/field-inquiries/generate",
        json={
            "field_id": 101,
            "zone_id": "B5",
            "latitude": 25.951,
            "longitude": 82.184,
            "location_accuracy": 5.0,
            "aerial_analysis": {"anomaly_score": 0.72, "canopy_cover": 0.50, "change_score": 0.25},
            "soil_data": {"ph": 6.4, "moisture_pct": 42.0},
            "weather_data": {"rainfall_mm": 2.0, "weather_risk": 0.15},
        },
        headers=_auth(tokens["farmer"]),
    ).json()
    inq_id = gen["inquiry"]["id"]
    questions = gen["questions"]
    q0_id = questions[0]["id"]
    q1_id = questions[1]["id"]

    # Unauthorized farmer cannot access
    unauth = client.get(f"/api/field-inquiries/{inq_id}", headers=_auth(tokens["other_farmer"]))
    assert unauth.status_code == 403

    # Farmer submits responses
    r_f = client.post(
        f"/api/field-inquiries/{inq_id}/responses",
        json={"responses": [{"question_id": q0_id, "selected_answer": "Yes"}, {"question_id": q1_id, "selected_answer": "No"}]},
        headers=_auth(tokens["farmer"]),
    )
    assert r_f.status_code == 200
    assert r_f.json()["conflicts"] == []

    # Operator submits conflicting response on q1_id
    r_op = client.post(
        f"/api/field-inquiries/{inq_id}/responses",
        json={"responses": [{"question_id": q0_id, "selected_answer": "Yes"}, {"question_id": q1_id, "selected_answer": "Yes", "additional_notes": "Saw aphids"}]},
        headers=_auth(tokens["operator"]),
    )
    assert r_op.status_code == 200
    assert len(r_op.json()["conflicts"]) == 1

    # Upload attachment
    att = client.post(
        f"/api/field-inquiries/{inq_id}/attachments",
        files={"file": ("leaf.jpg", b"fake-jpeg-bytes", "image/jpeg")},
        data={"caption": "Close-up of Zone B5"},
        headers=_auth(tokens["operator"]),
    )
    assert att.status_code == 200

    # Reassess -> conflict moves status to awaiting_verification & updates crop_memory
    reassess = client.post(
        f"/api/field-inquiries/{inq_id}/reassess",
        json={"notes": "Operator noted aphids; farmer did not see them."},
        headers=_auth(tokens["operator"]),
    )
    assert reassess.status_code == 200
    assert reassess.json()["status"] == "awaiting_verification"
    assert reassess.json()["reassessment"]["conflict_count"] == 1
    assert any(m["event_type"] == "finding" for m in fake.store.get("crop_memory", []))

    # Farmer cannot verify inquiry
    bad_status = client.patch(
        f"/api/field-inquiries/{inq_id}/status",
        json={"status": "verified"},
        headers=_auth(tokens["farmer"]),
    )
    assert bad_status.status_code == 403

    # Invalid transition: awaiting_verification -> assigned is invalid
    bad_trans = client.patch(
        f"/api/field-inquiries/{inq_id}/status",
        json={"status": "assigned"},
        headers=_auth(tokens["operator"]),
    )
    assert bad_trans.status_code == 400

    # Operator verifies & resolves -> writes verification to Field Memory
    ok_ver = client.patch(
        f"/api/field-inquiries/{inq_id}/status",
        json={"status": "verified", "resolution_notes": "Confirmed localized pest pressure"},
        headers=_auth(tokens["operator"]),
    )
    assert ok_ver.status_code == 200
    assert any(m["event_type"] == "verification" for m in fake.store.get("crop_memory", []))

    timeline = client.get(f"/api/field-inquiries/{inq_id}/timeline", headers=_auth(tokens["farmer"])).json()
    action_types = [t["action_type"] for t in timeline["items"]]
    assert "inquiry_created" in action_types
    assert "farmer_response_submitted" in action_types
    assert "operator_response_submitted" in action_types
    assert "conflict_detected" in action_types
    assert "image_uploaded" in action_types
    assert "ai_reassessment_executed" in action_types
    assert "inquiry_verified" in action_types


def test_demo_seed_and_reset(env):
    client, _, tokens = env
    seed = client.post("/api/field-inquiries/demo/seed?simulate_recurring=true", headers=_auth(tokens["farmer"]))
    assert seed.status_code == 200
    assert seed.json()["triggered"] is True
    assert seed.json()["inquiry"]["is_demo"] is True

    reset = client.post("/api/field-inquiries/demo/reset", headers=_auth(tokens["farmer"]))
    assert reset.status_code == 200
    assert reset.json()["deleted_demo_inquiries"] >= 1
