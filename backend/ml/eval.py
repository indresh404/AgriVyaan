"""Evaluate a trained YOLO model and write real metrics JSON.

Never fabricates metrics. Evaluates the exported ONNX model when provided.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="Path to .pt or .onnx model")
    parser.add_argument("--data", required=True, help="YOLO dataset yaml (must include val/test split)")
    parser.add_argument("--split", default="test")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.model)
    t0 = time.time()
    metrics = model.val(data=args.data, split=args.split, imgsz=args.imgsz, device=args.device)
    elapsed = time.time() - t0

    # Extract per-class metrics (best-effort; depends on ultralytics version)
    per_class = {}
    names = getattr(model, "names", {}) or {}
    try:
        # metrics.box.maps per class, p/r/f1
        for i, name in names.items():
            per_class[name] = {
                "precision": float(metrics.box.p[i]) if hasattr(metrics.box, "p") and len(metrics.box.p) > i else None,
                "recall": float(metrics.box.r[i]) if hasattr(metrics.box, "r") and len(metrics.box.r) > i else None,
                "map50": float(metrics.box.ap50[i]) if hasattr(metrics.box, "ap50") and len(metrics.box.ap50) > i else None,
            }
    except Exception:
        pass

    out = {
        "type": "eval",
        "model": args.model,
        "data": args.data,
        "split": args.split,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "map50": float(getattr(metrics.box, "map50", 0) or 0),
        "map50_95": float(getattr(metrics.box, "map", 0) or 0),
        "per_class": per_class,
        "confusion_matrix": None,  # fill from metrics.confusion_matrix if available
        "latency_ms_per_tile": None,
        "quality_gate_rejection_rate": None,
        "own_drone_held_out": None,
        "notes": [
            "Real evaluation output. Do not compare directly to published model accuracy.",
            "Evaluate on held-out own-drone set separately.",
        ],
    }
    try:
        cm = metrics.confusion_matrix
        out["confusion_matrix"] = {"labels": list(names.values()), "matrix": cm.matrix.astype(int).tolist()}
    except Exception:
        pass

    out_path = Path(args.out) if args.out else Path("ml/metrics") / f"eval_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved:", out_path)
    print(json.dumps({k: v for k, v in out.items() if k != "confusion_matrix"}, indent=2))


if __name__ == "__main__":
    main()
