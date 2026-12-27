"""Phase 1 API tests (auth + basic access control) using a fake in-memory DB."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest
from fastapi.testclient import TestClient

from app.db import set_supabase
from app.main import create_app


class FakeResponse:
    def __init__(self, data=None, count=None):
        self.data = data
        self.count = count


class FakeQuery:
    def __init__(self, store: Dict[str, List[dict]], table: str):
        self.store = store
        self.table = table
        self._filters = []
        self._op = "select"
        self._payload = None
        self._limit = None
        self._order = None
        self._count = None
        self._range = None

    def select(self, *args, **kwargs):
        self._op = "select"
        self._count = kwargs.get("count")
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

    def order(self, *args, **kwargs):
        return self

    def range(self, start, end):
        self._range = (start, end)
        return self

    def limit(self, n):
        self._limit = n
        return self

    def _match(self, row):
        for op, col, val in self._filters:
            if op == "eq" and str(row.get(col)) != str(val):
                # allow int/str compare loosely
                if row.get(col) != val:
                    return False
            if op == "in" and row.get(col) not in val:
                return False
        return True

    def execute(self):
        rows = self.store.setdefault(self.table, [])
        if self._op == "select":
            out = [r.copy() for r in rows if self._match(r)]
            if self._limit is not None:
                out = out[: self._limit]
            return FakeResponse(out, count=len(out))
        if self._op == "insert":
            payload = self._payload
            items = payload if isinstance(payload, list) else [payload]
            inserted = []
            for item in items:
                row = item.copy()
                # auto ids
                if self.table == "users" and "fid" not in row:
                    import uuid
                    row["fid"] = str(uuid.uuid4())
                if self.table == "fields" and "fieldid" not in row:
                    row["fieldid"] = len(rows) + 1
                if self.table == "bookings" and "booking_id" not in row:
                    row["booking_id"] = len(rows) + 1
                if self.table == "soil_health" and "soil_id" not in row:
                    import uuid
                    row["soil_id"] = str(uuid.uuid4())
                rows.append(row)
                inserted.append(row.copy())
            return FakeResponse(inserted)
        if self._op == "update":
            updated = []
            for r in rows:
                if self._match(r):
                    r.update(self._payload or {})
                    updated.append(r.copy())
            return FakeResponse(updated)
        if self._op == "delete":
            kept = []
            deleted = []
            for r in rows:
                if self._match(r):
                    deleted.append(r.copy())
                else:
                    kept.append(r)
            self.store[self.table] = kept
            return FakeResponse(deleted)
        return FakeResponse([])


class FakeSupabase:
    def __init__(self):
        self.store: Dict[str, List[dict]] = {}

    def table(self, name):
        return FakeQuery(self.store, name)

    def storage(self):
        raise NotImplementedError

    def rpc(self, *args, **kwargs):
        return FakeResponse([])


@pytest.fixture()
def client():
    fake = FakeSupabase()
    set_supabase(fake)  # type: ignore[arg-type]
    app = create_app()
    # disable rate limiter for tests
    app.state.limiter.enabled = False
    with TestClient(app) as c:
        yield c, fake
    set_supabase(None)


def test_register_login_me_flow(client):
    c, _ = client
    r = c.post("/v1/auth/register", json={"name": "Farmer A", "phone": "9000000001", "pin": "1234"})
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["phone_no"] == "9000000001"
    assert "access_token" in body

    r2 = c.post("/v1/auth/login", json={"phone": "9000000001", "pin": "1234"})
    assert r2.status_code == 200
    token = r2.json()["access_token"]

    r3 = c.get("/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert r3.status_code == 200
    assert r3.json()["name"] == "Farmer A"


def test_farmer_cannot_read_other_farmers_field(client):
    c, _ = client
    # farmer A
    ra = c.post("/v1/auth/register", json={"name": "A", "phone": "9000000011", "pin": "1111"})
    ta = ra.json()["access_token"]
    # farmer B
    rb = c.post("/v1/auth/register", json={"name": "B", "phone": "9000000022", "pin": "2222"})
    tb = rb.json()["access_token"]

    # A creates field
    rf = c.post("/v1/fields", json={"name": "A Field", "crop_type": "potato"}, headers={"Authorization": f"Bearer {ta}"})
    assert rf.status_code == 201
    fieldid = rf.json()["fieldid"]

    # B cannot read A's field
    r_forbidden = c.get(f"/v1/fields/{fieldid}", headers={"Authorization": f"Bearer {tb}"})
    assert r_forbidden.status_code == 403
