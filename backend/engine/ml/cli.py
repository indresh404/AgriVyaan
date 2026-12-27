"""Command line for the optional ML work: ``python -m engine.cli train <command>``.

Commands:
  build-cards  write dataset cards (no download)
  split        grouped train/val/test split from a records JSON file
  fit          guarded training (needs torch, torchvision, timm)
  evaluate     compute metrics from saved held-out logits
  registry     show or refresh the model registry
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from engine.config import load_config
from engine.core.util import ensure_dir, now_iso, parse_iso, read_json, write_json

from . import datasets as datasets_mod
from . import evaluate as eval_mod
from . import registry as registry_mod
from . import split as split_mod
from . import train as train_mod


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_build_cards(args) -> int:
    cfg = load_config()
    cards = datasets_mod.dataset_cards()
    out_default = cfg.outputs_dir / "ml" / "dataset_cards.json"
    if args.out:
        out = Path(args.out)
        write_json(out, {"schema": 1, "created_at": now_iso(), "cards": cards})
    else:
        out = out_default
        write_json(out, {"schema": 1, "created_at": now_iso(), "cards": cards})
    if args.json:
        _print_json({"out": str(out), "cards": cards})
    else:
        print(f"dataset cards: {len(cards)} written to {out}")
        for c in cards:
            print(f"  {c['id']}: {c['name']} · classes {', '.join(c['classes'])} · licence {c['licence']}")
        print("no data was downloaded; check every licence marked TO VERIFY before downloading.")
    return 0


def cmd_split(args) -> int:
    cfg = load_config()
    payload = read_json(args.records, None)
    records = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(records, list) or not records:
        print(f"records file is empty or unreadable: {args.records}")
        return 2
    ratios = None
    if args.ratios:
        parts = [float(x) for x in args.ratios.split(",")]
        if len(parts) != 3:
            print("--ratios needs three comma-separated values: train,val,test")
            return 2
        ratios = {"train": parts[0], "val": parts[1], "test": parts[2]}
    else:
        ratios = cfg.section("ml").get("split")
    result = split_mod.grouped_split(records, seed=int(args.seed if args.seed is not None else cfg.get("ml.seed", 42)),
                                     ratios=ratios, group_fields=args.group_fields.split(",") if args.group_fields else None)
    check = split_mod.validate_split(result, records)
    result["check"] = check
    out = Path(args.out) if args.out else (cfg.outputs_dir / "ml" / "split.json")
    write_json(out, result)
    # Optional records copy with the split column filled, ready for fit.
    if args.records_out:
        enriched = []
        for i, rec in enumerate(records):
            row = dict(rec)
            row["split"] = result["records"][i]["split"]
            enriched.append(row)
        # Keep the plain list shape that fit_model reads.
        write_json(Path(args.records_out), {"schema": 1, "split_file": str(out), "records": enriched})
    if args.json:
        _print_json({"out": str(out), "split_counts": result["split_counts"], "split_fractions": result["split_fractions"],
                     "group_count": result["group_count"], "group_leakage": result["group_leakage"], "check": check})
    else:
        print(f"grouped split: {result['group_count']} group(s) over {result['record_count']} record(s); "
              f"groups={result['group_fields']}")
        for k, v in result["split_counts"].items():
            print(f"  {k:<5} {v['records']} record(s) in {v['groups']} group(s) ({result['split_fractions'][k] * 100:.1f}%)")
        print(f"group leakage: {result['group_leakage']}; check ok: {check['ok']}")
        if args.records_out:
            print(f"records with split column: {args.records_out}")
        print(f"written: {out}")
    return 0 if check["ok"] and not result["group_leakage"] else 2


def cmd_fit(args) -> int:
    cfg = load_config()
    missing = train_mod.missing_training_packages()
    if missing:
        print("training is guarded: missing optional packages: " + ", ".join(missing))
        print("nothing was trained and no weights or metrics were written.")
        print("Install torch, torchvision and timm in the engine environment to use this command.")
        return 2
    name = args.name
    weights = Path(args.weights_out) if args.weights_out else (cfg.models_dir / "onnx" / f"{name}.onnx")
    metrics = Path(args.metrics_out) if args.metrics_out else (cfg.ml_metrics_dir / f"{name}.json")
    try:
        doc = train_mod.fit_model(
            cfg, records_path=Path(args.records), classes=[c.strip() for c in args.classes.split(",") if c.strip()],
            task=args.task, model_name=args.model, weights_out=weights, metrics_out=metrics,
            root_dir=Path(args.root) if args.root else None, pretrained=not args.no_pretrained,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"training failed: {type(exc).__name__}: {exc}")
        return 2
    pub = None
    if args.publish:
        try:
            pub = registry_mod.publish_model(cfg, name, weights_path=Path(doc["onnx_path"]), metrics_path=metrics,
                                             version=args.version)
        except Exception as exc:  # noqa: BLE001
            print(f"metrics written but registry publish refused: {type(exc).__name__}: {exc}")
    summary = {k: doc.get(k) for k in ("model", "task", "classes", "record_count", "overall_agreement", "macro_f1",
                                       "average_precision_positive", "temperature_scaling", "onnx_cpu_latency",
                                       "weights_path", "onnx_path", "metrics_path")}
    summary["published"] = pub
    if args.json:
        _print_json(summary)
    else:
        print(f"trained {name}: held-out records {doc.get('record_count')}, macro F1 {doc.get('macro_f1')}, "
              f"overall agreement {doc.get('overall_agreement')}")
        print(f"metrics: {metrics}")
        print(f"onnx: {doc.get('onnx_path')}")
        print("Scores are on the held-out dataset records only; no accuracy is claimed for this survey.")
        if pub:
            print(f"registry: {name} enabled={pub.get('enabled')}")
        else:
            print("registry not changed (pass --publish after checking the metrics).")
    return 0


def _load_predictions(path: Path) -> Dict[str, Any]:
    data = read_json(path, None)
    if isinstance(data, list):
        records = data
        classes = None
    elif isinstance(data, dict):
        records = data.get("records") or data.get("predictions")
        classes = data.get("classes")
    else:
        raise ValueError("predictions file must be a JSON list or object")
    if not isinstance(records, list) or not records:
        raise ValueError("no held-out predictions found")
    logits = []
    labels = []
    names: List[str] = []
    for i, rec in enumerate(records):
        row = rec.get("logits")
        label = rec.get("label") if "label" in rec else rec.get("class")
        if row is None or label is None:
            raise ValueError(f"record {i} needs 'logits' and 'label'")
        if not isinstance(row, (list, tuple)):
            raise ValueError(f"record {i} logits must be a list")
        logits.append([float(v) for v in row])
        labels.append(label)
    if classes is None:
        classes = [f"class_{i}" for i in range(len(logits[0]))]
    if isinstance(data, dict) and data.get("classes"):
        names = [str(c) for c in data["classes"]]
    return {"logits": logits, "labels": labels, "classes": [str(c) for c in classes]}


def cmd_evaluate(args) -> int:
    cfg = load_config()
    try:
        payload = _load_predictions(Path(args.predictions))
    except Exception as exc:  # noqa: BLE001
        print(f"cannot evaluate: {type(exc).__name__}: {exc}")
        return 2
    logits = payload["logits"]
    classes = payload["classes"]
    y_idx = [classes.index(str(l)) for l in payload["labels"]]
    temperature = args.temperature
    temp_doc = None
    if temperature is None:
        temp_doc = eval_mod.fit_temperature(logits, y_idx)
        temperature = float(temp_doc["temperature"])
    probs = eval_mod.softmax(logits, temperature)
    latency = None
    if args.onnx:
        in_size = int(args.input_size)
        latency = eval_mod.onnx_latency_ms(args.onnx, (1, 3, in_size, in_size))
    doc = eval_mod.build_metrics_document(
        model=args.name, task=args.task, classes=classes, y_true=[str(l) for l in payload["labels"]],
        probs=probs, logits=logits, domain=args.domain, temperature=temperature, latency=latency,
        cross_domain=read_json(args.cross_domain_file, None) if args.cross_domain_file else None,
        dataset_cards=args.cards.split(",") if args.cards else None,
        trained=False,  # evaluation of saved predictions does not publish a model
    )
    doc["created_at"] = now_iso()
    doc["temperature_scaling"] = temp_doc or doc.get("temperature_scaling")
    doc["trained"] = False
    doc["note"] = ("Scores describe the held-out records supplied to evaluate. This file does not publish a model; "
                   "use fit --publish for a trained model with weights on disk.")
    out = None
    if args.out:
        out = Path(args.out)
        write_json(out, doc)
    if args.json:
        _print_json({k: doc.get(k) for k in ("model", "task", "classes", "record_count", "overall_agreement", "macro_f1",
                                             "per_class", "calibration", "temperature_scaling", "onnx_cpu_latency")}
                    | {"out": str(out) if out else None})
    else:
        print(f"evaluated {doc['record_count']} held-out record(s) for {args.name} — not a survey score")
        for pc in doc["per_class"]:
            print(f"  {pc['class']:<20} precision {pc['precision']:.3f} recall {pc['recall']:.3f} f1 {pc['f1']:.3f} support {pc['support']}")
        print(f"  macro F1 {doc['macro_f1']:.4f}; overall agreement {doc['overall_agreement']:.4f}; "
              f"calibration ECE {doc['calibration']['expected_calibration_error']:.4f}; temperature {temperature:.3f}")
        if latency:
            print(f"  ONNX CPU latency: {latency}")
        if out:
            print(f"written: {out}")
    return 0


def cmd_registry(args) -> int:
    cfg = load_config()
    if args.refresh:
        res = registry_mod.refresh(cfg)
        if args.json:
            _print_json(res)
        else:
            print(f"registry refreshed: {res['registry']}")
            for m in res["models"]:
                print(f"  {m['name']:<24} {'enabled' if m['enabled'] else 'disabled'} trained={m['trained']}"
                      + (f" ({m['disabled_reason']})" if m.get("disabled_reason") else ""))
        return 0
    models = registry_mod.summary(cfg)
    if args.json:
        _print_json(models)
    else:
        for m in models:
            print(f"{m['name']:<24} {'enabled' if m['enabled'] else 'disabled'}  weights={m['weights_exists']} "
                  f"metrics={m['metrics_exists']}  ({m['reason']})  v{m['version']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m engine.cli train", description="Optional model cards, grouped split, guarded fit, evaluation and registry.")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("build-cards", help="write dataset cards (no download)")
    p.add_argument("--out", default=None)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_build_cards)

    p = sub.add_parser("split", help="grouped train/val/test split by flight/plot/date/source image")
    p.add_argument("--records", required=True, help="JSON list of records (or object with records)")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--ratios", default=None, help="train,val,test (default from config.yaml ml.split)")
    p.add_argument("--group-fields", default=None, help="comma-separated fields to force as the group; default picks the broadest available: flight_id, else plot_id+date, else source_image")
    p.add_argument("--out", default=None)
    p.add_argument("--records-out", default=None, help="write a records copy with a split column for fit")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_split)

    p = sub.add_parser("fit", help="guarded training, calibration and ONNX export (needs torch/torchvision/timm)")
    p.add_argument("--records", required=True, help="records JSON with path, label and grouped split")
    p.add_argument("--root", default=None, help="folder that relative record paths are resolved against")
    p.add_argument("--name", required=True, choices=["leaf_classifier", "aerial_patch_classifier", "yolo_blight"])
    p.add_argument("--task", default="classification")
    p.add_argument("--model", required=True, help="mobilenetv3_small_100, efficientnet_b0, convnext_tiny or hf:<repo>")
    p.add_argument("--classes", required=True, help="comma-separated class names in model order")
    p.add_argument("--weights-out", default=None, help="ONNX path (default models/onnx/<name>.onnx)")
    p.add_argument("--metrics-out", default=None, help="metrics JSON path (default ../ml/metrics/<name>.json)")
    p.add_argument("--version", default=None)
    p.add_argument("--no-pretrained", action="store_true")
    p.add_argument("--publish", action="store_true", help="update models/registry.json after metrics are written")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_fit)

    p = sub.add_parser("evaluate", help="compute metrics from saved held-out logits (pure, no training)")
    p.add_argument("--predictions", required=True, help="JSON list of {logits, label} or object with logits/labels/classes")
    p.add_argument("--name", default="candidate")
    p.add_argument("--task", default="classification")
    p.add_argument("--domain", default="held_out")
    p.add_argument("--temperature", type=float, default=None, help="fixed temperature (default: fit on the supplied records)")
    p.add_argument("--onnx", default=None, help="exported ONNX file for CPU latency")
    p.add_argument("--input-size", type=int, default=224)
    p.add_argument("--cards", default=None, help="comma-separated dataset card ids used")
    p.add_argument("--cross-domain-file", default=None, help="JSON file with a cross-domain comparison")
    p.add_argument("--out", default=None, help="write the metrics document here")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_evaluate)

    p = sub.add_parser("registry", help="show model registry status or refresh enabled flags from files on disk")
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_registry)
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:
        print("stopped.")
        return 130
