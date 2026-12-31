"""Pydantic schemas for the AgriVyaan Field Inquiry Engine."""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

InquiryType = Literal[
    "low_model_confidence",
    "conflicting_evidence",
    "unexplained_growth_change",
    "recurring_anomaly",
    "human_verification_request",
]

InquiryPriority = Literal["critical", "high", "normal", "low"]

InquiryStatus = Literal[
    "pending",
    "assigned",
    "in_progress",
    "awaiting_verification",
    "verified",
    "resolved",
    "rejected",
    "cancelled",
    "archived",
]

AnswerOption = Literal["Yes", "No", "Not sure", "Not applicable"]


class GenerateInquiryRequest(BaseModel):
    field_id: int
    crop_id: Optional[str] = None
    zone_id: str = Field(..., min_length=1, max_length=64)
    scan_id: Optional[str] = None
    inquiry_type: Optional[InquiryType] = None
    force_human_request: bool = False
    reason_override: Optional[str] = Field(default=None, max_length=500)
    # Location (must be real coordinates if provided; never fabricated)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    location_accuracy: Optional[float] = Field(default=None, ge=0.0)
    location_source: Optional[str] = Field(default=None, max_length=120)
    location_captured_at: Optional[str] = None
    # Structured AI & contextual inputs
    aerial_analysis: Optional[Dict[str, Any]] = None
    closeup_analysis: Optional[Dict[str, Any]] = None
    soil_data: Optional[Dict[str, Any]] = None
    weather_data: Optional[Dict[str, Any]] = None
    historical_scans: Optional[List[Dict[str, Any]]] = None
    image_references: Optional[List[Dict[str, Any]]] = None
    is_demo: bool = False
    use_llm_simplification: bool = True


class SubmitResponseItem(BaseModel):
    question_id: str
    selected_answer: AnswerOption
    additional_notes: Optional[str] = Field(default=None, max_length=1000)
    inspection_latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    inspection_longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    device_metadata: Optional[Dict[str, Any]] = None


class SubmitResponsesRequest(BaseModel):
    responses: List[SubmitResponseItem] = Field(..., min_length=1)
    client_submitted_at: Optional[str] = None


class UpdateStatusRequest(BaseModel):
    status: InquiryStatus
    reason: Optional[str] = Field(default=None, max_length=500)
    resolution_notes: Optional[str] = Field(default=None, max_length=1000)


class AssignInquiryRequest(BaseModel):
    assigned_to: str = Field(..., min_length=1)
    reason: Optional[str] = Field(default=None, max_length=500)


class ReassessInquiryRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=1000)
    new_closeup_analysis: Optional[Dict[str, Any]] = None
    mark_verified: bool = False
