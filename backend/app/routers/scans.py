import io
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile

from app.config import get_settings
from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user

router = APIRouter(prefix="/scans", tags=["scans"])


def _read_exif_gps(image_bytes: bytes) -> Dict[str, Any]:
    """Best-effort EXIF GPS extraction. Returns dict with lat/lon/altitude/timestamp if found."""
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS, GPSTAGS
        img = Image.open(io.BytesIO(image_bytes))
        exif = img._getexif() or {}
        decoded = {TAGS.get(k, k): v for k, v in exif.items()}
        gps_info = decoded.get("GPSInfo")
        if not gps_info:
            return {}
        gps = {GPSTAGS.get(k, k): v for k, v in gps_info.items()}

        def _to_deg(value):
            # value is ((deg_num,deg_den),(min_num,min_den),(sec_num,sec_den))
            d = float(value[0][0]) / float(value[0][1])
            m = float(value[1][0]) / float(value[1][1])
            s = float(value[2][0]) / float(value[2][1])
            return d + (m / 60.0) + (s / 3600.0)

        lat = lon = None
        if "GPSLatitude" in gps and "GPSLatitudeRef" in gps:
            lat = _to_deg(gps["GPSLatitude"])
            if str(gps["GPSLatitudeRef"]).upper().startswith("S"):
                lat = -lat
        if "GPSLongitude" in gps and "GPSLongitudeRef" in gps:
            lon = _to_deg(gps["GPSLongitude"])
            if str(gps["GPSLongitudeRef"]).upper().startswith("W"):
                lon = -lon
        alt = None
        if "GPSAltitude" in gps:
            a = gps["GPSAltitude"]
            try:
                alt = float(a[0]) / float(a[1]) if isinstance(a, tuple) else float(a)
            except Exception:
                alt = None
        ts = decoded.get("DateTimeOriginal") or decoded.get("DateTime")
        return {"lat": lat, "lon": lon, "altitude_m": alt, "timestamp": str(ts) if ts else None}
    except Exception:
        return {}


def _process_scan_background(scan_id: str, images: List[Dict[str, Any]], fieldid: int, fid: str):
    """Background processing: quality gate + basic features. Marks partial/processed."""
    from app.services.vision.quality import assess_quality
    from app.services.vision.indices import compute_zone_features
    from app.services.vision.anomaly import score_zone_anomalies
    from app.services.fusion.risk import fuse_zones
    from app.services.memory import write_memory
    import numpy as np
    import cv2

    settings = get_settings()
    db = DB()
    try:
        db.table("scans").update({"status": "processing"}).eq("scan_id", scan_id).execute()
        accepted = []
        rejected_blur = 0
        no_gps = 0
        zone_features: List[Dict[str, Any]] = []

        for idx, imginfo in enumerate(images):
            content = imginfo.get("bytes")
            gps = imginfo.get("gps") or {}
            if gps.get("lat") is None or gps.get("lon") is None:
                no_gps += 1
                continue
            arr = np.frombuffer(content, dtype=np.uint8)
            bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if bgr is None:
                continue
            q = assess_quality(bgr, blur_threshold=settings.blur_laplacian_threshold,
                               dark_mean=settings.exposure_dark_mean, bright_mean=settings.exposure_bright_mean)
            if not q.passed:
                rejected_blur += 1
                continue
            feats = compute_zone_features(bgr, exg_threshold=settings.exg_plant_threshold)
            zone_features.append({
                "zone_id": f"img_{idx}",
                "lat": gps.get("lat"),
                "lon": gps.get("lon"),
                "exg_mean": feats.exg_mean,
                "vari_mean": feats.vari_mean,
                "green_pct": feats.green_pct,
                "yellow_pct": feats.yellow_pct,
                "brown_pct": feats.brown_pct,
                "canopy_cover": feats.canopy_cover,
            })
            accepted.append(imginfo.get("name"))

        anomalies = [a.__dict__ for a in score_zone_anomalies(zone_features)]
        # merge anomaly back
        by_id = {a["zone_id"]: a for a in anomalies}
        zones = []
        for z in zone_features:
            a = by_id.get(z["zone_id"], {})
            zones.append({**z, "anomaly_score": a.get("anomaly_score", 0.0), "anomaly_reason": a.get("reason", "")})

        priorities = fuse_zones(zones, weather_risk=0.0, stage_risk=0.5, neighbour_alert=0.0,
                                weights={"anomaly": settings.fusion_w_anomaly, "change": settings.fusion_w_change,
                                         "weather": settings.fusion_w_weather, "stage": settings.fusion_w_stage,
                                         "neighbour": settings.fusion_w_neighbour, "recency": settings.fusion_w_recency})

        status = "processed" if accepted else "partial"
        reasons = []
        if not accepted:
            reasons.append("No usable geotagged images after quality/GPS filtering")
        if no_gps:
            reasons.append(f"{no_gps} image(s) missing GPS EXIF")
        if rejected_blur:
            reasons.append(f"{rejected_blur} image(s) rejected by quality gate")

        summary = {
            "accepted_images": len(accepted),
            "rejected_blur_count": rejected_blur,
            "missing_gps_count": no_gps,
            "zones": zones,
            "zone_priorities": priorities,
            "reasons": reasons,
            "is_demo": False,
            "note": "Stage 1 analysis only. No disease confirmation. STARTING VALUES used.",
        }
        db.table("scans").update({
            "status": status,
            "rejected_blur_count": rejected_blur,
            "summary": summary,
            "model_version": settings.active_model_name,
        }).eq("scan_id", scan_id).execute()

        write_memory(fieldid=fieldid, fid=fid, event_type="scan", payload={"scan_id": scan_id, "status": status, "image_count": len(images), "accepted": len(accepted)})
        if zones:
            write_memory(fieldid=fieldid, fid=fid, event_type="zone_scores", payload={"scan_id": scan_id, "zone_priorities": priorities[:10]})
    except Exception as e:
        db.table("scans").update({"status": "failed", "summary": {"error": "processing_failed", "message": str(e)[:200]}}).eq("scan_id", scan_id).execute()


