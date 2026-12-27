from __future__ import annotations

import json
import shutil

import numpy as np
import pytest

from conftest import ENGINE, write_json
from engine.ml import cli as ml_cli
from engine.ml import datasets as datasets_mod
from engine.ml import evaluate as eval_mod
from engine.ml import registry as registry_mod
from engine.ml import split as split_mod
from engine.ml import train as train_mod


# ---------------------------------------------------------------------------
# dataset cards
# ---------------------------------------------------------------------------
def test_dataset_cards_are_static_and_flagged():
    cards = datasets_mod.dataset_cards()
    assert len(cards) >= 4
    ids = {c["id"] for c in cards}
    assert {"uav_potato_alternaria", "hf_project_agml_potato_leaf_blight", "plantvillage", "wageningen_2026"} <= ids
    for card in cards:
        assert card["classes"]
        assert "licence" in card
        assert "TO VERIFY" in card["licence"]
        assert card.get("downloaded") in (False, None)
        assert card.get("origin") in ("documented", "prepared", None)
        text = json.dumps(card).lower()
        assert "accuracy" not in text or "no accuracy" in text or "not validated" in text
        assert "survey" in text  # every card says the data is not this survey
    # Dataset cards query does not create downloaded files in models/onnx.
    onnx_dir = ENGINE / "models" / "onnx"
    assert list(onnx_dir.glob("*.onnx")) == []


