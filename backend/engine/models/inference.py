"""Optional model plug-ins for Stage 2 close-ups.

Weights are never committed. A model runs only when the registry entry is
enabled, the ONNX weights file exists and the metrics file exists. Without
that, Stage 2 reports that no model is enabled. Predictions from a model are
labelled "not validated on this survey" in every output.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from engine.core.util import read_json, rnd, write_json

IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------
def registry_path(cfg) -> Path:
    return cfg.models_dir / "registry.json"


def load_registry(cfg) -> Dict[str, Any]:
    data = read_json(registry_path(cfg), None)
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        return {"schema": 1, "note": "registry missing or unreadable", "models": []}
    return data


def _resolve_metrics_path(cfg, metrics_path: str) -> Path:
    p = Path(metrics_path)
    return p if p.is_absolute() else (cfg.engine_dir / p).resolve()


def _resolve_weights_path(cfg, model_path: str) -> Path:
    p = Path(model_path)
    return p if p.is_absolute() else (cfg.engine_dir / p).resolve()


def model_status(cfg, entry: Dict[str, Any]) -> Dict[str, Any]:
    """Effective availability of one registry entry, with the reason."""
    weights = _resolve_weights_path(cfg, str(entry.get("path", "")))
    metrics = _resolve_metrics_path(cfg, str(entry.get("metrics_path", "")))
    metrics_data = read_json(metrics, None)
    weights_exists = weights.is_file()
    metrics_exists = metrics.is_file() and isinstance(metrics_data, dict)
    reasons: List[str] = []
    if not entry.get("trained", False):
        reasons.append("no trained weights recorded")
    if not weights_exists:
        reasons.append("weights file not found")
    if not metrics_exists:
        reasons.append("metrics file not found")
    elif metrics_data.get("trained") is not True:
        reasons.append("metrics file does not mark a trained model")
    if entry.get("experimental_only") or (isinstance(metrics_data, dict) and metrics_data.get("experimental_only")):
        reasons.append("experimental only (excluded from decision-making path)")
    enabled = (
        bool(entry.get("enabled", False))
        and weights_exists
        and metrics_exists
        and bool(metrics_data.get("trained") is True)
        and not bool(entry.get("experimental_only"))
        and not bool(isinstance(metrics_data, dict) and metrics_data.get("experimental_only"))
    )
    return {
        "name": entry.get("name"),
        "kind": entry.get("kind"),
        "version": entry.get("version", "unknown"),
        "classes": list(entry.get("classes", [])),
        "input_size": entry.get("input_size"),
        "path": entry.get("path"),
        "metrics_path": entry.get("metrics_path"),
        "registry_enabled": bool(entry.get("enabled", False)),
        "weights_exists": weights_exists,
        "metrics_exists": metrics_exists,
        "enabled": enabled,
        "reason": "enabled" if enabled else "; ".join(reasons) or "disabled in registry",
        "metrics": metrics_data if metrics_exists else None,
        "notes": entry.get("notes", ""),
    }


def all_model_status(cfg) -> List[Dict[str, Any]]:
    reg = load_registry(cfg)
    return [model_status(cfg, m) for m in reg.get("models", [])]


def refresh_registry(cfg) -> Dict[str, Any]:
    """Set the enabled flag from the real files on disk and write the registry back."""
    reg = load_registry(cfg)
    for entry in reg.get("models", []):
        st = model_status(cfg, entry)
        entry["enabled"] = bool(st["enabled"])
        if not entry["enabled"]:
            entry["disabled_reason"] = st["reason"]
        else:
            entry.pop("disabled_reason", None)
    write_json(registry_path(cfg), reg)
    return reg


def enabled_stage2_models(cfg) -> List[Dict[str, Any]]:
    return [
        st for st in all_model_status(cfg)
        if st["enabled"] and st["kind"] in {"tile_classifier", "leaf_classifier"} and st["name"] == "leaf_classifier"
    ]


# ---------------------------------------------------------------------------
# ONNX tile classifier
# ---------------------------------------------------------------------------
def _softmax(x: np.ndarray) -> np.ndarray:
    x = x - np.max(x)
    e = np.exp(x)
    return e / np.sum(e)


def preprocess_tile(tile_bgr: np.ndarray, input_size: int) -> np.ndarray:
    rgb = cv2.cvtColor(tile_bgr, cv2.COLOR_BGR2RGB)
    rgb = cv2.resize(rgb, (input_size, input_size), interpolation=cv2.INTER_AREA)
    arr = rgb.astype(np.float32) / 255.0
    arr = (arr - IMAGENET_MEAN) / IMAGENET_STD
    return np.transpose(arr, (2, 0, 1))[None, ...].astype(np.float32)


def make_onnx_predictor(onnx_path: Path, input_size: int):
    """Return predict(tile_bgr) -> probability vector. Imports onnxruntime lazily."""
    import onnxruntime as ort

    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name

    def predict(tile_bgr: np.ndarray) -> np.ndarray:
        logits = session.run(None, {input_name: preprocess_tile(tile_bgr, input_size)})[0]
        return _softmax(np.asarray(logits, dtype=np.float32).reshape(-1))

    return predict


def tile_windows(height: int, width: int, tile: int, stride: int) -> List[tuple]:
    tile = max(8, min(int(tile), int(height), int(width)))
    stride = max(1, int(stride))
    ys = list(range(0, max(1, height - tile + 1), stride))
    xs = list(range(0, max(1, width - tile + 1), stride))
    if ys[-1] != height - tile:
        ys.append(height - tile)
    if xs[-1] != width - tile:
        xs.append(width - tile)
    return [(x, y) for y in ys for x in xs]


def predict_tiles(
    image_bgr: np.ndarray,
    classes: List[str],
    predict,
    *,
    tile: int = 112,
    stride: int = 56,
    plant_mask: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    """Run a tile predictor over overlapping tiles. Positive = any class except 'healthy'."""
    height, width = image_bgr.shape[:2]
    windows = tile_windows(height, width, tile, stride)
    tiles: List[Dict[str, Any]] = []
    weighted_pos = 0.0
    weight_sum = 0.0
    class_sum = np.zeros(len(classes), dtype=np.float64)
    weight_total = 0.0
    positive_idx = [i for i, c in enumerate(classes) if str(c).lower() != "healthy"]
    prob_map = np.zeros((height, width), dtype=np.float32)
    count_map = np.zeros((height, width), dtype=np.float32)
    for x, y in windows:
        patch = image_bgr[y:y + tile, x:x + tile]
        probs = np.asarray(predict(patch), dtype=np.float64).reshape(-1)
        if probs.size != len(classes):
            raise ValueError(f"model returned {probs.size} probabilities for {len(classes)} classes")
        pos = float(np.sum(probs[positive_idx])) if positive_idx else 0.0
        w = 1.0
        if plant_mask is not None:
            w = float(np.count_nonzero(plant_mask[y:y + tile, x:x + tile])) / float(tile * tile)
        w = max(0.05, w)
        weighted_pos += pos * w
        weight_sum += w
        class_sum += probs * w
        weight_total += w
        tiles.append({
            "x": int(x), "y": int(y),
            "probs": {c: rnd(float(p), 4) for c, p in zip(classes, probs)},
            "positive_probability": rnd(pos, 4),
        })
        prob_map[y:y + tile, x:x + tile] += pos
        count_map[y:y + tile, x:x + tile] += 1.0
    count_map[count_map == 0] = 1.0
    prob_map = prob_map / count_map
    return {
        "tiles": tiles,
        "tile_count": len(tiles),
        "tile_size_px": int(tile),
        "tile_stride_px": int(stride),
        "positive_share": rnd(weighted_pos / weight_sum, 4) if weight_sum > 0 else 0.0,
        "mean_probabilities": {c: rnd(float(v / weight_total), 4) for c, v in zip(classes, class_sum / max(weight_total, 1e-9))},
        "positive_classes": [classes[i] for i in positive_idx],
        "probability_map": prob_map,
    }


def tile_heatmap(image_bgr: np.ndarray, prob_map: np.ndarray) -> np.ndarray:
    heat = cv2.applyColorMap((np.clip(prob_map, 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    if heat.shape[:2] != image_bgr.shape[:2]:
        heat = cv2.resize(heat, (image_bgr.shape[1], image_bgr.shape[0]), interpolation=cv2.INTER_LINEAR)
    return cv2.addWeighted(image_bgr, 0.55, heat, 0.45, 0)


def run_enabled_stage2_model(cfg, image_bgr: np.ndarray, plant_mask: np.ndarray) -> Optional[Dict[str, Any]]:
    """Run the first enabled leaf classifier on the close-up. None when no model is enabled."""
    models = enabled_stage2_models(cfg)
    if not models:
        return None
    st = models[0]
    weights = _resolve_weights_path(cfg, str(st["path"]))
    input_size = int(st.get("input_size") or cfg.get("ml.input_size", 224))
    predictor = make_onnx_predictor(weights, input_size)
    tiles_cfg = cfg.get("stage2.tiles", {})
    res = predict_tiles(
        image_bgr, st["classes"], predictor,
        tile=int(tiles_cfg.get("size_px", 112)), stride=int(tiles_cfg.get("stride_px", 56)),
        plant_mask=plant_mask,
    )
    prob_map = res.pop("probability_map")
    res["heatmap"] = tile_heatmap(image_bgr, prob_map)
    res["model"] = st["name"]
    res["version"] = st["version"]
    res["metrics_path"] = st["metrics_path"]
    res["label"] = "model output, not validated on this survey"
    res["explanation"] = "per-tile positive-class probability map (dense tile heat map)"
    return res
