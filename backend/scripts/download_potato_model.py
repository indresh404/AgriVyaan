"""Download and cache the pretrained ConvNeXt-Small Potato Disease Classifier.

Usage (PowerShell from backend/):
    .\\.venv\\Scripts\\python.exe scripts\\download_potato_model.py
    .\\.venv\\Scripts\\python.exe scripts\\download_potato_model.py --local-dir models_cache\\potato-disease-convnext

After running once, the backend can run offline by setting:
    HF_LOCAL_MODEL_DIR=models_cache/potato-disease-convnext
    HF_OFFLINE_ONLY=true
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

DEFAULT_MODEL_ID = "ixrbhii/potato-disease-convnext"
DEFAULT_REVISION = "c14b0e9b3410078e16d9df8a001e8d5caad90f06"


def download_and_verify(
    *,
    model_id: str,
    revision: str | None,
    local_dir: str | None,
    cache_dir: str | None,
) -> dict:
    from huggingface_hub import snapshot_download
    import safetensors.torch
    import timm
    import torch

    t0 = time.perf_counter()
    token = os.environ.get("HF_TOKEN") or None

    snapshot_kwargs: dict = {
        "repo_id": model_id,
        "allow_patterns": ["config.json", "model.safetensors", "README.md"],
        "token": token,
    }
    if revision:
        snapshot_kwargs["revision"] = revision
    if cache_dir:
        snapshot_kwargs["cache_dir"] = cache_dir
    if local_dir:
        Path(local_dir).mkdir(parents=True, exist_ok=True)
        snapshot_kwargs["local_dir"] = local_dir

    resolved_dir = Path(snapshot_download(**snapshot_kwargs))
    download_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    config_path = resolved_dir / "config.json"
    weights_path = resolved_dir / "model.safetensors"
    if not config_path.is_file() or not weights_path.is_file():
        raise FileNotFoundError(
            f"Expected config.json and model.safetensors in {resolved_dir}"
        )

    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    arch = cfg.get("architecture", "convnext_small")
    num_classes = int(cfg.get("num_classes", len(cfg.get("label_names") or [])))
    label_names = list(cfg.get("label_names") or [])

    t1 = time.perf_counter()
    model = timm.create_model(arch, pretrained=False, num_classes=num_classes)
    state_dict = safetensors.torch.load_file(str(weights_path), device="cpu")
    model.load_state_dict(state_dict, strict=True)
    model = model.to(dtype=torch.float32, device="cpu").eval()
    load_ms = round((time.perf_counter() - t1) * 1000.0, 2)

    # Smoke-test forward pass on dummy tensor
    input_size = cfg.get("pretrained_cfg", {}).get("input_size", [3, 224, 224])
    dummy = torch.zeros((1, *input_size), dtype=torch.float32)
    t2 = time.perf_counter()
    with torch.inference_mode():
        logits = model(dummy)
        probs = torch.softmax(logits, dim=-1)
    infer_ms = round((time.perf_counter() - t2) * 1000.0, 2)

    return {
        "status": "ok",
        "model_id": model_id,
        "revision": revision,
        "architecture": arch,
        "num_classes": num_classes,
        "label_names": label_names,
        "resolved_dir": str(resolved_dir),
        "weights_size_mb": round(weights_path.stat().st_size / (1024 * 1024), 2),
        "download_ms": download_ms,
        "load_ms": load_ms,
        "smoke_inference_ms": infer_ms,
        "output_shape": list(probs.shape),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download and verify ConvNeXt-Small Potato Disease Classifier."
    )
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    parser.add_argument("--revision", default=DEFAULT_REVISION)
    parser.add_argument(
        "--local-dir",
        default="models_cache/potato-disease-convnext",
        help="Local directory to store offline-ready weights and config.",
    )
    parser.add_argument("--cache-dir", default=None)
    args = parser.parse_args()

    result = download_and_verify(
        model_id=args.model_id,
        revision=args.revision or None,
        local_dir=args.local_dir or None,
        cache_dir=args.cache_dir or None,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
