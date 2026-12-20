from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class FieldCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    lat: Optional[float] = None
    long: Optional[float] = None
    area_ha: Optional[float] = Field(default=None, ge=0)
    crop_type: Optional[str] = "potato"
    variety: Optional[str] = None
    planting_date: Optional[str] = None  # ISO date
    boundary_geojson: Optional[dict[str, Any]] = None


class FieldUpdate(BaseModel):
    name: Optional[str] = None
    lat: Optional[float] = None
    long: Optional[float] = None
    area_ha: Optional[float] = Field(default=None, ge=0)
    crop_type: Optional[str] = None
    variety: Optional[str] = None
    planting_date: Optional[str] = None
    boundary_geojson: Optional[dict[str, Any]] = None


class BoundaryUpdate(BaseModel):
    boundary_geojson: dict[str, Any]


class SoilCreate(BaseModel):
    fieldid: int
    ph: Optional[float] = None
    nitrogen: Optional[float] = None
    phosphorus: Optional[float] = None
    potassium: Optional[float] = None
    organic_carbon: Optional[float] = None
    source: str = "manual"
    raw_text: Optional[str] = None


class SoilConfirm(BaseModel):
    is_verified: bool = True


class BookingCreate(BaseModel):
    fieldid: int
    preferred_date: Optional[str] = None
    preferred_time_slot: Optional[str] = None
    service_type: Optional[str] = "scan"
    notes: Optional[str] = None


class BookingUpdate(BaseModel):
    status: Optional[str] = None
    preferred_date: Optional[str] = None
    preferred_time_slot: Optional[str] = None
    assigned_operator: Optional[str] = None
    notes: Optional[str] = None
    scan_id: Optional[str] = None
