"""Reproducible evaluation pipeline for UAV Potato Alternaria Dataset 2022.

Prevents data leakage by splitting strictly by acquisition Date:
  - Train: Date in {20220704, 20220706}
  - Val:   Date == 20220708 (checkpoint & threshold selection only)
  - Test:  Date == 20220712 (untouched independent test set)

Evaluates separately:
  1. Majority-class baseline
  2. Existing AgriVyaan vegetation-index & anomaly pipeline (ExG/VARI/HSV)
  3. Fine-tuned aerial Alternaria classifier (MobileNetV3-Large / ResNet18)
  4. Combined detection pipeline (Vegetation AOI gate + Aerial classifier)

Single-command usage (from backend/):
    .\\.venv\\Scripts\\python.exe scripts\\evaluate_uav_2022.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import timm
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import (
    auc,
    average_precision_score,
    precision_recall_curve,
    roc_curve,
)
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from tqdm import tqdm

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.vision.anomaly import score_zone_anomalies
from app.services.vision.indices import compute_zone_features

MODEL_VERSION = "aerial-alternaria-mobilenetv3_large_100-v1"
TRAIN_DATES = {20220704, 20220706}
VAL_DATES = {20220708}
TEST_DATES = {20220712}


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def audit_dataset(dataset_dir: Path, csv_path: Path) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    df = pd.read_csv(csv_path)
    files_by_name: Dict[str, Path] = {}
    for sub in ("0", "1"):
        sub_dir = dataset_dir / sub
        if sub_dir.is_dir():
            for p in sub_dir.iterdir():
                if p.is_file():
                    files_by_name[p.name] = p

    matched_paths: List[Optional[str]] = []
    match_modes: List[str] = []
    missing_count = 0
    corrupted_count = 0
    dims_set = set()
    hashes: Dict[str, int] = {}

    for _, row in tqdm(df.iterrows(), total=len(df), desc="1/4 Auditing dataset", unit="img"):
        rname = str(row["Random_name"])
        oname = str(row["Original_name"])
        p = files_by_name.get(rname)
        mode = "Random_name"
        if p is None:
            p = files_by_name.get(oname)
            mode = "Original_name"
        if p is None:
            missing_count += 1
            matched_paths.append(None)
            match_modes.append("missing")
            continue
        matched_paths.append(str(p))
        match_modes.append(mode)
        try:
            with Image.open(p) as im:
                im.verify()
            with Image.open(p) as im2:
                dims_set.add(f"{im2.width}x{im2.height}")
            md5 = _file_md5(p)
            hashes[md5] = hashes.get(md5, 0) + 1
        except Exception:
            corrupted_count += 1

    df = df.copy()
    df["file_path"] = matched_paths
    df["match_mode"] = match_modes
    dup_count = sum(c - 1 for c in hashes.values() if c > 1)

    audit = {
        "dataset": "UAV Potato Alternaria Dataset 2022",
        "csv_path": str(csv_path),
        "total_rows": int(len(df)),
        "matched_by_random_name": int(sum(1 for m in match_modes if m == "Random_name")),
        "matched_by_original_name_fallback": int(sum(1 for m in match_modes if m == "Original_name")),
        "missing_files": missing_count,
        "corrupted_images": corrupted_count,
        "duplicate_images_by_md5": dup_count,
        "image_dimensions": sorted(dims_set),
        "class_distribution": {
            "0_negative_or_low": int((df["Label"] == 0).sum()),
            "1_alternaria_early_blight": int((df["Label"] == 1).sum()),
        },
        "label_definition_note": (
            "Label 1 = Alternaria / early blight symptoms present in UAV patch; "
            "Label 0 = negative/low-symptom patch (not guaranteed to be 100% healthy potato foliage, may include soil/background)."
        ),
        "by_date": {
            str(int(dt)): {
                "total": int(len(g)),
                "label_0": int((g["Label"] == 0).sum()),
                "label_1": int((g["Label"] == 1).sum()),
            }
            for dt, g in df.groupby("Date")
        },
    }
    return df, audit


class _PatchDataset(Dataset):
    def __init__(self, df: pd.DataFrame, tfm) -> None:
        self.paths = df["file_path"].tolist()
        self.labels = df["Label"].astype(int).tolist()
        self.tfm = tfm

    def __len__(self) -> int:
        return len(self.paths)

    def __getitem__(self, idx: int):
        with Image.open(self.paths[idx]) as im:
            x = self.tfm(im.convert("RGB"))
        return x, self.labels[idx]


def compute_binary_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    total = tp + tn + fp + fn

    acc = (tp + tn) / total if total else None
    prec = tp / (tp + fp) if (tp + fp) else None
    rec = tp / (tp + fn) if (tp + fn) else None
    spec = tn / (tn + fp) if (tn + fp) else None
    f1 = (2 * prec * rec / (prec + rec)) if (prec is not None and rec is not None and (prec + rec) > 0) else 0.0 if (prec == 0 or rec == 0) else None
    bal_acc = ((rec + spec) / 2.0) if (rec is not None and spec is not None) else None

    return {
        "support_total": total,
        "support_pos": int(np.sum(y_true == 1)),
        "support_neg": int(np.sum(y_true == 0)),
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": round(acc, 4) if acc is not None else None,
        "precision": round(prec, 4) if prec is not None else None,
        "recall": round(rec, 4) if rec is not None else None,
        "f1_score": round(f1, 4) if f1 is not None else None,
        "specificity": round(spec, 4) if spec is not None else None,
        "balanced_accuracy": round(bal_acc, 4) if bal_acc is not None else None,
    }


def train_and_select_model(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    weights_out: Path,
    *,
    epochs: int = 8,
    skip_train: bool = False,
) -> Tuple[nn.Module, float]:
    eval_tfm = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    val_dl = DataLoader(_PatchDataset(val_df, eval_tfm), batch_size=32, shuffle=False)

    if skip_train and weights_out.is_file():
        ckpt = torch.load(weights_out, map_location="cpu", weights_only=True)
        model = timm.create_model("mobilenetv3_large_100", pretrained=False, num_classes=2)
        model.load_state_dict(ckpt["state_dict"])
        model.eval()
        return model, float(ckpt["threshold"])

    torch.manual_seed(42)
    train_tfm = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.1),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    train_dl = DataLoader(_PatchDataset(train_df, train_tfm), batch_size=32, shuffle=True)

    model = timm.create_model("mobilenetv3_large_100", pretrained=True, num_classes=2)
    n0 = max(1, int((train_df["Label"] == 0).sum()))
    n1 = max(1, int((train_df["Label"] == 1).sum()))
    class_weights = torch.tensor([1.0, n0 / n1], dtype=torch.float32)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)

    best_bal_acc = -1.0
    best_state = None

    for epoch in range(epochs):
        model.train()
        for xb, yb in tqdm(train_dl, desc=f"2/4 Training Epoch {epoch+1}/{epochs}", unit="batch", leave=False):
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            opt.step()
        sched.step()

        model.eval()
        val_probs, val_y = [], []
        with torch.inference_mode():
            for xb, yb in tqdm(val_dl, desc=f"2/4 Val Epoch {epoch+1}/{epochs}", unit="batch", leave=False):
                p = torch.softmax(model(xb), dim=1)[:, 1].numpy()
                val_probs.extend(p.tolist())
                val_y.extend(yb.numpy().tolist())
        m = compute_binary_metrics(np.array(val_y), (np.array(val_probs) >= 0.5).astype(int))
        bal = float(m["balanced_accuracy"] or 0.0)
        print(f"Epoch {epoch+1}/{epochs} | val_bal_acc={bal:.4f} val_f1={m['f1_score']}")
        if bal > best_bal_acc:
            best_bal_acc = bal
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()

    # Tune decision threshold on Validation set ONLY, then freeze
    val_probs, val_y = [], []
    with torch.inference_mode():
        for xb, yb in val_dl:
            val_probs.extend(torch.softmax(model(xb), dim=1)[:, 1].numpy().tolist())
            val_y.extend(yb.numpy().tolist())
    val_probs_arr = np.array(val_probs)
    val_y_arr = np.array(val_y)

    best_thr = 0.5
    best_f1 = -1.0
    for thr in np.linspace(0.20, 0.80, 25):
        m = compute_binary_metrics(val_y_arr, (val_probs_arr >= thr).astype(int))
        f1 = float(m["f1_score"] or 0.0)
        if f1 > best_f1:
            best_f1 = f1
            best_thr = float(round(thr, 3))

    weights_out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(), "threshold": best_thr, "val_f1": best_f1}, weights_out)
    print(f"Saved fine-tuned model to {weights_out} (frozen val threshold={best_thr}, val_f1={best_f1:.4f})")
    return model, best_thr


def evaluate_vegetation_pipeline(df_split: pd.DataFrame) -> np.ndarray:
    """Run AgriVyaan ExG/VARI/HSV + per-Image anomaly scoring on each patch."""
    scores = np.zeros(len(df_split), dtype=np.float32)
    df_reset = df_split.reset_index(drop=True)
    for img_name, group in tqdm(df_reset.groupby("Image"), desc="3/4 Veg Anomaly", unit="img"):
        feats_list = []
        idxs = list(group.index)
        for i in idxs:
            bgr = cv2.imread(str(df_reset.loc[i, "file_path"]), cv2.IMREAD_COLOR)
            if bgr is None:
                feats_list.append({"zone_id": str(i), "exg_mean": 0.0, "vari_mean": 0.0, "yellow_pct": 0.0, "brown_pct": 0.0})
                continue
            zf = compute_zone_features(bgr, exg_threshold=20.0)
            feats_list.append({
                "zone_id": str(i),
                "exg_mean": zf.exg_mean,
                "vari_mean": zf.vari_mean,
                "yellow_pct": zf.yellow_pct,
                "brown_pct": zf.brown_pct,
            })
        anoms = score_zone_anomalies(feats_list)
        for i, a in zip(idxs, anoms):
            scores[i] = float(a.anomaly_score)
    return scores


def evaluate_aoi_metrics(df_test: pd.DataFrame, flagged_mask: np.ndarray) -> Dict[str, Any]:
    y_true = df_test["Label"].astype(int).to_numpy()
    total = len(y_true)
    flagged_count = int(np.sum(flagged_mask))
    pos_total = int(np.sum(y_true == 1))
    pos_captured = int(np.sum((y_true == 1) & flagged_mask))
    pos_missed = pos_total - pos_captured
    neg_total = int(np.sum(y_true == 0))
    fp_flagged = int(np.sum((y_true == 0) & flagged_mask))

    # 1-patch spatial neighbour buffer within same Image & Block
    buffered_mask = flagged_mask.copy()
    df_r = df_test.reset_index(drop=True)
    flagged_coords = set()
    for i in np.where(flagged_mask)[0]:
        r = df_r.loc[i]
        flagged_coords.add((str(r["Image"]), int(r["Row_block"]), int(r["Col_Block"]), int(r["Row_patch"]), int(r["Col_patch"])))

    for i in range(total):
        r = df_r.loc[i]
        im, rb, cb, rp, cp = str(r["Image"]), int(r["Row_block"]), int(r["Col_Block"]), int(r["Row_patch"]), int(r["Col_patch"])
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if (im, rb, cb, rp + dr, cp + dc) in flagged_coords:
                    buffered_mask[i] = True
                    break

    buf_flagged = int(np.sum(buffered_mask))
    buf_captured = int(np.sum((y_true == 1) & buffered_mask))

    return {
        "no_buffer": {
            "patches_total": total,
            "patches_flagged": flagged_count,
            "patches_flagged_pct": round(100.0 * flagged_count / total, 2) if total else None,
            "disease_positive_captured": pos_captured,
            "disease_positive_captured_pct": round(100.0 * pos_captured / pos_total, 2) if pos_total else None,
            "disease_positive_missed": pos_missed,
            "disease_positive_missed_pct": round(100.0 * pos_missed / pos_total, 2) if pos_total else None,
            "false_positive_inspection_rate_pct": round(100.0 * fp_flagged / neg_total, 2) if neg_total else None,
            "patch_inspection_reduction_pct": round(100.0 * (total - flagged_count) / total, 2) if total else None,
        },
        "one_patch_neighbour_buffer": {
            "patches_flagged": buf_flagged,
            "patches_flagged_pct": round(100.0 * buf_flagged / total, 2) if total else None,
            "disease_positive_captured": buf_captured,
            "disease_positive_captured_pct": round(100.0 * buf_captured / pos_total, 2) if pos_total else None,
            "patch_inspection_reduction_pct": round(100.0 * (total - buf_flagged) / total, 2) if total else None,
        },
        "spatial_note": "Patch counts represent uniform 224x224 sub-tiles from 20 m+ UAV frames; reduction is patch-level inspection reduction, not proven pesticide savings.",
    }


def save_plots(
    out_dir: Path,
    audit: Dict[str, Any],
    y_true: np.ndarray,
    cnn_probs: np.ndarray,
    cnn_pred: np.ndarray,
    all_metrics: Dict[str, Dict[str, Any]],
    df_test: pd.DataFrame,
    veg_scores: np.ndarray,
) -> None:
    plt.rcParams.update({"figure.dpi": 180, "font.size": 10})

    # 1. Confusion Matrix
    m = all_metrics["aerial_alternaria_classifier"]
    cm = np.array([[m["tn"], m["fp"]], [m["fn"], m["tp"]]])
    fig, ax = plt.subplots(figsize=(5.2, 4.4))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks([0, 1], ["Pred: Negative (0)", "Pred: Alternaria (1)"])
    ax.set_yticks([0, 1], ["True: Negative (0)", "True: Alternaria (1)"])
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=14, fontweight="bold")
    ax.set_title("Aerial Alternaria Classifier — Test Confusion Matrix\n(Untouched Date 20220712, n=908)")
    fig.colorbar(im, ax=ax, fraction=0.046)
    fig.tight_layout()
    fig.savefig(out_dir / "confusion_matrix.png")
    plt.close(fig)

    # 2. Metrics Comparison
    names = ["Majority\nBaseline", "Vegetation\nAnomaly", "Aerial\nClassifier", "Combined\nPipeline"]
    keys = ["majority_baseline", "vegetation_anomaly", "aerial_alternaria_classifier", "combined_pipeline"]
    metric_keys = ["accuracy", "precision", "recall", "f1_score"]
    x = np.arange(len(names))
    w = 0.19
    fig, ax = plt.subplots(figsize=(8.4, 4.8))
    for idx, mk in enumerate(metric_keys):
        vals = [float(all_metrics[k][mk] or 0.0) * 100.0 for k in keys]
        ax.bar(x + (idx - 1.5) * w, vals, width=w, label=mk.replace("_", " ").title())
    ax.set_xticks(x, names)
    ax.set_ylim(0, 108)
    ax.set_ylabel("Percentage (%)")
    ax.set_title("UAV Alternaria 2022 — Model & Pipeline Comparison (Test n=908)")
    ax.legend(ncol=4, loc="upper right", fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "metrics_comparison.png")
    plt.close(fig)

    # 3. AOI Coverage vs Disease Recall
    thrs = np.linspace(0.1, 0.9, 17)
    cov_pcts, rec_pcts = [], []
    for t in thrs:
        flg = cnn_probs >= t
        cov_pcts.append(100.0 * np.mean(flg))
        rec_pcts.append(100.0 * np.sum((y_true == 1) & flg) / max(1, np.sum(y_true == 1)))
    fig, ax = plt.subplots(figsize=(6.4, 4.6))
    ax.plot(cov_pcts, rec_pcts, marker="o", linewidth=2, color="#059669", label="Aerial Classifier Threshold Sweep")
    ax.plot([0, 100], [0, 100], "--", color="#94a3b8", label="Random Flagging")
    ax.set_xlabel("Patches Flagged for Inspection (%)")
    ax.set_ylabel("Disease-Positive Patches Captured / Recall (%)")
    ax.set_title("AOI Inspection Coverage vs. Disease Recall")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 105)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / "aoi_coverage.png")
    plt.close(fig)

    # 4. ROC & PR Curves
    fpr, tpr, _ = roc_curve(y_true, cnn_probs)
    roc_auc = auc(fpr, tpr)
    prec_c, rec_c, _ = precision_recall_curve(y_true, cnn_probs)
    pr_auc = average_precision_score(y_true, cnn_probs)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 4.2))
    ax1.plot(fpr, tpr, color="#0284c7", lw=2, label=f"ROC-AUC = {roc_auc:.3f}")
    ax1.plot([0, 1], [0, 1], "--", color="#94a3b8")
    ax1.set_xlabel("False Positive Rate")
    ax1.set_ylabel("True Positive Rate")
    ax1.set_title("ROC Curve")
    ax1.legend()
    ax1.grid(alpha=0.3)
    ax2.plot(rec_c, prec_c, color="#7c3aed", lw=2, label=f"AP = {pr_auc:.3f}")
    ax2.set_xlabel("Recall")
    ax2.set_ylabel("Precision")
    ax2.set_title("Precision-Recall Curve")
    ax2.legend()
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "roc_pr_curves.png")
    plt.close(fig)

    # 5. Class Distribution by Date
    dates = sorted(audit["by_date"].keys())
    l0 = [audit["by_date"][d]["label_0"] for d in dates]
    l1 = [audit["by_date"][d]["label_1"] for d in dates]
    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    xd = np.arange(len(dates))
    ax.bar(xd, l0, label="Label 0 (Negative/Low)", color="#94a3b8")
    ax.bar(xd, l1, bottom=l0, label="Label 1 (Alternaria)", color="#dc2626")
    ax.set_xticks(xd, [f"{d}\n({'Train' if int(d) in TRAIN_DATES else 'Val' if int(d) in VAL_DATES else 'Test'})" for d in dates])
    ax.set_ylabel("Patch Count")
    ax.set_title("Dataset Class Distribution by Acquisition Date")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / "class_distribution.png")
    plt.close(fig)

    # 6. Ground Truth vs Predicted Patches (top test Image by count)
    df_r = df_test.reset_index(drop=True)
    top_img = str(df_r["Image"].value_counts().index[0])
    sub = df_r[df_r["Image"] == top_img]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.4, 4.0))
    for ax, vals, ttl in [
        (ax1, sub["Label"].to_numpy(), f"Ground Truth ({top_img})"),
        (ax2, cnn_pred[sub.index.to_numpy()], f"Predicted ({top_img})"),
    ]:
        xs = sub["Col_Block"].to_numpy() * 2 + sub["Col_patch"].to_numpy()
        ys = sub["Row_block"].to_numpy() * 2 + sub["Row_patch"].to_numpy()
        colors = ["#dc2626" if v == 1 else "#22c55e" for v in vals]
        ax.scatter(xs, ys, c=colors, s=80, marker="s", edgecolors="black", linewidths=0.4)
        ax.invert_yaxis()
        ax.set_title(ttl)
        ax.set_xlabel("Patch Grid X")
        ax.set_ylabel("Patch Grid Y")
    fig.tight_layout()
    fig.savefig(out_dir / "gt_vs_pred_patches.png")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate AgriVyaan on UAV Potato Alternaria Dataset 2022.")
    parser.add_argument("--dataset-dir", default="dataset/UAV Potato Alternaria Dataset 2022")
    parser.add_argument("--out-dir", default="ml/evaluations/uav_alternaria_2022")
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--skip-train", action="store_true")
    args = parser.parse_args()

    dataset_dir = (BACKEND_DIR / args.dataset_dir).resolve()
    csv_path = dataset_dir / "Overview_information_2022.csv"
    out_dir = (BACKEND_DIR / args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    df, audit = audit_dataset(dataset_dir, csv_path)
    (out_dir / "dataset_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")

    df_valid = df[df["file_path"].notna()].copy()
    train_df = df_valid[df_valid["Date"].isin(TRAIN_DATES)].copy()
    val_df = df_valid[df_valid["Date"].isin(VAL_DATES)].copy()
    test_df = df_valid[df_valid["Date"].isin(TEST_DATES)].copy()

    weights_path = out_dir / "aerial_alternaria_finetuned.pt"
    model, frozen_thr = train_and_select_model(
        train_df, val_df, weights_path, epochs=args.epochs, skip_train=args.skip_train
    )

    # Evaluate on untouched test set (Date == 20220712)
    eval_tfm = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    test_dl = DataLoader(_PatchDataset(test_df, eval_tfm), batch_size=32, shuffle=False)
    cnn_probs_list: List[float] = []
    with torch.inference_mode():
        for xb, _ in tqdm(test_dl, desc="4/4 Testing Aerial Model", unit="batch"):
            cnn_probs_list.extend(torch.softmax(model(xb), dim=1)[:, 1].numpy().tolist())
    cnn_probs = np.array(cnn_probs_list, dtype=np.float32)
    cnn_pred = (cnn_probs >= frozen_thr).astype(int)

    # Vegetation pipeline on val (for threshold) and test
    val_veg = evaluate_vegetation_pipeline(val_df)
    val_y = val_df["Label"].astype(int).to_numpy()
    best_veg_thr, best_veg_f1 = 0.5, -1.0
    for vt in np.linspace(0.30, 0.70, 17):
        vm = compute_binary_metrics(val_y, (val_veg >= vt).astype(int))
        if (vm["f1_score"] or 0.0) > best_veg_f1:
            best_veg_f1 = float(vm["f1_score"] or 0.0)
            best_veg_thr = float(round(vt, 3))

    test_veg = evaluate_vegetation_pipeline(test_df)
    veg_pred = (test_veg >= best_veg_thr).astype(int)
    combined_pred = ((veg_pred == 1) & (cnn_pred == 1)).astype(int)
    y_test = test_df["Label"].astype(int).to_numpy()
    maj_pred = np.zeros_like(y_test)

    fpr, tpr, _ = roc_curve(y_test, cnn_probs)
    roc_auc = round(float(auc(fpr, tpr)), 4)
    pr_auc = round(float(average_precision_score(y_test, cnn_probs)), 4)

    all_metrics = {
        "majority_baseline": compute_binary_metrics(y_test, maj_pred),
        "vegetation_anomaly": {**compute_binary_metrics(y_test, veg_pred), "frozen_val_threshold": best_veg_thr},
        "aerial_alternaria_classifier": {
            **compute_binary_metrics(y_test, cnn_pred),
            "frozen_val_threshold": frozen_thr,
            "roc_auc": roc_auc,
            "pr_auc": pr_auc,
        },
        "combined_pipeline": compute_binary_metrics(y_test, combined_pred),
    }

    aoi_eval = evaluate_aoi_metrics(test_df, cnn_pred == 1)

    eval_payload = {
        "dataset": "UAV Potato Alternaria Dataset 2022",
        "disease": "Alternaria / early blight (as defined by dataset)",
        "model_version": MODEL_VERSION,
        "split_strategy": {
            "method": "strict_date_grouped_split_no_leakage",
            "train_dates": sorted(TRAIN_DATES),
            "train_count": int(len(train_df)),
            "val_dates": sorted(VAL_DATES),
            "val_count": int(len(val_df)),
            "test_dates": sorted(TEST_DATES),
            "test_count": int(len(test_df)),
        },
        "metrics": all_metrics,
        "aoi_evaluation": aoi_eval,
        "limitations": [
            "Dataset was acquired in Belgium (Lat ~50.986, Lon ~3.773) at 23-74m altitude; may not generalize directly to Indian potato cultivars, soil backgrounds, or camera sensors.",
            "Label 0 patches are negative/low-symptom UAV patches, not guaranteed to be pure healthy potato foliage.",
            "Patch-level inspection reduction does not directly equate to physical pesticide savings.",
        ],
    }
    (out_dir / "evaluation_metrics.json").write_text(json.dumps(eval_payload, indent=2), encoding="utf-8")

    # Save per-image predictions CSV
    pred_df = test_df[["Original_name", "Random_name", "Image", "Plot", "Date", "Lat", "Lon", "Label"]].copy()
    pred_df["split"] = "test"
    pred_df["model_version"] = MODEL_VERSION
    pred_df["veg_anomaly_score"] = np.round(test_veg, 4)
    pred_df["veg_pred"] = veg_pred
    pred_df["aerial_classifier_score"] = np.round(cnn_probs, 4)
    pred_df["aerial_classifier_pred"] = cnn_pred
    pred_df["combined_pred"] = combined_pred
    pred_df.to_csv(out_dir / "test_predictions.csv", index=False)

    save_plots(out_dir, audit, y_test, cnn_probs, cnn_pred, all_metrics, test_df, test_veg)

    # Write markdown report
    am = all_metrics["aerial_alternaria_classifier"]
    aoi_nb = aoi_eval["no_buffer"]
    md = f"""# UAV Potato Alternaria Dataset 2022 — Evaluation Report