def test_build_cards_cli_writes_json(tmp_path):
    out = tmp_path / "cards.json"
    assert ml_cli.main(["build-cards", "--out", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["schema"] == 1 and len(data["cards"]) >= 4


# ---------------------------------------------------------------------------
# grouped split
# ---------------------------------------------------------------------------
def _flight_records():
    records = []
    for flight in range(8):
        for plot in range(3):
            for patch in range(4):
                records.append({
                    "record_id": f"f{flight}_p{plot}_c{patch}",
                    "flight_id": f"flight_{flight}",
                    "plot_id": f"plot_{flight % 2}",
                    "date": "2022-06-15",
                    "source_image": f"img_{flight}_{plot}.jpg",
                    "patch_x": patch * 100,
                    "label": "late_blight" if patch % 2 else "healthy",
                })
    return records


def test_grouped_split_keeps_whole_flights_and_is_deterministic():
    records = _flight_records()
    first = split_mod.grouped_split(records, seed=42)
    second = split_mod.grouped_split(records, seed=42)
    assert first == second
    assert first["group_fields"] == ["flight_id"]
    assert first["group_leakage"] is False
    assert split_mod.check_leakage(
        [records[i]["flight_id"] for i in range(len(records))],
        [r["split"] for r in first["records"]],
    ) is False
    check = split_mod.validate_split(first, records)
    assert check["ok"] is True and check["problems"] == []
    # Every flight lands in exactly one split and all its patches follow it.
    where = {}
    for idx, rec in enumerate(records):
        sp = first["records"][idx]["split"]
        fid = rec["flight_id"]
        if fid in where:
            assert where[fid] == sp
        where[fid] = sp
    assert set(where.values()) <= {"train", "val", "test"}
    assert len(set(where.values())) == 3
    # No record index appears twice across the splits.
    all_idx = [i for name in ("train", "val", "test") for i in first["splits"][name]]
    assert sorted(all_idx) == list(range(len(records)))
    counts = first["split_counts"]
    assert sum(counts[k]["records"] for k in ("train", "val", "test")) == len(records)
    assert counts["train"]["records"] > counts["test"]["records"]


def test_grouped_split_falls_back_to_plot_date_then_source_image_then_plant_then_source():
    plot_records = [
        {"record_id": f"r{i}", "plot_id": f"plot_{i % 4}", "date": f"2022-06-{10 + (i // 4)}"} for i in range(24)
    ]
    res = split_mod.grouped_split(plot_records, seed=7)
    assert res["group_fields"] == ["plot_id", "date"]
    assert res["group_leakage"] is False
    # Each (plot, date) pair stays together.
    for i, rec in enumerate(plot_records):
        gid = f"plot_id={rec['plot_id']}|date={rec['date']}"
        assert res["records"][i]["group"] == gid
    split_of = {r["group"]: r["split"] for r in res["records"]}
    assert len(set(split_of.values())) == 3

    image_records = [{"record_id": f"r{i}", "source_image": f"img_{i % 5}.png", "patch": i} for i in range(25)]
    res2 = split_mod.grouped_split(image_records, seed=3)
    assert res2["group_fields"] == ["source_image"]
    for i, rec in enumerate(image_records):
        assert res2["records"][i]["group"] == f"source_image={rec['source_image']}"
    for name in ("train", "val", "test"):
        imgs = {image_records[i]["source_image"] for i in res2["splits"][name]}
        for other in ("train", "val", "test"):
            if other != name:
                assert not (imgs & {image_records[i]["source_image"] for i in res2["splits"][other]})

    plant_records = [{"record_id": f"r{i}", "plant_id": f"plant_{i % 4}"} for i in range(20)]
    assert split_mod.grouped_split(plant_records, seed=1)["group_fields"] == ["plant_id"]
    source_records = [{"record_id": f"r{i}", "source": f"src_{i % 4}"} for i in range(20)]
    assert split_mod.grouped_split(source_records, seed=1)["group_fields"] == ["source"]
    # Explicit group fields override the automatic choice.
    forced = split_mod.grouped_split(_flight_records(), seed=42, group_fields=["flight_id", "source_image"])
    assert forced["group_fields"] == ["flight_id", "source_image"]
    assert forced["group_leakage"] is False


def test_split_cli_writes_split_and_records_copy(tmp_path):
    records = _flight_records()
    rec_path = tmp_path / "records.json"
    write_json(rec_path, {"records": records})
    out = tmp_path / "split.json"
    rec_out = tmp_path / "records_split.json"
    rc = ml_cli.main(["split", "--records", str(rec_path), "--out", str(out),
                      "--records-out", str(rec_out), "--seed", "42"])
    assert rc == 0
    split_doc = json.loads(out.read_text(encoding="utf-8"))
    assert split_doc["check"]["ok"] is True
    assert split_doc["group_leakage"] is False
    enriched = json.loads(rec_out.read_text(encoding="utf-8"))
    assert enriched["split_file"] == str(out)
    assert len(enriched["records"]) == len(records)
    for idx, rec in enumerate(enriched["records"]):
        assert rec["split"] == split_doc["records"][idx]["split"]
        assert rec["flight_id"] == records[idx]["flight_id"]


# ---------------------------------------------------------------------------
# metrics helpers
# ---------------------------------------------------------------------------
def test_classification_metrics_known_confusion():
    classes = ["healthy", "late_blight"]
    # Two healthy: one predicted healthy, one predicted late_blight; two late_blight both correct.
    probs = np.array([
        [0.9, 0.1],
        [0.2, 0.8],
        [0.1, 0.9],
        [0.05, 0.95],
    ])
    y_true = ["healthy", "healthy", "late_blight", "late_blight"]
    m = eval_mod.classification_metrics(y_true, probs, classes)
    assert m["confusion_matrix"] == [[1, 1], [0, 2]]
    healthy = next(p for p in m["per_class"] if p["class"] == "healthy")
    assert healthy["precision"] == pytest.approx(1.0)
    assert healthy["recall"] == pytest.approx(0.5)
    assert healthy["f1"] == pytest.approx(2 * 1.0 * 0.5 / 1.5, abs=1e-4)
    assert healthy["support"] == 2
    blight = next(p for p in m["per_class"] if p["class"] == "late_blight")
    assert blight["precision"] == pytest.approx(2 / 3, abs=1e-4)
    assert blight["recall"] == pytest.approx(1.0)
    assert blight["f1"] == pytest.approx(0.8, abs=1e-4)
    assert m["overall_agreement"] == pytest.approx(0.75)
    assert m["macro_f1"] == pytest.approx((healthy["f1"] + blight["f1"]) / 2, abs=1e-3)

    perfect = eval_mod.classification_metrics(y_true, np.array([[0.95, 0.05], [0.9, 0.1], [0.1, 0.9], [0.05, 0.95]]), classes)
    assert perfect["macro_f1"] == 1.0


def test_pr_curve_average_precision_and_softmax():
    y = [0, 0, 1, 1]
    scores = [0.1, 0.4, 0.35, 0.8]
    ap = eval_mod.average_precision(y, scores)
    # Order: 1 (0.8), 0 (0.4), 1 (0.35), 0 (0.1) -> precision at recall 0.5 = 1,
    # at recall 1.0 = 2/3, so AP = 0.5*1 + 0.5*(2/3) = 0.8333.
    assert ap == pytest.approx(0.5 + 0.5 * 2 / 3, abs=1e-6)
    curve = eval_mod.pr_curve(y, scores)
    assert len(curve) == 21
    by_thr = {p["threshold"]: p for p in curve}
    assert by_thr[0.5]["tp"] == 1 and by_thr[0.5]["fp"] == 0 and by_thr[0.5]["precision"] == 1.0
    assert by_thr[0.3]["tp"] == 2 and by_thr[0.3]["fp"] == 1
    assert by_thr[0.2]["tp"] == 2 and by_thr[0.2]["fp"] == 1
    probs = eval_mod.softmax([[1.0, 1.0], [2.0, 0.0]])
    assert probs[0] == pytest.approx([0.5, 0.5])
    assert probs.sum(axis=1) == pytest.approx([1.0, 1.0])
    hot = eval_mod.softmax([[2.0, 0.0]], temperature=0.5)
    assert hot[0, 0] > probs[1, 0]


def test_temperature_scaling_improves_overconfident_nll():
    logits = np.array([[4.0, 0.0], [0.0, 4.0], [3.0, 0.0], [0.0, 3.0]])
    y = np.array([1, 0, 1, 0])  # all wrong when taken at face value
    fit = eval_mod.fit_temperature(logits, y)
    assert fit["temperature"] > 1.0
    assert fit["nll_after"] <= fit["nll_before"]
    # Already well calibrated underconfident logits can keep or lower the temperature.
    confident = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 0.0], [0.0, 1.0]])
    fit2 = eval_mod.fit_temperature(confident, np.array([0, 1, 0, 1]))
    assert fit2["nll_after"] <= fit2["nll_before"]


