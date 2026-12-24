"""Optional model training and ONNX export (guarded imports).

The engine ships without weights. Training needs packages that are not part of
the offline analysis install (torch, torchvision, timm, and optionally
transformers / huggingface_hub for Hugging Face backbones). Every import is
lazy; when a package is missing the caller gets an explicit message and the
registry stays disabled.

Training rules (all thresholds are STARTING VALUES in config.yaml ``ml``):
input 224 px, batch 16, AMP when a CUDA device is present, gradient
accumulation, early stopping, fixed seed, augmentation, class weights and
temperature scaling. The split must already be grouped by flight / plot /
date / source image (see ``engine.ml.split``); this module never splits
randomly by patch.
"""
from __future__ import annotations

import importlib.util
import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from engine.core.util import ensure_dir, now_iso, read_json, write_json

from . import evaluate as eval_mod

REQUIRED_PACKAGES = ("torch", "torchvision", "timm")


def dependency_status() -> Dict[str, bool]:
    return {name: importlib.util.find_spec(name) is not None
            for name in ("torch", "torchvision", "timm", "transformers", "huggingface_hub", "onnx", "onnxruntime")}


def missing_training_packages() -> List[str]:
    st = dependency_status()
    return [name for name in REQUIRED_PACKAGES if not st.get(name)]


def require_training_stack() -> None:
    missing = missing_training_packages()
    if missing:
        raise RuntimeError(
            "optional training packages are not installed: " + ", ".join(missing) +
            ". Install them in the engine environment first (see requirements-engine.txt); "
            "analysis, the report and fetch-online do not need them."
        )


def set_seed(seed: int) -> None:
    require_training_stack()
    import numpy as np
    import torch

    seed = int(seed)
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def build_model(model_name: str, num_classes: int, *, pretrained: bool = True):
    """Create a classifier backbone.

    Supported names: mobilenetv3_small_100, efficientnet_b0, convnext_tiny
    (timm, ImageNet initialisation) and ``hf:<repo_id>`` for a Hugging Face
    backbone such as ixrbhii/potato-disease-convnext or
    joggwr/crop_leaf_diseases_vit. The operator must check the backbone
    licence on the Hub before downloading.
    """
    require_training_stack()
    from engine.config import load_config

    cfg = load_config()
    name = str(model_name).strip()
    if name.startswith("hf:"):
        repo = name[3:]
        allowed = [str(x) for x in (cfg.get("ml.hf_backbones") or [])]
        if allowed and repo not in allowed:
            raise ValueError(f"{repo!r} is not in ml.hf_backbones in config.yaml; add it after checking its licence")
        try:
            from transformers import AutoModelForImageClassification
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("transformers is needed for hf: backbones: " + str(exc)) from exc
        return AutoModelForImageClassification.from_pretrained(
            repo, num_labels=int(num_classes), trust_remote_code=False,
            token=cfg.env("HF_TOKEN", "") or None,
        )
    candidates = [str(x) for x in (cfg.get("ml.candidates") or [])]
    if candidates and name not in candidates:
        raise ValueError(f"{name!r} is not in ml.candidates in config.yaml: {candidates}")
    import timm

    return timm.create_model(name, pretrained=bool(pretrained), num_classes=int(num_classes))


# ---------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------
def _class_to_idx(classes: Sequence[str]) -> Dict[str, int]:
    return {str(c): i for i, c in enumerate(classes)}


def build_transforms(input_size: int, *, train: bool):
    require_training_stack()
    from torchvision import transforms as T

    mean = (0.485, 0.456, 0.406)
    std = (0.229, 0.224, 0.225)
    if train:
        return T.Compose([
            T.RandomResizedCrop(input_size, scale=(0.7, 1.0)),
            T.RandomHorizontalFlip(),
            T.RandomVerticalFlip(),
            T.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
            T.ToTensor(),
            T.Normalize(mean, std),
        ])
    return T.Compose([T.Resize((input_size, input_size)), T.ToTensor(), T.Normalize(mean, std)])


