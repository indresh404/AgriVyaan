"""Grouped, leak-free train / validation / test split.

Records are split by group identity (flight, plot, date, source image), never
patch by patch. Patches or augmented copies that share a group always land in
the same split. When none of the group fields exist, every record is its own
group (keyed by ``record_id`` / ``image``), which still keeps patches of one
source image together when ``source_image`` is present.
"""
from __future__ import annotations

import hashlib
from collections import OrderedDict
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

GROUP_FIELDS: Tuple[str, ...] = ("flight_id", "plot_id", "date", "source_image", "plant_id", "source")
# Broadest available grouping unit first. Everything that shares the chosen
# unit lands in one split, so patches of one flight / plot / source image never
# leak across train, validation and test.
GROUP_LEVELS: Tuple[Tuple[str, ...], ...] = (
    ("flight_id",),
    ("plot_id", "date"),
    ("source_image",),
    ("plant_id",),
    ("source",),
)
DEFAULT_RATIOS: Dict[str, float] = {"train": 0.70, "val": 0.15, "test": 0.15}
SPLITS: Tuple[str, ...] = ("train", "val", "test")


def _present(record: Mapping[str, Any], name: str) -> Optional[str]:
    val = record.get(name)
    if val is None or str(val).strip() == "":
        return None
    return f"{name}={val}"


def _group_fields_for(records: Sequence[Mapping[str, Any]], extra_fields: Optional[Sequence[str]] = None) -> Tuple[str, ...]:
    if extra_fields:
        return tuple(extra_fields)
    for level in GROUP_LEVELS:
        if any(_present(rec, name) is not None for rec in records for name in level):
            # Use the level's fields that actually occur in the records.
            chosen = tuple(name for name in level if any(_present(rec, name) is not None for rec in records))
            if chosen:
                return chosen
    return ()


def group_id(record: Mapping[str, Any], fields: Optional[Sequence[str]] = None) -> str:
    """Stable group identity for a record using the broadest available grouping fields."""
    parts: List[str] = []
    for name in fields or ():
        val = _present(record, name)
        if val is not None:
            parts.append(val)
    if parts:
        return "|".join(parts)
    # No grouping field: treat the whole record as its own group.
    fallback = None
    for name in ("record_id", "image", "path", "file", "id"):
        fallback = _present(record, name)
        if fallback:
            break
    if fallback:
        return fallback
    return "record=" + hashlib.sha256(repr(sorted(record.items())).encode("utf-8")).hexdigest()[:16]


def _stable_order(gid: str, seed: int) -> str:
    return hashlib.sha256(f"{int(seed)}:{gid}".encode("utf-8")).hexdigest()