def test_calibration_bins_and_brier():
    y = [0, 0, 1, 1]
    p = [0.1, 0.2, 0.8, 0.9]
    cal = eval_mod.calibration_bins(y, p, n_bins=5)
    assert cal["record_count"] == 4
    assert sum(b["count"] for b in cal["bins"]) == 4
    # Bins [0.0-0.2) holds 0.1; [0.2-0.4) holds 0.2; [0.8-1.0] holds 0.8 and 0.9.
    non_empty = [b for b in cal["bins"] if b["count"]]
    assert len(non_empty) == 3
    assert non_empty[0]["mean_probability"] == pytest.approx(0.1)
    assert non_empty[0]["observed_rate"] == pytest.approx(0.0)
    assert non_empty[-1]["count"] == 2 and non_empty[-1]["observed_rate"] == pytest.approx(1.0)
    assert 0.0 <= cal["expected_calibration_error"] <= 1.0
    assert cal["brier_score"] == pytest.approx(np.mean([(0.1 - 0) ** 2, (0.2 - 0) ** 2, (0.8 - 1) ** 2, (0.9 - 1) ** 2]), abs=1e-4)
    # Perfect, confident predictions have zero calibration error.
    perfect = eval_mod.calibration_bins([0, 0, 1, 1], [0.001, 0.001, 0.999, 0.999])
    assert perfect["expected_calibration_error"] < 0.02


def test_metrics_document_shape_and_disclaimers():
    classes = ["healthy", "late_blight"]
    logits = [[2.0, 0.1], [0.2, 1.8], [0.1, 2.2], [1.9, 0.2]]
    y_true = ["healthy", "late_blight", "late_blight", "healthy"]
    probs = eval_mod.softmax(logits, 1.0)
    doc = eval_mod.build_metrics_document(
        model="mobilenetv3_small_100", task="classification", classes=classes, y_true=y_true,
        probs=probs, logits=logits, domain="held_out_test_split", temperature=1.0, trained=True,
        cross_domain=eval_mod.compare_domains({"macro_f1": 0.9}, {"macro_f1": 0.6}),
    )
    assert doc["trained"] is True
    assert doc["overall_agreement"] == 1.0
    assert len(doc["per_class"]) == 2
    assert len(doc["confusion_matrix"]) == 2
    assert set(doc["pr_curves"].keys()) == set(classes)
    assert "expected_calibration_error" in doc["calibration"]
    assert doc["average_precision_positive"] == 1.0
    assert doc["onnx_cpu_latency"]["status"] == "not_measured"
    assert doc["cross_domain"]["delta_macro_f1"] == pytest.approx(-0.3)
    assert "No accuracy is claimed for this survey" in doc["language"]["claims"]
    # A metrics file without training never has trained=true by default.
    untrained = eval_mod.build_metrics_document(model="m", task="classification", classes=classes,
                                                y_true=y_true, probs=probs, trained=False)
    assert untrained["trained"] is False
    assert eval_mod.compare_domains({"macro_f1": 0.0}, {"macro_f1": 0.5})["drop_ratio"] is None


def test_evaluate_cli_on_saved_logits(tmp_path):
    preds = {
        "classes": ["healthy", "late_blight"],
        "records": [
            {"logits": [2.5, 0.1], "label": "healthy"},
            {"logits": [2.2, 0.2], "label": "healthy"},
            {"logits": [0.1, 2.0], "label": "late_blight"},
            {"logits": [0.2, 2.4], "label": "late_blight"},
            {"logits": [1.5, 1.0], "label": "late_blight"},
            {"logits": [0.9, 1.2], "label": "healthy"},
        ],
    }
    rec_path = tmp_path / "predictions.json"
    write_json(rec_path, preds)
    out = tmp_path / "metrics.json"
    rc = ml_cli.main(["evaluate", "--predictions", str(rec_path), "--out", str(out),
                      "--name", "candidate_unit", "--cards", "hf_project_agml_potato_leaf_blight"])
    assert rc == 0
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["trained"] is False  # evaluating saved logits never publishes a model
    assert doc["model"] == "candidate_unit"
    assert doc["record_count"] == 6
    assert doc["dataset_cards"] == ["hf_project_agml_potato_leaf_blight"]
    assert len(doc["per_class"]) == 2
    assert 0.0 <= doc["macro_f1"] <= 1.0
    assert "expected_calibration_error" in doc["calibration"]
    assert doc["temperature_scaling"]["temperature"] > 0
    assert "No accuracy is claimed for this survey" in doc["language"]["claims"]

    # A broken predictions file is refused politely.
    bad = tmp_path / "bad.json"
    write_json(bad, {"records": [{"label": "healthy"}]})
    assert ml_cli.main(["evaluate", "--predictions", str(bad)]) == 2