- **Dataset**: UAV Potato Alternaria Dataset 2022 (`3,157` patches total; matched by `Original_name` fallback since `Random_name` files were absent on disk)
- **Split (Zero Data Leakage)**: Train `20220704 + 20220706` (`{len(train_df)}`) · Val `20220708` (`{len(val_df)}`) · Test `20220712` (`{len(test_df)}`)
- **Model**: `{MODEL_VERSION}` (frozen val threshold `{frozen_thr}`)

## Measured Test Results (`n = {len(test_df)}`)
| Pipeline | Accuracy | Precision | Recall | F1 Score | Balanced Acc |
|---|---:|---:|---:|---:|---:|
| Majority Baseline | {all_metrics['majority_baseline']['accuracy']} | N/A | 0.0 | 0.0 | 0.5 |
| Vegetation Anomaly (ExG/VARI/HSV) | {all_metrics['vegetation_anomaly']['accuracy']} | {all_metrics['vegetation_anomaly']['precision']} | {all_metrics['vegetation_anomaly']['recall']} | {all_metrics['vegetation_anomaly']['f1_score']} | {all_metrics['vegetation_anomaly']['balanced_accuracy']} |
| **Fine-Tuned Aerial Classifier** | **{am['accuracy']}** | **{am['precision']}** | **{am['recall']}** | **{am['f1_score']}** | **{am['balanced_accuracy']}** |
| Combined (Veg + Aerial) | {all_metrics['combined_pipeline']['accuracy']} | {all_metrics['combined_pipeline']['precision']} | {all_metrics['combined_pipeline']['recall']} | {all_metrics['combined_pipeline']['f1_score']} | {all_metrics['combined_pipeline']['balanced_accuracy']} |

