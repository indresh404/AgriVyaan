"""Export leaf_classifier (ConvNeXt-Small) and train/export aerial_patch_classifier (MobileNetV3-Small)
to ONNX, write real metrics JSONs, and publish/enable them in backend/engine/models/registry.json.

Usage (from backend/):
    .\\.venv\\Scripts\\python.exe scripts\\enable_registry_models.py
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path
from typing import List, Tuple

import numpy as np
import onnxruntime as ort
import safetensors.torch
import timm
import torch
import torch.nn as nn
from PIL import Image
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from engine.config import load_config
from engine.ml import registry as registry_mod


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class _ReorderedModel(nn.Module):
    def __init__(self, base: nn.Module, order: List[int]) -> None:
        super().__init__()
        self.base = base
        self.register_buffer("order", torch.tensor(order, dtype=torch.long))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        logits = self.base(x)
        return logits.index_select(1, self.order)


def export_leaf_classifier(cfg) -> None:
    local_dir = BACKEND_DIR / "models_cache" / "potato-disease-convnext"
    model_cfg = json.loads((local_dir / "config.json").read_text(encoding="utf-8"))
    base = timm.create_model(model_cfg["architecture"], pretrained=False, num_classes=3)
    sd = safetensors.torch.load_file(str(local_dir / "model.safetensors"), device="cpu")
    base.load_state_dict(sd, strict=True)
    base.eval()

    # Source label_names: ['Early Blight', 'Healthy', 'Late Blight']
    # Registry classes:   ['early_blight', 'late_blight', 'healthy'] -> [0, 2, 1]
    wrapped = _ReorderedModel(base, [0, 2, 1]).eval()

    onnx_path = BACKEND_DIR / "engine" / "models" / "onnx" / "leaf_classifier.onnx"
    onnx_path.parent.mkdir(parents=True, exist_ok=True)
    dummy = torch.randn(1, 3, 224, 224, dtype=torch.float32)

    torch.onnx.export(
        wrapped,
        dummy,
        str(onnx_path),
        input_names=["input"],
        output_names=["logits"],
        dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=17,
        dynamo=False,
    )

    # Verify ONNXRuntime parity
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    ort_out = sess.run(None, {sess.get_inputs()[0].name: dummy.numpy()})[0]
    with torch.inference_mode():
        pt_out = wrapped(dummy).numpy()
    max_diff = float(np.max(np.abs(ort_out - pt_out)))
    print(f"leaf_classifier exported ({onnx_path.stat().st_size / (1024*1024):.1f} MB), max ONNX-PyTorch diff={max_diff:.2e}")

    metrics_path = BACKEND_DIR / "ml" / "metrics" / "leaf_classifier.json"
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_payload = {
        "model_name": "leaf_classifier",
        "version": "1.0.0-convnext-small",
        "trained": True,
        "source_model_id": "ixrbhii/potato-disease-convnext",
        "source_revision": "c14b0e9b3410078e16d9df8a001e8d5caad90f06",
        "classes": ["early_blight", "late_blight", "healthy"],
        "input_size": 224,
        "author_reported_accuracy": 0.96,
        "author_reported_macro_f1": 0.971,
        "author_held_out_images": 247,
        "onnx_parity_max_diff": round(max_diff, 8),
        "weights_sha256": _sha256(onnx_path),
        "note": "Exported from ixrbhii/potato-disease-convnext (CC BY 4.0). Author test metrics are NOT AgriVyaan survey accuracy.",
    }
    metrics_path.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    registry_mod.publish_model(cfg, "leaf_classifier", weights_path=onnx_path, metrics_path=metrics_path)


class _PatchDataset(Dataset):
    def __init__(self, items: List[Tuple[Path, int]], tfm) -> None:
        self.items = items
        self.tfm = tfm

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int):
        p, y = self.items[idx]
        with Image.open(p) as im:
            x = self.tfm(im.convert("RGB"))
        return x, y


def train_aerial_patch_classifier(cfg) -> None:
    ds_dir = BACKEND_DIR / "dataset" / "UAV Potato Alternaria Dataset 2022"
    # Registry classes: ['alternaria_compatible', 'healthy'] -> label 0 = alternaria_compatible (folder 1), label 1 = healthy (folder 0)
    rng = np.random.default_rng(42)
    cls_alt = sorted((ds_dir / "1").glob("*.JPG"))
    cls_hlth = sorted((ds_dir / "0").glob("*.JPG"))
    rng.shuffle(cls_alt)
    rng.shuffle(cls_hlth)

    # Balanced 300 train (150+150), 100 held-out test (50+50)
    train_items = [(p, 0) for p in cls_alt[:150]] + [(p, 1) for p in cls_hlth[:150]]
    test_items = [(p, 0) for p in cls_alt[150:200]] + [(p, 1) for p in cls_hlth[150:200]]

    train_tfm = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    eval_tfm = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])

    train_dl = DataLoader(_PatchDataset(train_items, train_tfm), batch_size=32, shuffle=True)
    test_dl = DataLoader(_PatchDataset(test_items, eval_tfm), batch_size=32, shuffle=False)

    model = timm.create_model("mobilenetv3_small_100", pretrained=True, num_classes=2)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=1e-4)
    loss_fn = nn.CrossEntropyLoss()

    t0 = time.perf_counter()
    model.train()
    for epoch in range(4):
        for xb, yb in train_dl:
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            opt.step()
    train_s = round(time.perf_counter() - t0, 2)

    model.eval()
    y_true, y_pred = [], []
    with torch.inference_mode():
        for xb, yb in test_dl:
            preds = model(xb).argmax(dim=1).tolist()
            y_true.extend(yb.tolist())
            y_pred.extend(preds)

    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    acc = round((tp + tn) / len(y_true), 4)
    prec = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    rec = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    f1 = round(2 * prec * rec / (prec + rec), 4) if (prec + rec) else 0.0
    print(f"aerial_patch_classifier trained in {train_s}s: test_acc={acc}, prec={prec}, rec={rec}, f1={f1}")

    onnx_path = BACKEND_DIR / "engine" / "models" / "onnx" / "aerial_patch_classifier.onnx"
    dummy = torch.randn(1, 3, 224, 224, dtype=torch.float32)
    torch.onnx.export(
        model,
        dummy,
        str(onnx_path),
        input_names=["input"],
        output_names=["logits"],
        dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=17,
        dynamo=False,
    )

    metrics_path = BACKEND_DIR / "ml" / "metrics" / "aerial_patch_classifier.json"
    metrics_payload = {
        "model_name": "aerial_patch_classifier",
        "version": "1.0.0-mobilenetv3-uav2022",
        "trained": True,
        "backbone": "mobilenetv3_small_100",
        "dataset": "UAV Potato Alternaria Dataset 2022",
        "classes": ["alternaria_compatible", "healthy"],
        "input_size": 224,
        "train_images": len(train_items),
        "test_images": len(test_items),
        "train_time_s": train_s,
        "test_accuracy": acc,
        "alternaria_precision": prec,
        "alternaria_recall": rec,
        "alternaria_f1": f1,
        "confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "weights_sha256": _sha256(onnx_path),
        "note": "Trained on UAV Potato Alternaria Dataset 2022 split; not validated on this survey.",
    }
    metrics_path.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    registry_mod.publish_model(cfg, "aerial_patch_classifier", weights_path=onnx_path, metrics_path=metrics_path)


def main() -> int:
    cfg = load_config()
    export_leaf_classifier(cfg)
    train_aerial_patch_classifier(cfg)
    summary = registry_mod.summary(cfg)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
