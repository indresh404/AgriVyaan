"""Potato Disease Knowledge Base service (Early Blight + Late Blight).

Architecture:
  AI Model -> Disease Prediction -> Knowledge Base Lookup -> Evidence Verification -> Display
The knowledge base never diagnoses diseases or prescribes unverified chemicals.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.config import get_settings
from app.db import DB

TNAU_URL = "https://agritech.tnau.ac.in/crop_protection/potato/potato_1.html"

MODEL_LABEL_MAP: Dict[str, str] = {
    "early_blight": "potato-early-blight",
    "early blight": "potato-early-blight",
    "alternaria_solani": "potato-early-blight",
    "alternaria solani": "potato-early-blight",
    "potato___early_blight": "potato-early-blight",
    "late_blight": "potato-late-blight",
    "late blight": "potato-late-blight",
    "phytophthora_infestans": "potato-late-blight",
    "phytophthora infestans": "potato-late-blight",
    "potato___late_blight": "potato-late-blight",
}

HEALTHY_LABELS = {"healthy", "potato___healthy"}

CHEMICAL_UNAVAILABLE_MSG = (
    "Chemical recommendations are currently unavailable. "
    "Please consult an authorised agricultural expert."
)

# Deterministic fallback seed matching 006_potato_disease_kb.sql (TNAU only)
FALLBACK_KB_RECORDS: Dict[str, Dict[str, Any]] = {
    "potato-early-blight": {
        "id": "kb-potato-early-blight",
        "crop_name": "Potato",
        "disease_name": "Early Blight",
        "slug": "potato-early-blight",
        "scientific_name": "Alternaria solani",
        "disease_type": "fungal",
        "short_description": (
            "Fungal leaf spot disease characterised by brown-black angular or oval lesions with concentric rings."
        ),
        "symptoms": [
            {"text": "Brown-black necrotic spots on leaves.", "status": "source_reported", "requires_review": False},
            {"text": "Angular or oval lesions.", "status": "source_reported", "requires_review": False},
            {"text": "Concentric rings within lesions.", "status": "source_reported", "requires_review": False},
            {"text": "Multiple spots may merge and spread across leaves.", "status": "source_reported", "requires_review": False},
            {
                "text": "Shot holes in tubers (source-reported observation; flagged for review, not a definitive diagnostic feature).",
                "status": "needs_review",
                "requires_review": True,
            },
        ],
        "pathogen_survival_spread": [
            {"text": "Conidia and mycelium may survive in infected soil and crop debris."},
            {"text": "Infected crop debris may act as a source of primary infection."},
            {"text": "Wind can spread conidia."},
            {"text": "Rain and insects may contribute to local spread."},
        ],
        "favourable_conditions": {
            "weather_summary": "Dry and warm weather with intermittent rainfall.",
            "temperature_c": {"min": 25, "max": 30, "unit": "°C", "source": "TNAU"},
            "crop_factors": ["Poor plant vigour", "Poorly manured crops (mentioned in TNAU source)"],
            "disclaimer": "These conditions can favour disease development. They do not confirm that the disease is present.",
        },
        "prevention": [
            {"text": "Use disease-free seed tubers.", "status": "source_reported"},
            {"text": "Remove and destroy infected plant debris.", "status": "source_reported"},
        ],
        "non_chemical_management": [
            {"text": "Field sanitation: remove and destroy infected plant debris after harvest.", "status": "source_reported"},
            {"text": "Maintain balanced crop nutrition and plant vigour.", "status": "source_reported"},
            {"text": "Resistant variety Kufri Sindhuri (source-specific to TNAU; requires current regional verification).", "status": "needs_review"},
        ],
        "source_status": "source_reported",
        "verification_status": "needs_review",
        "regional_applicability": "Tamil Nadu / India (TNAU reference; verify locally)",
        "last_reviewed_at": "2026-12-31T00:00:00Z",
        "sources": [
            {
                "id": "src-tnau-eb",
                "organisation": "Tamil Nadu Agricultural University (TNAU)",
                "source_title": "Crop Protection :: Diseases of Potato",
                "source_url": TNAU_URL,
                "source_type": "university_extension",
                "reliability_status": "source_reported",
                "is_current": True,
                "notes": "Variety Kufri Sindhuri and legacy fungicide mentions preserved separately as unverified.",
            }
        ],
        "chemical_guidance": [],
    },
    "potato-late-blight": {
        "id": "kb-potato-late-blight",
        "crop_name": "Potato",
        "disease_name": "Late Blight",
        "slug": "potato-late-blight",
        "scientific_name": "Phytophthora infestans",
        "disease_type": "oomycete",
        "short_description": (
            "Fast-spreading oomycete disease causing water-soaked leaf lesions, dark stem collapse, and tuber rot."
        ),
        "symptoms": [
            {"text": "Water-soaked spots on leaves.", "status": "source_reported", "requires_review": False},
            {"text": "Spots enlarge and become purple-brown and eventually dark or black.", "status": "source_reported", "requires_review": False},
            {"text": "White growth may appear on the underside of leaves.", "status": "source_reported", "requires_review": False},
            {"text": "Infection may spread to petioles, rachis and stems.", "status": "source_reported", "requires_review": False},
            {"text": "Stem infection may cause breakage and plant collapse.", "status": "source_reported", "requires_review": False},
            {"text": "Tubers may develop purplish-brown spots.", "status": "source_reported", "requires_review": False},
            {"text": "Internal tuber tissue may show rusty-brown necrosis.", "status": "source_reported", "requires_review": False},
        ],
        "pathogen_survival_spread": [
            {"text": "Infected tubers and infected soil may contribute to primary infection."},
            {"text": "Infected tubers can carry infection between crop cycles."},
            {"text": "Airborne sporangia contribute to disease spread."},
        ],
        "favourable_conditions": {
            "weather_summary": "Cloudiness before rainfall, rainfall and subsequent wet conditions.",
            "relative_humidity_pct": {"min": 90, "unit": "%", "source": "TNAU"},
            "temperature_c": {"min": 10, "max": 25, "night_c": 10, "unit": "°C", "source": "TNAU"},
            "disclaimer": "These conditions can favour disease development. They do not confirm that the disease is present.",
        },
        "prevention": [
            {"text": "Use disease-free planting material.", "status": "source_reported"},
            {"text": "Avoid tuber injuries during harvesting.", "status": "source_reported"},
            {"text": "Avoid storing visibly infected tubers.", "status": "source_reported"},
        ],
        "non_chemical_management": [
            {"text": "Use certified disease-free seed tubers and rogue volunteer plants.", "status": "source_reported"},
            {"text": "Avoid harvesting in wet conditions and discard visibly infected tubers before storage.", "status": "source_reported"},
            {"text": "Historical resistant variety recommendations from TNAU require current regional verification.", "status": "needs_review"},
        ],
        "source_status": "source_reported",
        "verification_status": "needs_review",
        "regional_applicability": "Tamil Nadu / India (TNAU reference; verify locally)",
        "last_reviewed_at": "2026-12-31T00:00:00Z",
        "sources": [
            {
                "id": "src-tnau-lb",
                "organisation": "Tamil Nadu Agricultural University (TNAU)",
                "source_title": "Crop Protection :: Diseases of Potato",
                "source_url": TNAU_URL,
                "source_type": "university_extension",
                "reliability_status": "source_reported",
                "is_current": True,
                "notes": "Legacy chemical mentions preserved separately as unverified.",
            }
        ],
        "chemical_guidance": [],
    },
}


def map_model_label(label: Optional[str]) -> Dict[str, Optional[str]]:
    """Map an AI model label to a KB slug or healthy/unsupported sentinel."""
    if not label or not str(label).strip():
        return {"status": "missing", "slug": None, "normalized_label": None}
    norm = " ".join(str(label).strip().lower().replace("-", " ").split())
    norm_underscore = norm.replace(" ", "_")
    if norm in HEALTHY_LABELS or norm_underscore in HEALTHY_LABELS:
        return {"status": "healthy", "slug": None, "normalized_label": "healthy"}
    slug = MODEL_LABEL_MAP.get(norm) or MODEL_LABEL_MAP.get(norm_underscore)
    if slug:
        return {"status": "matched", "slug": slug, "normalized_label": norm_underscore}
    return {"status": "unsupported", "slug": None, "normalized_label": norm_underscore}


def _enrich_record(
    record: Dict[str, Any],
    sources: List[Dict[str, Any]],
    chemical_rows: List[Dict[str, Any]],
    *,
    include_unverified_chemicals: bool = False,
) -> Dict[str, Any]:
    verified_chems = [
        c for c in chemical_rows
        if c.get("verification_status") == "verified"
        and not c.get("is_legacy_reference", False)
        and bool(c.get("registration_reference"))
        and bool(c.get("source_url"))
    ]
    return {
        **record,
        "sources": sources,
        "chemical_guidance": chemical_rows if include_unverified_chemicals else verified_chems,
        "chemical_guidance_status": "available" if verified_chems else "unavailable",
        "chemical_guidance_message": (
            "Verified Indian registration guidance available."
            if verified_chems
            else CHEMICAL_UNAVAILABLE_MSG
        ),
    }


def list_potato_diseases(*, include_unverified_chemicals: bool = False) -> List[Dict[str, Any]]:
    """Return supported potato disease KB records (Early Blight + Late Blight)."""
    try:
        rows = (
            DB()
            .table("crop_disease_knowledge")
            .select("*")
            .eq("crop_name", "Potato")
            .order("disease_name")
            .execute()
            .data
            or []
        )
        if rows:
            out: List[Dict[str, Any]] = []
            for r in rows:
                did = str(r["id"])
                srcs = DB().table("crop_disease_sources").select("*").eq("disease_knowledge_id", did).execute().data or []
                chems = DB().table("crop_disease_chemical_guidance").select("*").eq("disease_knowledge_id", did).execute().data or []
                out.append(_enrich_record(r, srcs, chems, include_unverified_chemicals=include_unverified_chemicals))
            return out
    except Exception:
        pass

    return [
        _enrich_record(
            {k: v for k, v in rec.items() if k not in ("sources", "chemical_guidance")},
            rec["sources"],
            rec["chemical_guidance"],
            include_unverified_chemicals=include_unverified_chemicals,
        )
        for rec in FALLBACK_KB_RECORDS.values()
    ]


def get_disease_record(
    slug_or_id: str,
    *,
    include_unverified_chemicals: bool = False,
) -> Optional[Dict[str, Any]]:
    """Fetch a single disease record by slug or UUID."""
    key = (slug_or_id or "").strip().lower()
    alias = {
        "early-blight": "potato-early-blight",
        "early_blight": "potato-early-blight",
        "late-blight": "potato-late-blight",
        "late_blight": "potato-late-blight",
    }.get(key, key)

    try:
        rows = DB().table("crop_disease_knowledge").select("*").eq("slug", alias).limit(1).execute().data or []
        if not rows:
            rows = DB().table("crop_disease_knowledge").select("*").eq("id", slug_or_id).limit(1).execute().data or []
        if rows:
            r = rows[0]
            did = str(r["id"])
            srcs = DB().table("crop_disease_sources").select("*").eq("disease_knowledge_id", did).execute().data or []
            chems = DB().table("crop_disease_chemical_guidance").select("*").eq("disease_knowledge_id", did).execute().data or []
            return _enrich_record(r, srcs, chems, include_unverified_chemicals=include_unverified_chemicals)
    except Exception:
        pass

    rec = FALLBACK_KB_RECORDS.get(alias)
    if not rec:
        return None
    return _enrich_record(
        {k: v for k, v in rec.items() if k not in ("sources", "chemical_guidance")},
        rec["sources"],
        rec["chemical_guidance"],
        include_unverified_chemicals=include_unverified_chemicals,
    )


def evaluate_environmental_context(
    slug: str,
    weather_data: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compare actual weather readings against TNAU favourable conditions without diagnosing."""
    if not weather_data:
        return {
            "available": False,
            "matches_favourable_conditions": None,
            "note": "Weather readings unavailable; cannot compare environmental context.",
            "disclaimer": "Weather conditions are contextual evidence only and do not confirm disease.",
        }
    temp = weather_data.get("temperature_c")
    hum = weather_data.get("humidity_pct")
    rain = weather_data.get("rainfall_mm")
    notes: List[str] = []
    matches = False

    if slug == "potato-early-blight":
        if temp is not None and 25.0 <= float(temp) <= 30.0:
            matches = True
            notes.append(f"Temperature ({temp}°C) is within TNAU warm range (25–30°C).")
        if rain is not None and float(rain) > 0:
            notes.append(f"Intermittent/recent rainfall ({rain} mm) recorded.")
    elif slug == "potato-late-blight":
        if hum is not None and float(hum) >= 90.0:
            matches = True
            notes.append(f"Relative humidity ({hum}%) is >= 90% (TNAU observation).")
        if temp is not None and 10.0 <= float(temp) <= 25.0:
            matches = True
            notes.append(f"Temperature ({temp}°C) is within TNAU cool-to-moderate range (10–25°C).")

    return {
        "available": True,
        "matches_favourable_conditions": matches,
        "source": weather_data.get("source") or "open_meteo",
        "observed_at": weather_data.get("observed_at"),
        "is_forecast": bool(weather_data.get("is_forecast", False)),
        "notes": notes or ["Current readings do not strongly match TNAU favourable thresholds."],
        "disclaimer": "Weather conditions are contextual evidence only and do not confirm disease.",
    }


def lookup_kb_for_prediction(
    *,
    predicted_class: Optional[str],
    model_score: Optional[float],
    inference_status: Optional[str],
    weather_data: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Retrieve KB record for an AI prediction while preserving uncertainty & chemical safety."""
    if inference_status in ("rejected_quality", "invalid_image", "model_unavailable", "not_performed"):
        return None

    mapped = map_model_label(predicted_class)
    if mapped["status"] != "matched" or not mapped["slug"]:
        return None

    record = get_disease_record(mapped["slug"], include_unverified_chemicals=False)
    if not record:
        return None

    settings = get_settings()
    is_uncertain = (
        inference_status == "uncertain"
        or (model_score is not None and float(model_score) < settings.disease_confidence_threshold)
    )

    return {
        "prediction_label": f"Possible {record['disease_name']}",
        "ai_confidence": model_score,
        "confidence_threshold": settings.disease_confidence_threshold,
        "is_uncertain": is_uncertain,
        "verification_status": "pending",
        "requires_field_inquiry": is_uncertain,
        "disease": record,
        "environmental_context": evaluate_environmental_context(record["slug"], weather_data),
        "chemical_recommendation_active": False,
        "chemical_guidance_message": CHEMICAL_UNAVAILABLE_MSG,
    }