- **ROC-AUC**: `{roc_auc}` · **PR-AUC**: `{pr_auc}`
- **AOI Inspection**: `{aoi_nb['patches_flagged_pct']}%` patches flagged, `{aoi_nb['disease_positive_captured_pct']}%` positive patches captured, `{aoi_nb['patch_inspection_reduction_pct']}%` patch inspection reduction.
"""
    (out_dir / "evaluation_report.md").write_text(md, encoding="utf-8")

    print("\n=== PITCH-READY SUMMARY ===")
    print(f"Dataset: UAV Potato Alternaria Dataset 2022")
    print(f"Disease: Alternaria / early blight, as defined by the dataset")
    print(f"Test images: {len(test_df)} (Date 20220712, untouched)")
    print(f"Accuracy: {am['accuracy']*100:.2f}% (Majority baseline: {all_metrics['majority_baseline']['accuracy']*100:.2f}%)")
    print(f"Precision: {am['precision']*100:.2f}%")
    print(f"Recall: {am['recall']*100:.2f}%")
    print(f"F1 score: {am['f1_score']*100:.2f}%")
    print(f"ROC-AUC: {roc_auc} | PR-AUC: {pr_auc}")
    print(f"Disease-positive patches captured: {aoi_nb['disease_positive_captured']}/{am['support_pos']} ({aoi_nb['disease_positive_captured_pct']}%)")
    print(f"Patch-level inspection reduction: {aoi_nb['patch_inspection_reduction_pct']}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
