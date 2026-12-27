from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class CropCreate(BaseModel):
    field_id: int
    crop_name: str = Field(min_length=1, max_length=100)
    variety: Optional[str] = Field(default=None, max_length=100)
    sowing_date: Optional[str] = None  # ISO date YYYY-MM-DD
    expected_harvest_date: Optional[str] = None
    growth_stage: Optional[str] = "Germination"
    status: str = "active"
    notes: Optional[str] = None


class CropUpdate(BaseModel):
    crop_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    variety: Optional[str] = Field(default=None, max_length=100)
    sowing_date: Optional[str] = None
    expected_harvest_date: Optional[str] = None
    growth_stage: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class SuggestionUpdate(BaseModel):
    status: str
