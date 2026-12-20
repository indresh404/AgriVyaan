"""Train YOLO model for AgriVyaan.

Usage (local/Colab, not Render):
  python ml/train_yolo.py --data ml/datasets/potato.yaml --epochs 100

Notes:
- Keep datasets out of git. Use dataset_card.json per dataset.
- Split by field/date/lighting, never random.
- Fits RTX 3050 4GB with small batch.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, help="YOLO dataset yaml")
    parser.add_argument("--model", default="yolo11n.pt")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=960)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="0")
    parser.add_argument("--project", default="ml/runs")
    parser.add_argument("--name", default="agrivyaan_yolo")
    args = parser.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.model)
    results = model.train(
        data=args.data,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=args.project,
        name=args.name,
        amp=True,
        patience=20,
        seed=42,
        deterministic=True,
        plots=True,
    )

    # Save run summary
    out = {
        "type": "train",
        "model": args.model,
        "data": args.data,
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "seed": 42,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "notes": "Training run completed. Evaluate on held-out own-drone set before use.",
    }
    metrics_path = Path("ml/metrics") / f"train_{args.name}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved metrics:", metrics_path)
    print(results)


if __name__ == "__main__":
    main()
