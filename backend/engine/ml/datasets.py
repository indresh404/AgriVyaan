"""Dataset cards for the optional training/evaluation work.

Nothing here downloads data. The cards describe the public datasets the
optional training path can use, what their labels mean, how they must be
split, and what is not known (licences, exact versions). Public leaf datasets
are lab-style photos; a model trained on them is not validated on this
survey's phone photos and UAV frame. Values marked TO VERIFY must be checked
by a person before any download or publication.
"""
from __future__ import annotations

from typing import Any, Dict, List


def dataset_cards() -> List[Dict[str, Any]]:
    """Return the dataset cards (static metadata, no network, no file reads)."""
    return [
        {
            "id": "uav_potato_alternaria",
            "name": "UAV Potato Alternaria 2019/2022",
            "modality": "aerial UAV RGB patches over potato plots",
            "source": "public research dataset (2019 and 2022 campaigns)",
            "access": "manual download by the operator; not bundled here",
            "licence": "TO VERIFY on the dataset landing page before use or redistribution",
            "citation": "TO VERIFY from the dataset landing page",
            "classes": ["alternaria_compatible", "healthy"],
            "suggested_task": "aerial_patch_classifier",
            "label_kind": "patch-level Alternaria (early blight) labels",
            "split_fields": ["flight_id", "plot_id", "date"],
            "split_note": "Split by flight, plot and date. Patches from one flight or plot never cross splits.",
            "use_for": "cross-domain test and optional aerial_patch_classifier training",
            "limits": [
                "Different camera, altitude and country from this survey.",
                "Labels describe Alternaria-like symptoms, not a lab test for this crop.",
                "Patch labels must not be treated as a diagnosis of the survey crop.",
            ],
            "selection_rule": "Keep one patch per grid cell per flight to reduce near-duplicate frames.",
        },
        {
            "id": "hf_project_agml_potato_leaf_blight",
            "name": "Hugging Face Project-AgML/potato_leaf_blight_classification",
            "modality": "close-up leaf images",
            "source": "Hugging Face Hub dataset Project-AgML/potato_leaf_blight_classification",
            "access": "download with huggingface_hub when the optional package and HF_TOKEN (if needed) are set",
            "licence": "TO VERIFY on the Hugging Face dataset card before use",
            "citation": "TO VERIFY from the Hugging Face dataset card",
            "classes": ["early_blight", "late_blight", "healthy"],
            "suggested_task": "leaf_classifier",
            "label_kind": "leaf-level disease class labels",
            "split_fields": ["source_image", "source", "date"],
            "split_note": "Split by source image (and source folder when present). Augmented copies of one image stay in one split.",
            "use_for": "optional leaf_classifier pre-training or comparison",
            "limits": [
                "Leaf photos differ in background, lighting and phone camera from this survey's close-ups.",
                "Class names come from the dataset card and are not confirmed for this crop.",
                "Any score on this dataset is a dataset score only, not a survey score.",
            ],
            "selection_rule": "De-duplicate by image hash before splitting; keep all variants of one source image together.",
        },
        {
            "id": "plantvillage",
            "name": "PlantVillage (optional)",
            "modality": "single leaf images on plain backgrounds",
            "source": "public PlantVillage dataset (optional; only when the operator already has a licensed copy)",
            "access": "manual download; not bundled here",
            "licence": "TO VERIFY (check the current PlantVillage terms) before use",
            "citation": "TO VERIFY from the dataset landing page",
            "classes": ["early_blight", "late_blight", "healthy"],
            "suggested_task": "leaf_classifier",
            "label_kind": "leaf-level class labels",
            "split_fields": ["source_image", "plant_id", "source"],
            "split_note": "Split by source image / plant. Do not split leaves of one plant across train and test.",
            "use_for": "optional pre-training or backbone comparison only",
            "limits": [
                "Plain lab backgrounds are far from field close-ups and UAV frames.",
                "High lab scores do not transfer automatically to field photos.",
                "This is a public dataset, not the survey data used by the engine.",
                "Licence and exact class subset must be recorded before use.",
            ],
            "selection_rule": "Use only the potato classes and keep the source image identifier in every record.",
        },
        {
            "id": "wageningen_2026",
            "name": "Wageningen potato dataset (optional, 2026)",
            "modality": "field images with optional box labels",
            "source": "Wageningen University & Research release (optional)",
            "access": "manual download only after a person checks the licence",
            "licence": "TO VERIFY: do not download or use until the licence is checked and recorded",
            "citation": "TO VERIFY from the release page",
            "classes": ["blight_lesion"],
            "suggested_task": "yolo_blight",
            "label_kind": "box labels around lesions (required for detector training)",
            "split_fields": ["flight_id", "plot_id", "date", "source_image"],
            "split_note": "Split by flight, plot, date and source image. Boxes from one image stay in one split.",
            "use_for": "optional YOLO11n detector only when box labels exist and the licence is clear",
            "limits": [
                "Not usable while the licence is unclear.",
                "This is a public dataset, not the survey data used by the engine.",
                "Detector training is optional and stays disabled in the registry until weights and metrics exist.",
            ],
            "selection_rule": "Skip the dataset entirely when box labels or licence records are missing.",
        },
    ]


def dataset_card(card_id: str) -> Dict[str, Any]:
    for card in dataset_cards():
        if card["id"] == card_id:
            return card
    raise KeyError(f"unknown dataset card: {card_id}")