@router.post("", status_code=201)
async def create_scan(
    background_tasks: BackgroundTasks,
    fieldid: int = Form(...),
    booking_id: Optional[int] = Form(default=None),
    files: List[UploadFile] = File(default=[]),
    user: AuthUser = Depends(get_current_user),
):
    field = assert_farmer_owns_field(user, fieldid)
    settings = get_settings()
    if not files:
        raise HTTPException(status_code=400, detail={"error": {"code": "no_files", "message": "Upload at least one image or a zip"}})

    images: List[Dict[str, Any]] = []
    total_bytes = 0
    for f in files:
        content = await f.read()
        total_bytes += len(content)
        if total_bytes > settings.max_upload_mb * 1024 * 1024 * 10:  # allow some room for batch
            raise HTTPException(status_code=400, detail={"error": {"code": "too_large", "message": "Upload exceeds size limit"}})
        name = (f.filename or "image").lower()
        if name.endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(content)) as z:
                    for zi in z.infolist():
                        if zi.is_dir():
                            continue
                        if not zi.filename.lower().endswith((".jpg", ".jpeg", ".png")):
                            continue
                        data = z.read(zi.filename)
                        gps = _read_exif_gps(data)
                        images.append({"name": zi.filename, "bytes": data, "gps": gps})
            except Exception:
                raise HTTPException(status_code=400, detail={"error": {"code": "bad_zip", "message": "Could not read zip file"}})
        elif name.endswith((".jpg", ".jpeg", ".png")):
            gps = _read_exif_gps(content)
            images.append({"name": f.filename, "bytes": content, "gps": gps})
        else:
            # ignore unsupported
            continue

    if not images:
        raise HTTPException(status_code=400, detail={"error": {"code": "no_images", "message": "No supported images found (.jpg/.jpeg/.png or .zip)"}})

    row = {
        "fieldid": fieldid,
        "fid": field.get("fid"),
        "booking_id": booking_id,
        "stage": 1,
        "status": "uploaded",
        "image_count": len(images),
        "rejected_blur_count": 0,
        "summary": {"note": "Processing started", "is_demo": False},
        "model_version": settings.active_model_name,
    }
    res = DB().table("scans").insert(row).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail={"error": {"code": "db_error", "message": "Failed to create scan"}})
    scan = res.data[0]
    scan_id = str(scan["scan_id"])

    # run in background (best-effort; on Render free tier background tasks run in-process)
    background_tasks.add_task(_process_scan_background, scan_id, images, fieldid, str(field.get("fid")))

    return {"scan": scan, "message": "Scan uploaded. Processing started.", "images_received": len(images)}


@router.get("/{scan_id}")
def get_scan(scan_id: str, user: AuthUser = Depends(get_current_user)):
    res = DB().table("scans").select("*").eq("scan_id", scan_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Scan not found"}})
    scan = rows[0]
    assert_farmer_owns_field(user, int(scan["fieldid"]))
    return scan


@router.get("/{scan_id}/status")
def get_scan_status(scan_id: str, user: AuthUser = Depends(get_current_user)):
    res = DB().table("scans").select("scan_id,status,image_count,rejected_blur_count,summary,created_at").eq("scan_id", scan_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Scan not found"}})
    scan = rows[0]
    # need to check access via field
    full = DB().table("scans").select("fieldid").eq("scan_id", scan_id).limit(1).execute()
    if full.data:
        assert_farmer_owns_field(user, int(full.data[0]["fieldid"]))
    return scan
