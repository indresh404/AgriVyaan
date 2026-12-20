"""Export YOLO model to ONNX and verify output shape."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="Path to trained .pt")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--out", default="ml/exports")
    args = parser.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.model)
    path = model.export(format="onnx", imgsz=args.imgsz, dynamic=False, simplify=True)
    print("Exported:", path)

    # basic verification
    import onnxruntime as ort
    sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    inputs = sess.get_inputs()
    outputs = sess.get_outputs()
    info = {
        "model": str(path),
        "inputs": [{"name": i.name, "shape": i.shape, "type": i.type} for i in inputs],
        "outputs": [{"name": o.name, "shape": o.shape, "type": o.type} for o in outputs],
    }
    Path(args.out).mkdir(parents=True, exist_ok=True)
    (Path(args.out) / "export_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(json.dumps(info, indent=2))
    print("Verify output channels match class count (3 classes + 4 box + 1 obj = expected YOLO layout depends on version).")


if __name__ == "__main__":
    main()