# ---------------------------------------------------------------------------
# registry gate and guarded training
# ---------------------------------------------------------------------------
def test_registry_publish_requires_weights_and_trained_metrics(tmp_path, cfg_factory):
    models_dir = tmp_path / "models"
    (models_dir / "onnx").mkdir(parents=True)
    shutil.copy2(ENGINE / "models" / "registry.json", models_dir / "registry.json")
    cfg = cfg_factory({"paths": {"models": str(models_dir)}}, soil=False)
    # Initially every model is disabled.
    statuses = {m["name"]: m for m in registry_mod.summary(cfg)}
    assert all(m["enabled"] is False for m in statuses.values())
    assert "weights file not found" in statuses["leaf_classifier"]["reason"]

    weights = tmp_path / "leaf.onnx"
    metrics = tmp_path / "leaf_metrics.json"
    # Missing both files -> refused.
    with pytest.raises(ValueError):
        registry_mod.publish_model(cfg, "leaf_classifier", weights_path=weights, metrics_path=metrics)
    weights.write_bytes(b"onnx bytes for a gate test")
    write_json(metrics, {"trained": False, "macro_f1": 0.9})
    with pytest.raises(ValueError) as err:
        registry_mod.publish_model(cfg, "leaf_classifier", weights_path=weights, metrics_path=metrics)
    assert "trained=true" in str(err.value)
    reg = json.loads((models_dir / "registry.json").read_text(encoding="utf-8"))
    entry = next(m for m in reg["models"] if m["name"] == "leaf_classifier")
    assert entry["enabled"] is False and entry["trained"] is False

    # Real weights + metrics marked trained=true -> published and enabled.
    write_json(metrics, {"trained": True, "macro_f1": 0.9, "version": "0.1.0-test"})
    pub = registry_mod.publish_model(cfg, "leaf_classifier", weights_path=weights, metrics_path=metrics)
    assert pub["enabled"] is True
    assert pub["version"] == "0.1.0-test"
    reg = json.loads((models_dir / "registry.json").read_text(encoding="utf-8"))
    entry = next(m for m in reg["models"] if m["name"] == "leaf_classifier")
    assert entry["enabled"] is True and entry["trained"] is True and entry["weights_sha256"]
    assert entry["path"] == str(weights.resolve())
    # Other models stay disabled.
    statuses = {m["name"]: m for m in registry_mod.summary(cfg)}
    assert statuses["leaf_classifier"]["enabled"] is True
    assert statuses["aerial_patch_classifier"]["enabled"] is False
    assert statuses["yolo_blight"]["enabled"] is False

    # Removing the weights file disables the model again on refresh.
    weights.unlink()
    refreshed = registry_mod.refresh(cfg)
    state = next(m for m in refreshed["models"] if m["name"] == "leaf_classifier")
    assert state["enabled"] is False and state["trained"] is True
    assert "weights file not found" in state["disabled_reason"]
    # Unknown model name is refused.
    with pytest.raises(KeyError):
        registry_mod.publish_model(cfg, "no_such_model", weights_path=weights, metrics_path=metrics)


def test_training_is_guarded_when_packages_missing(tmp_path, monkeypatch):
    rec_path = tmp_path / "records.json"
    write_json(rec_path, {"records": []})
    out = tmp_path / "would_be.onnx"
    metrics = tmp_path / "would_be.json"
    # Force the guard path so the test does not depend on installed packages.
    monkeypatch.setattr(train_mod, "missing_training_packages", lambda: ["torch", "torchvision", "timm"])
    rc = ml_cli.main(["fit", "--records", str(rec_path), "--name", "leaf_classifier",
                      "--model", "mobilenetv3_small_100", "--classes", "healthy,late_blight",
                      "--weights-out", str(out), "--metrics-out", str(metrics)])
    assert rc == 2
    assert not out.exists() and not metrics.exists()
    # The real environment check returns a list of package names.
    missing = train_mod.missing_training_packages()
    assert isinstance(missing, list)
    assert "engine" not in " ".join(missing).lower()