class _RecordImageDataset:
    """Torch dataset over records with explicit path / label / split fields."""

    def __init__(self, records: Sequence[Dict[str, Any]], classes: Sequence[str], input_size: int, *, train: bool, root: Path):
        require_training_stack()
        from PIL import Image

        self._image = Image
        self.records = list(records)
        self.classes = [str(c) for c in classes]
        self.class_to_idx = _class_to_idx(self.classes)
        self.transform = build_transforms(input_size, train=train)
        self.root = Path(root)

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, idx: int):
        import torch

        rec = self.records[idx]
        path = Path(str(rec.get("path") or rec.get("file") or ""))
        if not path.is_absolute():
            path = self.root / path
        label = rec.get("label") or rec.get("class")
        if label is None:
            raise ValueError(f"record {idx} has no label")
        target = self.class_to_idx[str(label)]
        with self._image.open(path) as img:
            tensor = self.transform(img.convert("RGB"))
        return tensor, torch.tensor(target, dtype=torch.long)


def _counts_by_class(records: Sequence[Dict[str, Any]], classes: Sequence[str]) -> List[int]:
    counts = [0] * len(classes)
    idx = _class_to_idx(classes)
    for rec in records:
        label = rec.get("label") or rec.get("class")
        if str(label) in idx:
            counts[idx[str(label)]] += 1
    return counts


