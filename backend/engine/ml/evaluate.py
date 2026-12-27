"""Pure metric helpers for the optional ML models.

Every number written to ``backend/ml/metrics/*.json`` comes from these
functions applied to real held-out predictions. Nothing here invents a score:
with no trained weights or no predictions there is no metrics file.
"""
from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

EPS = 1e-12


# ---------------------------------------------------------------------------
# probabilities and basic scores
# ---------------------------------------------------------------------------
def softmax(logits: Any, temperature: float = 1.0) -> np.ndarray:
    arr = np.asarray(logits, dtype=np.float64)
    t = max(float(temperature), 1e-6)
    arr = arr / t
    arr = arr - np.max(arr, axis=-1, keepdims=True)
    exp = np.exp(arr)
    return exp / np.sum(exp, axis=-1, keepdims=True)


def _as_label_indices(labels: Sequence[Any], classes: Sequence[str]) -> np.ndarray:
    index = {str(c): i for i, c in enumerate(classes)}
    out = []
    for lab in labels:
        key = str(lab)
        if key not in index:
            raise ValueError(f"label {key!r} is not in classes {list(classes)}")
        out.append(index[key])
    return np.asarray(out, dtype=np.int64)


def _safe_div(a: float, b: float) -> float:
    return float(a) / float(b) if b else 0.0


def confusion_matrix(y_true: Sequence[Any], y_pred: Sequence[Any], classes: Sequence[str]) -> List[List[int]]:
    true_idx = _as_label_indices(y_true, classes)
    pred_idx = _as_label_indices(y_pred, classes)
    if len(true_idx) != len(pred_idx):
        raise ValueError("y_true and y_pred lengths differ")
    n = len(classes)
    cm = np.zeros((n, n), dtype=np.int64)
    for t, p in zip(true_idx, pred_idx):
        cm[int(t), int(p)] += 1
    return cm.tolist()


