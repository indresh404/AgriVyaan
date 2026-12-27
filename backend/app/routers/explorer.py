"""Offline field explorer sync.

The Flutter app stores KML fields and farmer notes in SQLite and can work with
no connection. This router stores a synced copy in Supabase. The app never
talks to Supabase directly; ownership always comes from the JWT here.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.db import DB
from app.deps import AuthUser, get_current_user

router = APIRouter(prefix="/explorer", tags=["explorer"])

_ALLOWED_CATEGORIES = {
    "disease", "pest", "lowVegetation", "suspicious", "water", "healthy", "custom"
}


class ExplorerFieldIn(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=160)
    crop_name: Optional[str] = None
    area_m2: float = 0
    boundary_geojson: dict = Field(default_factory=dict)
    corners_geojson: list = Field(default_factory=list)
    source_name: Optional[str] = None
    updated_at: Optional[datetime] = None


class ExplorerNodeIn(BaseModel):
    id: str = Field(min_length=1, max_length=160)
    field_id: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=160)
    category: str
    description: Optional[str] = None
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_m: float = 8
    photo_path: Optional[str] = None
    updated_at: Optional[datetime] = None


class ExplorerSyncPayload(BaseModel):
    fields: List[ExplorerFieldIn] = Field(default_factory=list)
    nodes: List[ExplorerNodeIn] = Field(default_factory=list)
    deleted_node_ids: List[str] = Field(default_factory=list)
    deleted_field_ids: List[str] = Field(default_factory=list)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _owned_row(db: DB, table: str, row_id: str, user_id: str) -> Optional[dict]:
    res = db.table(table).select("id,user_id").eq("id", row_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        return None
    row = rows[0]
    if str(row.get("user_id")) != str(user_id):
        raise HTTPException(
            status_code=403,
            detail={"error": {"code": "forbidden", "message": "This item belongs to another user"}},
        )
    return row


@router.post("/sync")
def sync_explorer(payload: ExplorerSyncPayload, user: AuthUser = Depends(get_current_user)):
    db = DB()
    user_id = user.fid
    saved_fields = 0
    saved_nodes = 0

    for field in payload.fields:
        _owned_row(db, "explorer_fields", field.id, user_id)
        row = {
            "id": field.id,
            "user_id": user_id,
            "name": field.name.strip(),
            "crop_name": field.crop_name,
            "area_m2": max(0.0, float(field.area_m2 or 0)),
            "boundary_geojson": field.boundary_geojson or {"type": "Polygon", "coordinates": []},
            "corners_geojson": field.corners_geojson or [],
            "source_name": field.source_name,
            "updated_at": _now(),
        }
        db.table("explorer_fields").upsert(row, on_conflict="id").execute()
        saved_fields += 1

    for node in payload.nodes:
        if node.category not in _ALLOWED_CATEGORIES:
            continue
        _owned_row(db, "explorer_nodes", node.id, user_id)
        _owned_row(db, "explorer_fields", node.field_id, user_id)
        row = {
            "id": node.id,
            "user_id": user_id,
            "field_id": node.field_id,
            "name": node.name.strip(),
            "category": node.category,
            "description": node.description,
            "lat": float(node.lat),
            "lng": float(node.lng),
            "radius_m": max(0.0, float(node.radius_m or 0)),
            "photo_path": node.photo_path,
            "updated_at": _now(),
        }
        db.table("explorer_nodes").upsert(row, on_conflict="id").execute()
        saved_nodes += 1

    # Deletions are applied only to rows this user owns.
    for field_id in payload.deleted_field_ids:
        db.table("explorer_fields").delete().eq("id", field_id).eq("user_id", user_id).execute()
    for node_id in payload.deleted_node_ids:
        db.table("explorer_nodes").delete().eq("id", node_id).eq("user_id", user_id).execute()

    return {
        "success": True,
        "saved_fields": saved_fields,
        "saved_nodes": saved_nodes,
        "synced_at": _now(),
    }


@router.get("/state")
def get_explorer_state(user: AuthUser = Depends(get_current_user)):
    db = DB()
    fields_res = (
        db.table("explorer_fields")
        .select("*")
        .eq("user_id", user.fid)
        .order("updated_at", desc=True)
        .execute()
    )
    nodes_res = (
        db.table("explorer_nodes")
        .select("*")
        .eq("user_id", user.fid)
        .order("updated_at", desc=True)
        .execute()
    )
    return {
        "fields": fields_res.data or [],
        "nodes": nodes_res.data or [],
        "server_time": _now(),
    }