# ---------------------------------------------------------------------------
# training
# ---------------------------------------------------------------------------
def fit_model(
    cfg,
    *,
    records_path: Path,
    classes: Sequence[str],
    task: str,
    model_name: str,
    weights_out: Path,
    metrics_out: Optional[Path] = None,
    root_dir: Optional[Path] = None,
    pretrained: bool = True,
) -> Dict[str, Any]:
    """Train, calibrate, export ONNX and write metrics for one model.

    ``records_path`` is a JSON list of records with ``path``, ``label`` and
    ``split`` (train/val/test) already assigned by a grouped split. Raises
    RuntimeError when the optional training packages are missing.
    """
    require_training_stack()
    import numpy as np
    import torch
    from torch.utils.data import DataLoader

    mcfg = cfg.section("ml")
    seed = int(mcfg.get("seed", 42))
    set_seed(seed)
    input_size = int(mcfg.get("input_size", 224))
    batch_size = int(mcfg.get("batch_size", 16))
    accum = max(1, int(mcfg.get("grad_accum_steps", 1)))
    epochs = int(mcfg.get("epochs", 25))
    patience = int(mcfg.get("patience", 5))
    lr = float(mcfg.get("learning_rate", 3e-4))
    wd = float(mcfg.get("weight_decay", 1e-4))
    use_amp = bool(mcfg.get("amp", True)) and torch.cuda.is_available()
    classes = [str(c) for c in classes]

    payload = read_json(records_path, None)
    records = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(records, list) or not records:
        raise ValueError(f"no records found in {records_path}")
    by_split: Dict[str, List[Dict[str, Any]]] = {"train": [], "val": [], "test": []}
    for rec in records:
        sp = str(rec.get("split") or "")
        if sp in by_split:
            by_split[sp].append(rec)
    if not by_split["train"] or not by_split["val"] or not by_split["test"]:
        raise ValueError("records need non-empty train, val and test splits from a grouped split")
    root = Path(root_dir or Path(records_path).parent)
    ds = {sp: _RecordImageDataset(by_split[sp], classes, input_size, train=(sp == "train"), root=root) for sp in by_split}
    gen = torch.Generator()
    gen.manual_seed(seed)
    loaders = {
        sp: DataLoader(ds[sp], batch_size=batch_size, shuffle=(sp == "train"), num_workers=int(mcfg.get("num_workers", 0)),
                       generator=gen if sp == "train" else None, pin_memory=torch.cuda.is_available())
        for sp in ds
    }

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = build_model(model_name, len(classes), pretrained=pretrained).to(device)
    counts = _counts_by_class(by_split["train"], classes)
    total = max(1, sum(counts))
    class_weights = torch.tensor([max(1.0, total / (len(classes) * max(1, c))) for c in counts], dtype=torch.float32, device=device)
    criterion = torch.nn.CrossEntropyLoss(weight=class_weights)
    optim = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd)
    scaler = torch.cuda.amp.GradScaler(enabled=use_amp) if hasattr(torch.cuda, "amp") else None

    def run_eval(split: str) -> Dict[str, Any]:
        model.eval()
        logits_all: List[List[float]] = []
        labels_all: List[int] = []
        loss_sum = 0.0
        n = 0
        with torch.no_grad():
            for xb, yb in loaders[split]:
                xb = xb.to(device)
                yb = yb.to(device)
                out = model(xb)
                logits = out.logits if hasattr(out, "logits") else out
                loss = criterion(logits, yb)
                loss_sum += float(loss.item()) * int(yb.shape[0])
                n += int(yb.shape[0])
                logits_all.extend(logits.detach().float().cpu().tolist())
                labels_all.extend(yb.detach().cpu().tolist())
        return {"logits": np.asarray(logits_all, dtype=np.float64), "labels": labels_all,
                "loss": loss_sum / max(1, n), "record_count": n}

    best_val = float("inf")
    best_state: Optional[Dict[str, Any]] = None
    stale = 0
    history: List[Dict[str, Any]] = []
    for epoch in range(1, epochs + 1):
        model.train()
        optim.zero_grad(set_to_none=True)
        running = 0.0
        seen = 0
        for step, (xb, yb) in enumerate(loaders["train"], start=1):
            xb = xb.to(device)
            yb = yb.to(device)
            if use_amp and scaler is not None:
                with torch.cuda.amp.autocast():
                    out = model(xb)
                    logits = out.logits if hasattr(out, "logits") else out
                    loss = criterion(logits, yb) / accum
                scaler.scale(loss).backward()
            else:
                out = model(xb)
                logits = out.logits if hasattr(out, "logits") else out
                loss = criterion(logits, yb) / accum
                loss.backward()
            running += float(loss.item()) * accum * int(yb.shape[0])
            seen += int(yb.shape[0])
            if step % accum == 0 or step == len(loaders["train"]):
                if use_amp and scaler is not None:
                    scaler.step(optim)
                    scaler.update()
                else:
                    optim.step()
                optim.zero_grad(set_to_none=True)
        val = run_eval("val")
        history.append({"epoch": epoch, "train_loss": round(running / max(1, seen), 4), "val_loss": round(float(val["loss"]), 4)})
        if float(val["loss"]) < best_val - 1e-5:
            best_val = float(val["loss"])
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            stale = 0
        else:
            stale += 1
            if stale >= patience:
                break
    if best_state is not None:
        model.load_state_dict(best_state)

    val = run_eval("val")
    # Temperature scaling on the held-out validation logits.
    temp = eval_mod.fit_temperature(val["logits"], val["labels"]) if val["record_count"] else {"temperature": 1.0}
    temperature = float(temp.get("temperature") or 1.0)
    test = run_eval("test")
    probs = eval_mod.softmax(test["logits"], temperature)

    weights_out = Path(weights_out)
    ensure_dir(weights_out.parent)
    torch.save({"model_name": model_name, "classes": classes, "state_dict": best_state or model.state_dict(),
                "input_size": input_size, "temperature": temperature}, str(weights_out.with_suffix(".pt")))

    # Export to ONNX (CPU, batch 1).
    onnx_path = weights_out if weights_out.suffix == ".onnx" else weights_out.with_suffix(".onnx")
    model_cpu = model.to("cpu").eval()
    probe_input = torch.zeros(1, 3, input_size, input_size, dtype=torch.float32)
    export_kwargs = {"input_names": ["input"], "output_names": ["logits"], "opset_version": 17, "do_constant_folding": True}
    try:
        torch.onnx.export(model_cpu, probe_input, str(onnx_path), dynamo=False, **export_kwargs)
    except TypeError:
        torch.onnx.export(model_cpu, probe_input, str(onnx_path), **export_kwargs)
    latency = eval_mod.onnx_latency_ms(onnx_path, (1, 3, input_size, input_size))

    doc = eval_mod.build_metrics_document(
        model=str(model_name), task=task, classes=classes,
        y_true=[classes[i] if 0 <= i < len(classes) else str(i) for i in test["labels"]],
        probs=probs, logits=test["logits"], domain="held_out_test_split",
        temperature=temperature, latency=latency, trained=True,
    )
    doc["created_at"] = now_iso()
    doc["training"] = {
        "records": {k: len(v) for k, v in by_split.items()},
        "class_counts_train": {c: int(n) for c, n in zip(classes, counts)},
        "class_weights": {c: round(float(w), 4) for c, w in zip(classes, class_weights.detach().cpu().tolist())},
        "epochs_max": epochs, "early_stopping_patience": patience,
        "amp": bool(use_amp), "grad_accum_steps": accum, "batch_size": batch_size,
        "learning_rate": lr, "weight_decay": wd, "seed": seed,
        "temperature_scaling": temp, "history": history,
        "device": str(device),
    }
    doc["weights_path"] = str(weights_out)
    doc["onnx_path"] = str(onnx_path)
    if metrics_out is not None:
        metrics_out = Path(metrics_out)
        ensure_dir(metrics_out.parent)
        write_json(metrics_out, doc)
        doc["metrics_path"] = str(metrics_out)
    return doc