def classification_metrics(
    y_true: Sequence[Any],
    probs: Any,
    classes: Sequence[str],
) -> Dict[str, Any]:
    """Per-class precision / recall / F1, macro F1 and the confusion matrix.

    ``probs`` is (n_records, n_classes) in the order of ``classes``.
    """
    classes = [str(c) for c in classes]
    true_idx = _as_label_indices(y_true, classes)
    arr = np.asarray(probs, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != len(classes):
        raise ValueError(f"probs must have shape (n, {len(classes)})")
    if arr.shape[0] != len(true_idx):
        raise ValueError("probs and labels lengths differ")
    pred_idx = np.argmax(arr, axis=1)
    cm = np.zeros((len(classes), len(classes)), dtype=np.int64)
    for t, p in zip(true_idx, pred_idx):
        cm[int(t), int(p)] += 1
    per_class: List[Dict[str, Any]] = []
    f1s: List[float] = []
    supports: List[int] = []
    for i, name in enumerate(classes):
        tp = int(cm[i, i])
        fp = int(cm[:, i].sum() - tp)
        fn = int(cm[i, :].sum() - tp)
        support = int(cm[i, :].sum())
        precision = _safe_div(tp, tp + fp)
        recall = _safe_div(tp, tp + fn)
        f1 = _safe_div(2 * precision * recall, precision + recall)
        per_class.append({
            "class": name,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": support,
            "tp": tp, "fp": fp, "fn": fn,
        })
        f1s.append(f1)
        supports.append(support)
    total = int(cm.sum())
    correct = int(np.trace(cm))
    macro_f1 = float(np.mean(f1s)) if f1s else 0.0
    weighted_f1 = _safe_div(sum(f * s for f, s in zip(f1s, supports)), sum(supports))
    return {
        "record_count": total,
        "classes": classes,
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
        "confusion_matrix_axes": {"rows": "actual", "cols": "predicted", "order": classes},
        "overall_agreement": round(_safe_div(correct, total), 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "note": "Held-out records only. Not a survey score and not a diagnosis.",
    }


# ---------------------------------------------------------------------------
# precision-recall curves (one-vs-rest)
# ---------------------------------------------------------------------------
def pr_curve(y_true_binary: Sequence[int], scores: Sequence[float], thresholds: Optional[Sequence[float]] = None) -> List[Dict[str, Any]]:
    y = np.asarray(y_true_binary, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    if len(y) != len(s):
        raise ValueError("binary labels and scores lengths differ")
    steps = list(thresholds) if thresholds is not None else [round(i / 20.0, 2) for i in range(20, -1, -1)]
    out: List[Dict[str, Any]] = []
    positives = int(y.sum())
    for thr in steps:
        pred = (s >= float(thr)).astype(np.int64)
        tp = int(((pred == 1) & (y == 1)).sum())
        fp = int(((pred == 1) & (y == 0)).sum())
        fn = int(((pred == 0) & (y == 1)).sum())
        precision = _safe_div(tp, tp + fp)
        recall = _safe_div(tp, tp + fn)
        out.append({
            "threshold": round(float(thr), 4),
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "tp": tp, "fp": fp, "fn": fn, "positives": positives,
        })
    return out


def pr_curves_multiclass(y_true: Sequence[Any], probs: Any, classes: Sequence[str]) -> Dict[str, List[Dict[str, Any]]]:
    classes = [str(c) for c in classes]
    y = _as_label_indices(y_true, classes)
    arr = np.asarray(probs, dtype=np.float64)
    out: Dict[str, List[Dict[str, Any]]] = {}
    for i, name in enumerate(classes):
        out[name] = pr_curve((y == i).astype(int).tolist(), arr[:, i].tolist())
    return out


def average_precision(y_true_binary: Sequence[int], scores: Sequence[float]) -> float:
    """Step-wise average precision (no interpolation assumptions)."""
    y = np.asarray(y_true_binary, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    if y.sum() == 0:
        return 0.0
    order = np.argsort(-s, kind="mergesort")
    y_sorted = y[order]
    s_sorted = s[order]
    tp = 0
    fp = 0
    prev_recall = 0.0
    ap = 0.0
    i = 0
    n = len(y_sorted)
    while i < n:
        j = i
        while j < n and s_sorted[j] == s_sorted[i]:
            if y_sorted[j] == 1:
                tp += 1
            else:
                fp += 1
            j += 1
        recall = tp / float(y.sum())
        precision = _safe_div(tp, tp + fp)
        ap += (recall - prev_recall) * precision
        prev_recall = recall
        i = j
    return float(ap)


# ---------------------------------------------------------------------------
# calibration and temperature scaling
# ---------------------------------------------------------------------------
def brier_score(y_true_binary: Sequence[int], probs_positive: Sequence[float]) -> float:
    y = np.asarray(y_true_binary, dtype=np.float64)
    p = np.asarray(probs_positive, dtype=np.float64)
    return float(np.mean((p - y) ** 2)) if len(y) else 0.0


def calibration_bins(y_true_binary: Sequence[int], probs_positive: Sequence[float], n_bins: int = 10) -> Dict[str, Any]:
    y = np.asarray(y_true_binary, dtype=np.float64)
    p = np.clip(np.asarray(probs_positive, dtype=np.float64), 0.0, 1.0)
    n_bins = max(1, int(n_bins))
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    bins: List[Dict[str, Any]] = []
    ece = 0.0
    mce = 0.0
    total = len(y)
    for i in range(n_bins):
        lo, hi = float(edges[i]), float(edges[i + 1])
        if i == n_bins - 1:
            mask = (p >= lo) & (p <= hi)
        else:
            mask = (p >= lo) & (p < hi)
        count = int(mask.sum())
        if count == 0:
            bins.append({"low": round(lo, 3), "high": round(hi, 3), "count": 0,
                         "mean_probability": None, "observed_rate": None})
            continue
        mean_p = float(p[mask].mean())
        obs = float(y[mask].mean())
        gap = abs(obs - mean_p)
        ece += (count / total) * gap if total else 0.0
        mce = max(mce, gap)
        bins.append({
            "low": round(lo, 3), "high": round(hi, 3), "count": count,
            "mean_probability": round(mean_p, 4), "observed_rate": round(obs, 4),
        })
    return {
        "bins": bins,
        "expected_calibration_error": round(float(ece), 4),
        "max_calibration_error": round(float(mce), 4),
        "brier_score": round(brier_score(y, p), 4),
        "record_count": total,
    }


def _nll(logits: np.ndarray, y: np.ndarray, temperature: float) -> float:
    probs = softmax(logits, temperature)
    p_true = np.clip(probs[np.arange(len(y)), y], EPS, 1.0)
    return float(-np.mean(np.log(p_true)))


def fit_temperature(logits: Any, y_true: Sequence[int], *, low: float = 0.05, high: float = 20.0, iters: int = 80) -> Dict[str, Any]:
    """Fit one temperature on held-out logits by minimising negative log-likelihood.

    Deterministic golden-section search over log(temperature). Returns the
    temperature and the NLL before/after; no labels are changed.
    """
    arr = np.asarray(logits, dtype=np.float64)
    if arr.ndim != 2:
        raise ValueError("logits must be a 2D array")
    y = np.asarray(y_true, dtype=np.int64)
    if len(y) != arr.shape[0]:
        raise ValueError("logits and labels lengths differ")
    if len(y) == 0:
        return {"temperature": 1.0, "nll_before": None, "nll_after": None, "record_count": 0}
    before = _nll(arr, y, 1.0)
    a, b = math.log(float(low)), math.log(float(high))
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    c, d = b - gr * (b - a), a + gr * (b - a)
    fc, fd = _nll(arr, y, math.exp(c)), _nll(arr, y, math.exp(d))
    for _ in range(int(iters)):
        if fc <= fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = _nll(arr, y, math.exp(c))
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = _nll(arr, y, math.exp(d))
    best_t = math.exp((a + b) / 2.0)
    # Temperature never needs to be below 1 for probability sharpening here:
    # allow the fit to choose, but report the value it found.
    after = _nll(arr, y, best_t)
    if after > before:
        best_t = 1.0
        after = before
    return {
        "temperature": round(float(best_t), 4),
        "nll_before": round(float(before), 4),
        "nll_after": round(float(after), 4),
        "record_count": int(len(y)),
        "method": "golden-section search on log(temperature), held-out fold only",
    }


# ---------------------------------------------------------------------------
# domain shift summary
# ---------------------------------------------------------------------------
def compare_domains(source: Mapping[str, Any], target: Mapping[str, Any], *, source_name: str = "source_domain",
                    target_name: str = "target_domain") -> Dict[str, Any]:
    """Summarise how far a model moves between two evaluation sets."""
    s = float(source.get("macro_f1") or 0.0)
    t = float(target.get("macro_f1") or 0.0)
    return {
        "source_domain": source_name,
        "target_domain": target_name,
        "source_macro_f1": round(s, 4),
        "target_macro_f1": round(t, 4),
        "delta_macro_f1": round(t - s, 4),
        "drop_ratio": round((s - t) / s, 4) if s > 0 else None,
        "note": "Cross-domain results describe these datasets only. The survey images remain unlabelled and no survey score is claimed.",
    }


# ---------------------------------------------------------------------------
# exported ONNX latency on CPU
# ---------------------------------------------------------------------------
def onnx_latency_ms(onnx_path: Any, input_shape: Sequence[int], *, runs: int = 20, warmup: int = 3) -> Dict[str, Any]:
    """Measure CPU latency of an exported ONNX model. Guarded on onnxruntime."""
    import os

    path = str(onnx_path)
    if not os.path.isfile(path):
        return {"status": "missing", "path": path, "note": "No exported ONNX file found; latency not measured."}
    try:
        import onnxruntime as ort
    except Exception as exc:  # noqa: BLE001
        return {"status": "unavailable", "error": f"{type(exc).__name__}: {exc}"}
    try:
        sess = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
        in_name = sess.get_inputs()[0].name
        arr = np.zeros(tuple(int(v) for v in input_shape), dtype=np.float32)
        for _ in range(max(0, int(warmup))):
            sess.run(None, {in_name: arr})
        times: List[float] = []
        for _ in range(max(1, int(runs))):
            t0 = time.perf_counter()
            sess.run(None, {in_name: arr})
            times.append((time.perf_counter() - t0) * 1000.0)
        sorted_t = sorted(times)
        return {
            "status": "ok",
            "provider": "CPUExecutionProvider",
            "runs": len(times),
            "warmup": int(warmup),
            "mean_ms": round(float(np.mean(sorted_t)), 3),
            "median_ms": round(float(np.median(sorted_t)), 3),
            "p95_ms": round(float(sorted_t[min(len(sorted_t) - 1, int(math.ceil(0.95 * len(sorted_t))) - 1)]), 3),
            "note": "Desktop CPU latency for one batch-1 forward pass; not a phone measurement.",
        }
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "error": f"{type(exc).__name__}: {exc}"}


# ---------------------------------------------------------------------------
# full metrics document
# ---------------------------------------------------------------------------
def build_metrics_document(
    *,
    model: str,
    task: str,
    classes: Sequence[str],
    y_true: Sequence[Any],
    probs: Any,
    logits: Optional[Any] = None,
    domain: str = "held_out",
    temperature: Optional[float] = None,
    latency: Optional[Mapping[str, Any]] = None,
    cross_domain: Optional[Mapping[str, Any]] = None,
    dataset_cards: Optional[Sequence[str]] = None,
    trained: bool = True,
) -> Dict[str, Any]:
    classes = [str(c) for c in classes]
    arr = np.asarray(probs, dtype=np.float64)
    metrics = classification_metrics(y_true, arr, classes)
    y_idx = _as_label_indices(y_true, classes)
    pr = pr_curves_multiclass(y_true, arr, classes)
    positive_idx = [i for i, c in enumerate(classes) if c.lower() != "healthy"]
    if positive_idx:
        pos_true = [1 if int(y) in positive_idx else 0 for y in y_idx]
        pos_scores = arr[:, positive_idx].sum(axis=1)
    else:
        pos_true = [int(y) for y in y_idx]
        pos_scores = arr[:, 0]
    cal = calibration_bins(pos_true, pos_scores)
    average_precision_pos = round(average_precision(pos_true, pos_scores), 4)
    temp = None
    if logits is not None and temperature is None:
        temp = fit_temperature(logits, y_idx.tolist())
    elif temperature is not None:
        temp = {"temperature": round(float(temperature), 4), "method": "reported by training loop"}
    doc: Dict[str, Any] = {
        "schema": 1,
        "trained": bool(trained),
        "model": model,
        "task": task,
        "classes": classes,
        "domain": domain,
        "dataset_cards": list(dataset_cards or []),
        **metrics,
        "pr_curves": pr,
        "average_precision_positive": average_precision_pos,
        "calibration": cal,
        "temperature_scaling": temp,
        "onnx_cpu_latency": dict(latency) if latency else {"status": "not_measured"},
        "cross_domain": dict(cross_domain) if cross_domain else None,
        "language": {
            "claims": "Metrics describe held-out records from the named dataset only. No accuracy is claimed for this survey.",
            "this_is": "a possible pattern, not a lab test",
        },
        "created_at": None,
    }
    return doc


def neutral_metrics_keys(doc: Mapping[str, Any]) -> Dict[str, Any]:
    """Return the document unchanged; kept as the single place metrics pass through."""
    return dict(doc)
