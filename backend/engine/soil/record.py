"""Soil card drafts, review and confirmation.

Drafts live under store/soil_drafts/<draft_id>/ and are never read by the
analysis pipeline. Only records/soil_card.json with status "confirmed" is
used as the soil baseline. A draft can be confirmed only after every flag is
acknowledged and "I checked this" is ticked.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2

from ..core.util import (
    ensure_dir,
    now_iso,
    now_utc,
    parse_date,
    read_json,
    sha256_file,
    write_json,
)
from ..store import local_db
from . import ocr_local, ocr_sarvam, parser as parser_mod, prep as prep_mod, validate as validate_mod

SOIL_FIELDS = parser_mod.PARAMS_ORDER


def drafts_root(cfg) -> Path:
    return ensure_dir(cfg.store_dir / "soil_drafts")


def draft_dir(cfg, draft_id: str) -> Path:
    safe = "".join(ch for ch in str(draft_id) if ch.isalnum() or ch in "_-")
    return drafts_root(cfg) / safe


def _new_draft_id() -> str:
    stamp = now_utc().strftime("%Y%m%d_%H%M%S")
    return f"draft_{stamp}_{secrets.token_hex(3)}"


def load_draft(cfg, draft_id: str) -> Optional[Dict[str, Any]]:
    return read_json(draft_dir(cfg, draft_id) / "draft.json", None)


def latest_draft_id(cfg) -> Optional[str]:
    data = read_json(drafts_root(cfg) / "latest.json", None)
    if isinstance(data, dict) and data.get("draft_id"):
        return str(data["draft_id"])
    dirs = sorted([d for d in drafts_root(cfg).iterdir() if (d / "draft.json").is_file()], key=lambda p: p.name)
    if not dirs:
        return None
    return read_json(dirs[-1] / "draft.json", {}).get("draft_id")


def save_draft(cfg, draft: Dict[str, Any], card_bgr) -> Path:
    ddir = ensure_dir(draft_dir(cfg, draft["draft_id"]))
    if card_bgr is not None:
        cv2.imwrite(str(ddir / "card.png"), card_bgr)
        draft["card_image"] = f"card.png"
    draft["card_image_rel"] = f"{draft['draft_id']}/card.png"
    write_json(ddir / "draft.json", draft)
    write_json(drafts_root(cfg) / "latest.json", {"draft_id": draft["draft_id"], "updated_at": now_iso(), "status": draft.get("status")})
    return ddir


def _empty_parsed(cfg) -> Dict[str, Any]:
    return parser_mod.parse_text(cfg, "")


def create_draft(
    cfg,
    image_path: Path | str,
    *,
    offline: bool = False,
    consent: bool = False,
    provider: str = "auto",
    manual_text: Optional[str] = None,
    manual_json: Optional[Dict[str, Any]] = None,
    draft_id: Optional[str] = None,
    crop_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Prepare the card image, run the chosen OCR path and save a review draft."""
    image_path = Path(image_path)
    image_bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if image_bgr is None:
        raise ValueError(f"could not read image: {image_path.name}")
    prep_res = prep_mod.prep_card(cfg, image_bgr)
    card_bgr = prep_res["image_bgr"]
    did = draft_id or _new_draft_id()
    ddir = ensure_dir(draft_dir(cfg, did))
    prepped_path = ddir / "card.png"
    cv2.imwrite(str(prepped_path), card_bgr)

    offline_env = bool(cfg.env_flag("OFFLINE_ONLY", False))
    force_offline = bool(offline or offline_env)
    ocr_record: Dict[str, Any] = {
        "provider": None, "status": "not_run", "note": "", "origin": "offline",
        "consent_given": bool(consent), "cloud_attempted": False, "cloud_skipped_reason": None,
        "text_redacted": "", "languages": list(cfg.get("soil.tesseract.languages", ["hin", "mar", "eng"])),
        "checked_at": now_iso(),
    }
    parsed: Dict[str, Any]
    if manual_json is not None:
        ocr_record.update({"provider": "manual_json", "status": "ok", "mode": "manual", "origin": "entered",
                           "note": "Values typed by the operator (manual JSON entry)."})
        parsed = parser_mod.parsed_from_manual_json(cfg, manual_json)
    elif manual_text is not None and str(manual_text).strip() != "":
        ocr_record.update({"provider": "manual_text", "status": "ok", "mode": "manual", "origin": "entered",
                           "note": "Card text typed or pasted by the operator; the same deterministic parser was used."})
        parsed = parser_mod.parse_text(cfg, manual_text)
    else:
        use_provider = provider
        if use_provider == "auto":
            use_provider = "sarvam" if (not force_offline and ocr_sarvam.sarvam_available(cfg)) else "tesseract"
        text: Optional[str] = None
        if use_provider == "sarvam":
            if force_offline:
                ocr_record["cloud_skipped_reason"] = "offline mode requested or OFFLINE_ONLY is set"
            elif not consent:
                ocr_record["cloud_skipped_reason"] = "consent not given; no cloud call was made"
            elif not ocr_sarvam.sarvam_available(cfg):
                ocr_record["cloud_skipped_reason"] = "SARVAM_API_KEY is not set"
            else:
                ocr_record["cloud_attempted"] = True
                try:
                    cloud = ocr_sarvam.run_sarvam(cfg, prepped_path, consent=True, mode="parse")
                    ocr_record.update({
                        "provider": "sarvam_document_ai", "status": cloud.get("status", "ok"), "mode": "online",
                        "origin": "fetched", "job_id": cloud.get("job_id"), "endpoint_date_checked": ocr_sarvam.CHECKED_DATE,
                        "note": cloud.get("note", ""), "text_redacted": "",
                    })
                    text = cloud.get("text") or ""
                except Exception as exc:  # noqa: BLE001 - record politely and fall back offline
                    ocr_record.update({"provider": "sarvam_document_ai", "status": "failed", "mode": "online", "origin": "fetched",
                                       "cloud_error": f"{type(exc).__name__}: {exc}", "note": "Cloud attempt failed; fell back to offline OCR or manual entry."})
        if text is None:
            local = ocr_local.run_tesseract(cfg, card_bgr)
            ocr_record.update({
                "provider": "tesseract", "status": local.get("status"), "mode": "offline", "origin": "offline",
                "note": local.get("note", ""), "languages": local.get("languages"),
            })
            if local.get("status") == "ok":
                text = local.get("text") or ""
            else:
                text = ""
        parsed = parser_mod.parse_text(cfg, text or "")
        ocr_record["text_redacted"] = parsed.get("text_redacted", "")

    validation = validate_mod.validate_parsed(cfg, parsed)
    draft = {
        "schema": 1,
        "draft_id": did,
        "created_at": now_iso(),
        "status": "draft_review_required" if validation["flags_count"] > 0 else "draft_ready",
        "confirmed": False,
        "origin": "entered",
        "note": "Draft only. It is NOT used for soil advice until confirmed in the review page.",
        "crop_id": crop_id,
        "card_image": "card.png",
        "card_image_rel": f"{did}/card.png",
        "original_image": {
            "file": image_path.name,
            "sha256": sha256_file(image_path),
            "bytes": int(image_path.stat().st_size),
            "kept_untouched": True,
            "origin": "captured",
        },
        "card_sha256": hashlib.sha256(prepped_path.read_bytes()).hexdigest(),
        "prep": prep_res["prep"],
        "ocr": ocr_record,
        "parsed": {
            "parser_version": parsed.get("parser_version"),
            "normalisation": parsed.get("normalisation"),
            "metadata": parsed.get("metadata"),
            "values": parsed.get("values"),
            "missing": parsed.get("missing"),
            "recognised_count": parsed.get("recognised_count"),
            "personal_lines_removed": parsed.get("personal_lines_removed", 0),
            "text_redacted": parsed.get("text_redacted", ""),
        },
        "validation": {k: v for k, v in validation.items() if k != "metadata"},
        "review": {
            "acknowledged_flags": [],
            "operator_checked": False,
            "edited": False,
            "confirmed_at": None,
        },
    }
    save_draft(cfg, draft, None)
    return draft


