"""Benchmark Hugging Face leaf classifiers on aerial crop images.

This is a comparison signal only. Never the final label.
Never present published accuracy as AgriVyaan accuracy.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--images", required=True, help="Folder of crop images")
    parser.add_argument("--models", nargs="+", default=["ixrbhii/potato-disease-convnext", "joggwr/crop_leaf_diseases_vit"])
    parser.add_argument("--out", default="ml/metrics/hf_benchmark.json")
    args = parser.parse_args()

    from transformers import pipeline
    from PIL import Image

    images = list(Path(args.images).glob("*.jpg")) + list(Path(args.images).glob("*.png"))
    results = {"type": "hf_benchmark", "images": len(images), "models": {}, "notes": [
        "Leaf-level classifiers benchmarked on provided images.",
        "Do not claim aerial accuracy from leaf-dataset published numbers.",
        "TO VERIFY model cards and licences before use."
    ]}

    for model_name in args.models:
        try:
            clf = pipeline("image-classification", model=model_name)
            preds = []
            for img_path in images[:200]:
                out = clf(Image.open(img_path).convert("RGB"))
                preds.append({"image": img_path.name, "top": out[0]})
            results["models"][model_name] = {"count": len(preds), "samples": preds[:10]}
        except Exception as e:
            results["models"][model_name] = {"error": str(e)}

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Saved:", args.out)


if __name__ == "__main__":
    main()