def grouped_split(
    records: Sequence[Mapping[str, Any]],
    *,
    seed: int = 42,
    ratios: Optional[Mapping[str, float]] = None,
    group_fields: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Assign whole groups to train/val/test.

    Returns a dict with the split for every record, group sizes, the split
    fractions actually reached and a leakage check. The split is deterministic
    for the same records and seed.
    """
    ratios = dict(ratios or DEFAULT_RATIOS)
    unknown = [k for k in ratios if k not in SPLITS]
    if unknown:
        raise ValueError(f"unknown split names: {unknown}")
    total_ratio = sum(max(0.0, float(ratios.get(k, 0.0))) for k in SPLITS)
    if total_ratio <= 0:
        raise ValueError("split ratios must sum to more than zero")
    ratios = {k: max(0.0, float(ratios.get(k, 0.0))) / total_ratio for k in SPLITS}

    fields_for_groups = _group_fields_for(records, group_fields)

    groups: "OrderedDict[str, List[int]]" = OrderedDict()
    gids: List[str] = []
    for idx, rec in enumerate(records):
        gid = group_id(rec, fields_for_groups)
        gids.append(gid)
        groups.setdefault(gid, []).append(idx)

    ordered = sorted(groups.keys(), key=lambda g: _stable_order(g, seed))
    total = len(records)
    targets = {k: ratios[k] * total for k in SPLITS}
    assigned = {k: 0 for k in SPLITS}
    split_of_group: Dict[str, str] = {}

    # Largest groups first within the seeded order so one big group cannot
    # distort a split late in allocation; ties keep the seeded order.
    ordered_by_size = sorted(ordered, key=lambda g: (-len(groups[g]), _stable_order(g, seed)))
    active = [k for k in SPLITS if ratios[k] > 0]
    for gid in ordered_by_size:
        size = len(groups[gid])
        # Prefer the split furthest below its target; seeded hash breaks ties.
        best = max(
            active,
            key=lambda k: (targets[k] - assigned[k], -SPLITS.index(k), _stable_order(gid + k, seed)),
        )
        split_of_group[gid] = best
        assigned[best] += size

    # Make sure each requested split gets at least one group when possible.
    for k in active:
        if assigned[k] == 0 and len(groups) >= len(active):
            donor = max((s for s in active if s != k and len({g for g, v in split_of_group.items() if v == s}) > 1),
                        key=lambda s: assigned[s], default=None)
            if donor:
                candidates = [g for g, v in split_of_group.items() if v == donor]
                mover = min(candidates, key=lambda g: (len(groups[g]), _stable_order(g, seed)))
                split_of_group[mover] = k
                assigned[donor] -= len(groups[mover])
                assigned[k] += len(groups[mover])

    splits: Dict[str, List[int]] = {k: [] for k in SPLITS}
    per_record: List[Dict[str, Any]] = []
    for idx, rec in enumerate(records):
        gid = gids[idx]
        sp = split_of_group[gid]
        splits[sp].append(idx)
        per_record.append({"index": idx, "group": gid, "split": sp})

    leakage = check_leakage(gids, [split_of_group[g] for g in gids])
    counts = {k: {"records": len(splits[k]), "groups": len({g for g, v in split_of_group.items() if v == k})} for k in SPLITS}
    fractions = {k: round(len(splits[k]) / total, 4) if total else 0.0 for k in SPLITS}
    return {
        "schema": 1,
        "seed": int(seed),
        "ratios_requested": {k: round(ratios[k], 4) for k in SPLITS},
        "group_fields": list(fields_for_groups),
        "record_count": total,
        "group_count": len(groups),
        "groups": {g: {"split": split_of_group[g], "records": len(groups[g])} for g in sorted(groups)},
        "splits": splits,
        "split_fractions": fractions,
        "split_counts": counts,
        "records": per_record,
        "group_leakage": leakage,
        "rule": "Whole groups only: a group (flight/plot/date/source image) appears in exactly one split. Never split randomly by patch.",
        "gap_note": "A small split can end with fewer records than its target when groups are large; the reached fractions are reported as they are.",
    }


def check_leakage(group_ids: Iterable[str], split_ids: Iterable[str]) -> bool:
    """Return True when any group appears in more than one split."""
    seen: Dict[str, str] = {}
    for gid, sp in zip(group_ids, split_ids):
        if gid in seen and seen[gid] != sp:
            return True
        seen[gid] = sp
    return False


def validate_split(payload: Mapping[str, Any], records: Optional[Sequence[Mapping[str, Any]]] = None) -> Dict[str, Any]:
    """Re-check a written split payload for leakage and overlap."""
    splits = payload.get("splits") or {}
    groups = payload.get("groups") or {}
    problems: List[str] = []
    all_indices: List[int] = []
    seen_groups: Dict[str, str] = {}
    for name, idxs in splits.items():
        if not isinstance(idxs, list):
            problems.append(f"split {name} is not a list")
            continue
        all_indices.extend(idxs)
    if len(all_indices) != len(set(all_indices)):
        problems.append("a record index appears in more than one split")
    for gid, meta in groups.items():
        sp = (meta or {}).get("split")
        if gid in seen_groups and seen_groups[gid] != sp:
            problems.append(f"group {gid} appears in two splits")
        seen_groups[gid] = sp
    expected = int(payload.get("record_count") or len(all_indices))
    if records is not None and int(payload.get("record_count") or 0) != len(records):
        problems.append("record_count does not match the record list")
    if len(set(all_indices)) != expected:
        problems.append(f"split covers {len(set(all_indices))} records but record_count is {expected}")
    return {"ok": not problems, "problems": problems, "leakage": bool(payload.get("group_leakage")) or bool(problems)}
