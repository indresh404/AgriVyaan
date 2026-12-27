"""Reusable ConvNeXt-Small Potato Disease Classifier service.

Model: ixrbhii/potato-disease-convnext (https://huggingface.co/ixrbhii/potato-disease-convnext)
Attribution: Multi-crop disease models, IXR (agritechixr) and original training datasets.
License: CC BY 4.0.

This module is strictly independent of weather APIs, soil analysis, AOI
generation, recommendation logic, and LLM explanations.
"""
from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import structlog
from PIL import Image

log = structlog.get_logger()

DEFAULT_MODEL_ID = "ixrbhii/potato-disease-convnext"
DEFAULT_REVISION = "c14b0e9b3410078e16d9df8a001e8d5caad90f06"
DEFAULT_CONFIDENCE_THRESHOLD = 0.45
THRESHOLD_NOTE = "Provisional screening threshold, not a diagnostic cutoff."


def derive_assessment_label(
    predicted_class: Optional[str],
    model_score: Optional[float],
    inference_status: str,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> str:
    """Return the user-facing assessment label without promoting Healthy or low scores."""
    if (
        inference_status
        in (
            "model_unavailable",
            "inference_failed",
            "inference_timeout",
            "invalid_image",
            "rejected_quality",
        )
        or not predicted_class
    ):
        return "Prediction unavailable."

    norm = predicted_class.strip().lower()
    if norm == "healthy":
        return "No clear blight prediction."

    if inference_status == "uncertain" or (
        model_score is not None and float(model_score) < float(confidence_threshold)
    ):
        return "Inconclusive — human review required."

    if norm == "early blight":
        return "Possible Early Blight"
    if norm == "late blight":
        return "Possible Late Blight"
    return f"Possible {predicted_class}"


@dataclass
class ClassScore:
    label: str
    score: float

    def to_dict(self) -> Dict[str, Any]:
        return {"label": self.label, "score": round(self.score, 6)}


@dataclass
class ClassificationResult:
    predicted_class: str
    model_score: float
    status: str  # possible_disease | healthy_leaf | uncertain
    requires_verification: bool
    is_uncertain: bool
    class_scores: List[ClassScore]
    inference_time_ms: float
    model_id: str
    model_architecture: str
    model_revision: Optional[str]
    device: str
    confidence_threshold: float
    assessment_label: str = ""
    meets_threshold: Optional[bool] = None
    threshold_note: str = THRESHOLD_NOTE
    warnings: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.meets_threshold is None:
            self.meets_threshold = not self.is_uncertain
        if not self.assessment_label:
            self.assessment_label = derive_assessment_label(
                self.predicted_class,
                self.model_score,
                self.status,
                self.confidence_threshold,
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "predicted_class": self.predicted_class,
            "model_score": round(self.model_score, 6),
            "status": self.status,
            "assessment_label": self.assessment_label,
            "meets_threshold": self.meets_threshold,
            "threshold_note": self.threshold_note,
            "requires_verification": self.requires_verification,
            "is_uncertain": self.is_uncertain,
            "class_scores": [cs.to_dict() for cs in self.class_scores],
            "inference_time_ms": round(self.inference_time_ms, 2),
            "model_id": self.model_id,
            "model_architecture": self.model_architecture,
            "model_revision": self.model_revision,
            "device": self.device,
            "confidence_threshold": self.confidence_threshold,
            "warnings": list(self.warnings),
        }


class ClassifierUnavailableError(RuntimeError):
    """Raised when the pretrained model is not loaded or failed to initialize."""


class PotatoDiseaseClassifier:
    """Singleton-friendly wrapper around ConvNeXt-Small potato leaf classifier."""

    def __init__(
        self,
        *,
        model_id: str = DEFAULT_MODEL_ID,
        revision: Optional[str] = DEFAULT_REVISION,
        local_model_dir: Optional[str] = None,
        cache_dir: Optional[str] = None,
        offline_only: bool = False,
        confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
        hf_token: Optional[str] = None,
    ) -> None:
        self.model_id = model_id
        self.revision = revision or None
        self.local_model_dir = local_model_dir or None
        self.cache_dir = cache_dir or None
        self.offline_only = offline_only
        self.confidence_threshold = float(confidence_threshold)
        self.hf_token = hf_token or None

        self._lock = threading.Lock()
        self._model = None
        self._transform = None
        self._labels: List[str] = []
        self._architecture: str = "convnext_small"
        self._device: str = "cpu"
        self._dtype: str = "float32"
        self._load_time_ms: Optional[float] = None
        self._model_status: str = "not_loaded"
        self._load_error: Optional[str] = None
        self._source_mode: str = "uninitialized"

    @property
    def is_loaded(self) -> bool:
        return self._model is not None and self._transform is not None and len(self._labels) > 0

    def health_metadata(self) -> Dict[str, Any]:
        """Return safe health metadata without exposing internal filesystem paths or secrets."""
        return {
            "model_loaded": self.is_loaded,
            "model_id": self.model_id,
            "model_architecture": self._architecture,
            "model_revision": self.revision,
            "device": self._device,
            "dtype": self._dtype,
            "inference_ready": self.is_loaded,
            "model_status": self._model_status,
            "source_mode": self._source_mode,
            "load_time_ms": round(self._load_time_ms, 2) if self._load_time_ms is not None else None,
            "supported_classes": list(self._labels),
            "confidence_threshold": self.confidence_threshold,
            "error": self._load_error if not self.is_loaded else None,
        }

    def _resolve_local_dir(self) -> Optional[Path]:
        if not self.local_model_dir:
            return None
        cand = Path(self.local_model_dir)
        if not cand.is_absolute():
            # Resolve relative to backend/ directory
            backend_dir = Path(__file__).resolve().parents[3]
            cand = (backend_dir / cand).resolve()
        return cand

    def load(self) -> bool:
        """Load model weights and preprocessing transforms once per process."""
        with self._lock:
            if self.is_loaded:
                return True
            t0 = time.perf_counter()
            self._model_status = "loading"
            self._load_error = None
            try:
                import safetensors.torch
                import timm
                import torch

                if self.hf_token and not os.environ.get("HF_TOKEN"):
                    os.environ["HF_TOKEN"] = self.hf_token
                if self.offline_only:
                    os.environ["HF_HUB_OFFLINE"] = "1"

                device = "cuda" if torch.cuda.is_available() else "cpu"
                self._device = device
                self._dtype = "float32"

                local_dir = self._resolve_local_dir()
                if local_dir and local_dir.is_dir():
                    cfg_path = local_dir / "config.json"
                    weights_path = local_dir / "model.safetensors"
                    if not cfg_path.is_file() or not weights_path.is_file():
                        raise FileNotFoundError(
                            "Local model directory is missing config.json or model.safetensors"
                        )
                    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                    arch = str(cfg.get("architecture") or "convnext_small")
                    labels = list(cfg.get("label_names") or [])
                    num_classes = int(cfg.get("num_classes") or len(labels))
                    if not labels or len(labels) != num_classes:
                        raise ValueError("Invalid label_names in model config.json")

                    model = timm.create_model(arch, pretrained=False, num_classes=num_classes)
                    state_dict = safetensors.torch.load_file(str(weights_path), device="cpu")
                    model.load_state_dict(state_dict, strict=True)
                    pretrained_cfg = dict(cfg.get("pretrained_cfg") or {})
                    pretrained_cfg.update(
                        {
                            "hf_hub_id": self.model_id,
                            "architecture": arch,
                            "num_classes": num_classes,
                            "label_names": labels,
                        }
                    )
                    model.pretrained_cfg = pretrained_cfg
                    self._source_mode = "local_dir"
                else:
                    # Download or load from Hugging Face Hub cache
                    from huggingface_hub import snapshot_download

                    dl_kwargs: Dict[str, Any] = {
                        "repo_id": self.model_id,
                        "allow_patterns": ["config.json", "model.safetensors"],
                        "local_files_only": self.offline_only,
                    }
                    if self.revision:
                        dl_kwargs["revision"] = self.revision
                    if self.cache_dir:
                        dl_kwargs["cache_dir"] = self.cache_dir
                    if self.hf_token:
                        dl_kwargs["token"] = self.hf_token

                    hub_dir = Path(snapshot_download(**dl_kwargs))
                    cfg = json.loads((hub_dir / "config.json").read_text(encoding="utf-8"))
                    arch = str(cfg.get("architecture") or "convnext_small")
                    labels = list(cfg.get("label_names") or [])
                    num_classes = int(cfg.get("num_classes") or len(labels))
                    if not labels or len(labels) != num_classes:
                        raise ValueError("Invalid label_names in model config.json")

                    model = timm.create_model(arch, pretrained=False, num_classes=num_classes)
                    state_dict = safetensors.torch.load_file(
                        str(hub_dir / "model.safetensors"), device="cpu"
                    )
                    model.load_state_dict(state_dict, strict=True)
                    pretrained_cfg = dict(cfg.get("pretrained_cfg") or {})
                    pretrained_cfg.update(
                        {
                            "hf_hub_id": self.model_id,
                            "architecture": arch,
                            "num_classes": num_classes,
                            "label_names": labels,
                        }
                    )
                    model.pretrained_cfg = pretrained_cfg
                    self._source_mode = "hf_cache" if self.offline_only else "hf_hub"

                model = model.to(device=device, dtype=torch.float32).eval()
                data_cfg = timm.data.resolve_model_data_config(model)
                transform = timm.data.create_transform(**data_cfg, is_training=False)

                self._model = model
                self._transform = transform
                self._labels = labels
                self._architecture = arch
                self._load_time_ms = (time.perf_counter() - t0) * 1000.0
                self._model_status = "ready"
                log.info(
                    "potato_classifier_loaded",
                    model_id=self.model_id,
                    architecture=self._architecture,
                    device=self._device,
                    labels=self._labels,
                    source_mode=self._source_mode,
                    load_time_ms=round(self._load_time_ms, 2),
                )
                return True
            except Exception as exc:
                self._model = None
                self._transform = None
                self._labels = []
                self._load_time_ms = (time.perf_counter() - t0) * 1000.0
                self._model_status = "unavailable"
                self._load_error = f"{type(exc).__name__}: {exc}"
                log.error(
                    "potato_classifier_load_failed",
                    model_id=self.model_id,
                    error=self._load_error,
                )
                return False

    def predict(self, image: Image.Image) -> ClassificationResult:
        """Run inference on a validated PIL Image and return sorted class scores."""
        if not self.is_loaded:
            raise ClassifierUnavailableError(
                self._load_error or "Potato disease classifier model is not loaded."
            )
        if image is None:
            raise ValueError("Input image is None.")

        import torch

        rgb = image.convert("RGB")
        t0 = time.perf_counter()
        tensor = self._transform(rgb).unsqueeze(0).to(device=self._device, dtype=torch.float32)

        with torch.inference_mode():
            logits = self._model(tensor)
            probs = torch.softmax(logits, dim=-1).squeeze(0).detach().cpu().tolist()

        inference_time_ms = (time.perf_counter() - t0) * 1000.0

        if len(probs) != len(self._labels):
            raise RuntimeError(
                f"Model output size ({len(probs)}) does not match label count ({len(self._labels)})."
            )

        scored = [
            ClassScore(label=label, score=float(prob))
            for label, prob in zip(self._labels, probs)
        ]
        scored.sort(key=lambda item: item.score, reverse=True)

        top = scored[0]
        is_uncertain = top.score < self.confidence_threshold
        warnings: List[str] = []

        if is_uncertain:
            status = "uncertain"
            warnings.append(
                f"Top model score ({top.score:.2f}) is below the provisional threshold ({self.confidence_threshold:.2f}). "
                "Capture a clearer, well-lit close-up photograph of the potato leaf."
            )
        elif top.label.strip().lower() == "healthy":
            status = "healthy_leaf"
            warnings.append(
                "No visible symptoms matching the supported disease classes were identified in this image. "
                "Do not conclude the entire field is healthy from a single leaf."
            )
        else:
            status = "possible_disease"
            warnings.append(
                f"Possible {top.label} pattern detected. Operator verification is required before taking action. "
                "Model score is not a measure of disease severity or field accuracy."
            )

        assessment_label = derive_assessment_label(
            top.label, top.score, status, self.confidence_threshold
        )

        return ClassificationResult(
            predicted_class=top.label,
            model_score=top.score,
            status=status,
            assessment_label=assessment_label,
            meets_threshold=not is_uncertain,
            threshold_note=THRESHOLD_NOTE,
            requires_verification=True,
            is_uncertain=is_uncertain,
            class_scores=scored,
            inference_time_ms=inference_time_ms,
            model_id=self.model_id,
            model_architecture=self._architecture,
            model_revision=self.revision,
            device=self._device,
            confidence_threshold=self.confidence_threshold,
            warnings=warnings,
        )


_CLASSIFIER_SINGLETON: Optional[PotatoDiseaseClassifier] = None
_SINGLETON_LOCK = threading.Lock()


def get_potato_classifier() -> PotatoDiseaseClassifier:
    """Return the process-wide PotatoDiseaseClassifier instance configured from Settings."""
    global _CLASSIFIER_SINGLETON
    with _SINGLETON_LOCK:
        if _CLASSIFIER_SINGLETON is None:
            from app.config import get_settings

            s = get_settings()
            _CLASSIFIER_SINGLETON = PotatoDiseaseClassifier(
                model_id=s.hf_potato_model_id,
                revision=s.hf_potato_model_revision or None,
                local_model_dir=s.hf_local_model_dir or None,
                cache_dir=s.hf_cache_dir or None,
                offline_only=s.hf_offline_only,
                confidence_threshold=s.disease_confidence_threshold,
                hf_token=s.hf_token or None,
            )
        return _CLASSIFIER_SINGLETON


def reset_potato_classifier_for_tests(instance: Optional[PotatoDiseaseClassifier] = None) -> None:
    """Test helper to inject or reset the classifier singleton."""
    global _CLASSIFIER_SINGLETON
    with _SINGLETON_LOCK:
        _CLASSIFIER_SINGLETON = instance