def _database_crop_id(conn, draft: Dict[str, Any]) -> Optional[int]:
    if draft.get("crop_id") is not None:
        return int(draft["crop_id"])
    row = conn.execute("SELECT id FROM crops ORDER BY updated_at DESC, id DESC LIMIT 1").fetchone()
    return int(row["id"]) if row else None


def _test_date_fields(cfg, metadata: Dict[str, Any]) -> Dict[str, Any]:
    raw = str(metadata.get("test_date", "") or "").strip()
    parsed = None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y"):
        try:
            parsed = datetime.strptime(raw[:10], fmt).date()
            break
        except ValueError:
            continue
    if parsed is None:
        parsed = parse_date(raw) if raw and raw.lower() != "unknown" else None
    if parsed is not None:
        crop = read_json(cfg.inputs_dir / "crop.json", {}) or {}
        anchor = parse_date(crop.get("survey_date")) or now_utc().date()
        days = (anchor - parsed).days
        return {"days_before_survey": int(days) if days >= 0 else None, "date": parsed.isoformat(),
                "source": "test date read from the card and checked by the operator"}
    return {"days_before_survey": None, "source": "test date not read from the card; operator may add it"}


def confirm_draft(
    cfg,
    draft_id: str,
    *,
    rows: Optional[List[Dict[str, Any]]] = None,
    metadata: Optional[Dict[str, Any]] = None,
    acknowledged: Optional[List[str]] = None,
    checked: bool = False,
    edited: bool = False,
    conn=None,
) -> Dict[str, Any]:
    """Confirm a reviewed draft: writes records/soil_card.json and updates local.db."""
    draft = load_draft(cfg, draft_id)
    if not draft:
        raise FileNotFoundError(f"draft not found: {draft_id}")
    if draft.get("confirmed"):
        raise ValueError(f"draft {draft_id} was already confirmed")
    if not checked:
        raise PermissionError("'I checked this' must be ticked before confirming.")
    ack = set(str(a) for a in (acknowledged or []))
    meta_in = metadata if metadata is not None else (draft.get("parsed", {}).get("metadata") or {})
    meta = {k: str(meta_in.get(k, "unknown") or "unknown") for k in ("card_number", "reference_id", "test_date", "lab_name")}
    if rows is None:
        rows = [
            {"param": r["param"], "value": r["value"], "unit": r["unit"], "rating": r["rating"], "confidence": r.get("confidence", "high")}
            for r in draft["validation"]["rows"]
        ]
    validation = validate_mod.validation_from_rows(cfg, rows, meta)
    unacked = [fid for fid in validation["flag_ids"] if fid not in ack]
    if unacked:
        raise ValueError("Unacknowledged flags remain: " + ", ".join(unacked))
    if not validation["all_present"]:
        raise ValueError("All 12 soil parameters must be present before confirming.")

    rows_by = {r["param"]: r for r in validation["rows"]}
    values: Dict[str, Dict[str, Any]] = {}
    for p in SOIL_FIELDS:
        r = rows_by[p]
        values[p] = {
            "value": r["value"], "unit": r["unit"],
            "rating": r["rating"] or r.get("derived_rating"),
            "confidence": r["confidence"],
            "rating_source": "printed rating, checked by the operator" if r.get("rating") else "derived from data/soil_ranges.json by the engine",
        }
    existing = read_json(cfg.records_dir / "soil_card.json", {}) or {}
    test_date = _test_date_fields(cfg, meta)
    if test_date.get("days_before_survey") is None and isinstance(existing.get("test_date"), dict) and existing["test_date"].get("days_before_survey") is not None:
        test_date = {"days_before_survey": existing["test_date"]["days_before_survey"], "source": test_date["source"]}
    card = {
        "note": "Confirmed Soil Health Card baseline. Values below were checked by the operator in the review page after OCR (origin: entered). They are a baseline from the test date, not today's soil. Ratings follow data/soil_ranges.json (TO VERIFY against the printed card).",
        "origin": "entered",
        "status": "confirmed",
        "origin_note": "OCR draft reviewed and confirmed by the operator; not a measurement made by this engine.",
        "card_number": meta["card_number"],
        "reference_id": meta["reference_id"],
        "lab_name": meta["lab_name"],
        "test_date": test_date,
        "recommendation_lines": list(existing.get("recommendation_lines") or []),
        "recommendation_note": existing.get("recommendation_note", "Recommendation lines are entered in words only; no doses or product brands."),
        "values": values,
        "rating_source": "ratings checked against the printed card where read, otherwise derived from data/soil_ranges.json (TO VERIFY)",
        "confirmed_at": now_iso(),
        "confirmed_from_draft": draft_id,
        "review": {
            "operator_checked": True,
            "acknowledged_flags": sorted(ack & set(validation["flag_ids"])),
            "edited": bool(edited),
            "all_flags_acknowledged": True,
            "flags_at_review_start": list((draft.get("validation") or {}).get("flag_ids") or []),
        },
    }
    write_json(cfg.records_dir / "soil_card.json", card)

    created_conn = False
    if conn is None:
        conn = local_db.connect(cfg.db_path)
        created_conn = True
    try:
        crop_id = _database_crop_id(conn, draft)
        test_iso = None
        if test_date.get("date"):
            test_iso = test_date["date"]
        elif test_date.get("days_before_survey") is not None:
            from datetime import timedelta

            crop = read_json(cfg.inputs_dir / "crop.json", {}) or {}
            anchor = parse_date(crop.get("survey_date")) or now_utc().date()
            test_iso = (anchor - timedelta(days=int(test_date["days_before_survey"]))).isoformat()
        local_db.upsert_soil_card(conn, {
            "card_id": "soil_card_baseline", "crop_id": crop_id, "card_number": meta["card_number"],
            "reference_id": meta["reference_id"], "test_date": test_iso, "lab_name": meta["lab_name"],
            "values": values, "status": "confirmed", "origin": "entered", "image_path": draft.get("card_image_rel"),
            "raw_text": "confirmed from draft " + draft_id,
        })
    finally:
        if created_conn:
            conn.close()

    draft["status"] = "confirmed"
    draft["confirmed"] = True
    draft["review"] = {
        "acknowledged_flags": sorted(ack & set(validation["flag_ids"])),
        "operator_checked": True,
        "edited": bool(edited),
        "confirmed_at": card["confirmed_at"],
        "confirmed_values": values,
        "confirmed_metadata": meta,
    }
    write_json(draft_dir(cfg, draft_id) / "draft.json", draft)
    write_json(drafts_root(cfg) / "latest.json", {"draft_id": draft_id, "updated_at": now_iso(), "status": "confirmed"})
    return {
        "status": "confirmed",
        "draft_id": draft_id,
        "soil_card_path": str(cfg.records_dir / "soil_card.json"),
        "values_count": len(values),
        "acknowledged_flags": draft["review"]["acknowledged_flags"],
        "confirmed_at": card["confirmed_at"],
    }
