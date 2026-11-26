"""Expanded Al-Cu and cross-alloy validation on the Mendeley micrographs.

This harness widens the curated 14+14-image check in
``validation/validate_dataset.py`` to every locally available image in the
accepted alloy systems that has a high-confidence scale bar of at least 50 px.
It deliberately lives in its own output directory so that it never writes to
the shared ``validation/baseline.csv`` / ``validation/sensitivity.csv``.

Run from the repository root::

    python validation/anchor_expansion/run_expanded_validation.py

Optional flags: ``--workers N`` (default 4) and ``--limit N`` for a smoke run.

The script is compatible with the quality-flag contract: it passes
``scale_bar_px``, ``scale_bar_confidence`` and ``bar_masked`` to
``analyze_image`` only when the installed analysis core accepts those settings,
and records ``quality_flags`` / ``calibration_uncertainty_pct`` /
``quality_detail`` from the result when they are present. Each baseline is
analysed first with ``baseline_saturation=None``; the shared derivation helper
then supplies an explicit label for every variant in the rerun. The recorded
unstable variants must each have a matching row in ``FINDINGS.md``.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import inspect
import json
import math
import re
import statistics
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
VALIDATION_ROOT = ROOT / "validation"
OUTPUT_ROOT = VALIDATION_ROOT / "anchor_expansion"
OVERLAY_ROOT = VALIDATION_ROOT / "review" / "overlays"
DATA_ROOT = ROOT / "data"

sys.path.insert(0, str(ROOT))

from dendrite import analysis  # noqa: E402
from dendrite.analysis import derive_baseline_saturation  # noqa: E402
from validation.propagation_gates import (  # noqa: E402
    KNOWN_SATURATED_ANCHOR,
    build_propagation_summary,
    check_findings_gate,
    check_known_saturated_derivation,
)

METADATA_CSV = DATA_ROOT / "metadata.csv"
CALIBRATION_CSV = DATA_ROOT / "calibration.csv"
DATASET_DOI = "10.17632/nyb6mycvfd.1"

CROSS_ALLOY_SYSTEMS = ("Bi-Cd", "Cu-Ni", "Cu-Sn", "Al-Si", "Al-Si-Na")
ANCHOR_SYSTEM = "Al-Cu"
MAX_PER_ID_FOLDER = 3
MIN_BAR_PX = 50
KNOWN_SATURATED = set(KNOWN_SATURATED_ANCHOR)

BASELINE = ("baseline", {})
ANCHOR_VARIANTS = [
    ("bar_visible", {}),
    ("threshold_-0.05", {"threshold_offset": -0.05}),
    ("threshold_+0.05", {"threshold_offset": 0.05}),
    ("background_gaussian", {"background_method": "gaussian"}),
    ("background_radius_15", {"background_radius_px": 15.0}),
    ("background_radius_60", {"background_radius_px": 60.0}),
]
CROSS_VARIANTS = [
    ("bar_visible", {}),
    ("threshold_-0.05", {"threshold_offset": -0.05}),
    ("threshold_+0.05", {"threshold_offset": 0.05}),
]

SUMMARY_KEYS = {
    "branch_width_median_um": ("branch_width", "median_um"),
    "matrix_gap_median_um": ("matrix_gap_width", "median_um"),
    "nearest_core_spacing_median_um": ("nearest_core_spacing", "median_um"),
    "voronoi_core_spacing_median_um": ("voronoi_core_spacing", "median_um"),
}
METRIC_FIELDS = [
    "dendrite_area_fraction",
    "dendrite_area_um2",
    "feature_count",
    "total_skeleton_length_px",
    "branch_length_density_per_um",
    "branch_width_median_um",
    "matrix_gap_median_um",
    "nearest_core_spacing_median_um",
    "voronoi_core_spacing_median_um",
    "density_pdas_um",
]
SUMMARY_FIELDS = (
    "dendrite_area_fraction",
    "feature_count",
    "branch_width_median_um",
    "matrix_gap_median_um",
    "density_pdas_um",
)
SENSITIVITY_FIELDS = (
    "dendrite_area_fraction",
    "feature_count",
    "branch_width_median_um",
    "density_pdas_um",
)
# Metrics that must not be summarised on merged/saturated fields.
GATED_FIELDS = {
    "branch_width_median_um",
    "matrix_gap_median_um",
    "nearest_core_spacing_median_um",
    "voronoi_core_spacing_median_um",
    "density_pdas_um",
}


def natural_key(text: str) -> list[Any]:
    return [
        int(part) if part.isdigit() else part
        for part in re.split(r"(\d+)", text)
    ]


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_anchor_core() -> set[str]:
    """Reuse the curated selection so the core rows stay comparable."""
    path = VALIDATION_ROOT / "validate_dataset.py"
    spec = importlib.util.spec_from_file_location("_base_validation", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return set(module.POSITIVES) | set(module.NEGATIVES)


def choose_polarity(microscopy: str) -> str:
    lowered = microscopy.lower()
    return "dark" if "sem" in lowered or "tem" in lowered else "bright"


def mask_scale_bar(gray: np.ndarray, row: dict[str, str]) -> np.ndarray:
    """Replace the overlaid scale bar using nearby tissue intensity.

    Mirrors ``validation.validate_dataset.mask_scale_bar``; duplicated here so
    this harness remains self-contained and cannot edit the shared scripts.
    """
    prepared = gray.copy()
    x0, x1 = int(row["bar_x0"]), int(row["bar_x1"])
    y0, y1 = int(row["bar_y0"]), int(row["bar_y1"])
    pad = max(4, y1 - y0 + 1)
    above = gray[max(0, y0 - pad) : y0, x0:x1]
    below = gray[y1 + 1 : min(gray.shape[0], y1 + 1 + pad), x0:x1]
    samples = [part.ravel() for part in (above, below) if part.size]
    stack = np.concatenate(samples) if samples else np.array([])
    fill = float(np.median(stack)) if stack.size else float(np.median(gray))
    prepared[y0 : y1 + 1, x0:x1] = fill
    return prepared


def build_selection() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    metadata = {int(row["micrograph_id"]): row for row in load_csv(METADATA_CSV)}
    calibration = load_csv(CALIBRATION_CSV)
    anchor_core = load_anchor_core()

    records: list[dict[str, Any]] = []
    for row in calibration:
        mid = int(row["micrograph_id"])
        meta = metadata.get(mid, {})
        system = meta.get("alloy_system", "")
        if system != ANCHOR_SYSTEM and system not in CROSS_ALLOY_SYSTEMS:
            continue

        image = row["image"]
        folder, _ = image.split("/", 1)
        description = meta.get("description", "")
        bar_px = float(row["bar_px"]) if row["bar_px"] else 0.0
        reason = "selected"
        if row["confidence"] != "high":
            reason = "excluded_low_confidence"
        elif bar_px < MIN_BAR_PX:
            reason = "excluded_short_bar"
        elif folder == "Non-Dendritic" and "dendrit" in description.lower():
            # Folder labels are noisy; descriptions mentioning dendrites make
            # these unusable as clean negative controls (see VALIDATION.md).
            reason = "excluded_ambiguous_label"

        if image in anchor_core:
            # The curated set spans several alloys; keep it intact as the
            # reference run rather than calling all of it the Al-Cu anchor.
            group = "curated_core"
        elif system == ANCHOR_SYSTEM:
            group = "al_cu_expanded"
        else:
            group = "cross_alloy_expanded"

        records.append(
            {
                "image": image,
                "group": group,
                "alloy_system": system,
                "micrograph_id": mid,
                "folder": folder,
                "expected_label": row["label"],
                "microscopy": row["microscopy"],
                "composition": meta.get("composition", ""),
                "description": description,
                "scale_bar_um": row["scale_bar_um"],
                "bar_px": bar_px,
                "confidence": row["confidence"],
                "um_per_px": float(row["um_per_px"]) if row["um_per_px"] else None,
                "reason": reason,
                "bar_x0": row["bar_x0"],
                "bar_x1": row["bar_x1"],
                "bar_y0": row["bar_y0"],
                "bar_y1": row["bar_y1"],
            }
        )

    # Keep the curated core, then cap repeated micrograph IDs so that the 23
    # Bi-Cd/8.x fields do not dominate the cross-alloy statistics.
    records.sort(
        key=lambda item: (
            0 if item["group"] == "curated_core" else 1,
            item["group"],
            item["alloy_system"],
            item["expected_label"],
            natural_key(item["image"]),
        )
    )
    seen: dict[tuple[str, str, int], int] = {}
    for record in records:
        key = (record["group"], record["expected_label"], record["micrograph_id"])
        if record["reason"] != "selected":
            continue
        count = seen.get(key, 0)
        if record["group"] != "curated_core" and count >= MAX_PER_ID_FOLDER:
            record["reason"] = "excluded_per_id_cap"
        else:
            seen[key] = count + 1

    selected = [record for record in records if record["reason"] == "selected"]
    return selected, records


def flatten_metrics(result: Any) -> dict[str, float | int | None]:
    metrics = result.metrics
    flat: dict[str, float | int | None] = {}
    for field in METRIC_FIELDS:
        if field in SUMMARY_KEYS:
            group, key = SUMMARY_KEYS[field]
            flat[field] = metrics.get(group, {}).get(key)
        else:
            flat[field] = metrics.get(field)
    flat["otsu_threshold"] = result.otsu_threshold
    flat["applied_threshold"] = result.applied_threshold
    return flat


def supported_settings() -> set[str]:
    """Settings accepted today, whether declared in DEFAULTS or as parameters."""
    declared = set(analysis.DEFAULTS)
    parameters = inspect.signature(analysis.analyze_image).parameters
    return declared | {
        name
        for name in parameters
        if parameters[name].kind is not inspect.Parameter.VAR_KEYWORD
    }


def analysis_provenance() -> dict[str, str]:
    """Record which analysis core produced the run, including uncommitted work."""
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        status = subprocess.check_output(
            ["git", "status", "--porcelain", "dendrite/analysis.py"],
            cwd=ROOT,
            text=True,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return {"commit": "unknown", "working_tree": "unknown"}
    return {
        "commit": commit,
        "working_tree": "dirty" if status else "clean",
    }


def analysis_common(
    record: Mapping[str, Any], bar_masked: bool, supported: set[str]
) -> dict[str, Any]:
    """Build the shared calibration/settings bundle for one analysis."""
    common: dict[str, Any] = {
        "polarity": choose_polarity(record["microscopy"]),
        "um_per_px": record["um_per_px"],
    }
    # Contract inputs are added only when the installed core understands them.
    if "scale_bar_px" in supported:
        common["scale_bar_px"] = record["bar_px"]
    if "scale_bar_confidence" in supported:
        common["scale_bar_confidence"] = record["confidence"]
    if "bar_masked" in supported:
        common["bar_masked"] = bar_masked
    return common


def derive_saturation_labels(
    records: list[dict[str, Any]], supported: set[str]
) -> dict[str, bool]:
    """Derive each baseline label once, before the labelled variant reruns."""
    labels: dict[str, bool] = {}
    for record in records:
        gray = analysis.load_image(DATA_ROOT / "images" / record["image"])
        prepared = mask_scale_bar(gray, record)
        common = analysis_common(record, bar_masked=True, supported=supported)
        first_pass = analysis.analyze_image(
            prepared, baseline_saturation=None, **common
        )
        derived = derive_baseline_saturation(first_pass)
        if record["image"] in KNOWN_SATURATED and not derived:
            raise RuntimeError(
                f"known-saturated baseline {record['image']} did not derive True "
                f"(area_fraction={first_pass.metrics['dendrite_area_fraction']}, "
                f"feature_count={first_pass.metrics['feature_count']})"
            )
        labels[record["image"]] = derived
    return labels


def analyze_task(task: dict[str, Any], supported: set[str]) -> dict[str, Any]:
    record = dict(task["record"])
    variant_name = task["variant_name"]
    overrides = dict(task["overrides"])
    derived_label = bool(task["baseline_saturation"])
    calibration_row = record

    gray = analysis.load_image(DATA_ROOT / "images" / record["image"])
    bar_masked = variant_name != "bar_visible"
    source = mask_scale_bar(gray, calibration_row) if bar_masked else gray
    common = analysis_common(record, bar_masked, supported)

    # The derived label is an explicit keyword, never folded into overrides.
    result = analysis.analyze_image(
        source,
        baseline_saturation=derived_label,
        **common,
        **overrides,
    )
    flat = flatten_metrics(result)
    flags = list(getattr(result, "quality_flags", []) or [])
    detail = getattr(result, "quality_detail", {}) or {}
    uncertainty = getattr(result, "calibration_uncertainty_pct", None)
    saturated = derive_baseline_saturation(result)

    row = {
        "group": record["group"],
        "alloy_system": record["alloy_system"],
        "micrograph_id": record["micrograph_id"],
        "image": record["image"],
        "expected_label": record["expected_label"],
        "microscopy": record["microscopy"],
        "composition": record["composition"],
        "scale_bar_um": record["scale_bar_um"],
        "scale_bar_px": record["bar_px"],
        "scale_bar_confidence": record["confidence"],
        "bar_masked": bar_masked,
        "um_per_px": record["um_per_px"],
        "polarity": common["polarity"],
        "variant": variant_name,
        **flat,
        "validation_saturated": saturated,
        "baseline_saturation_derived": derived_label,
        "saturation_reason": detail.get("saturation_reason", "none"),
        "propagated_saturation": detail.get("propagated_saturation", False),
        "product_quality_flags": "|".join(str(flag) for flag in flags),
        "product_calibration_uncertainty_pct": uncertainty,
        "product_quality_detail_json": json.dumps(detail, sort_keys=True, default=str),
    }
    if bar_masked and variant_name == BASELINE[0]:
        OVERLAY_ROOT.mkdir(parents=True, exist_ok=True)
        target = OVERLAY_ROOT / (record["image"].replace("/", "__") + ".png")
        target.write_bytes(analysis.to_png_bytes(result.overlay))
    return row


def quantile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    low = math.floor(position)
    high = math.ceil(position)
    if low == high:
        return ordered[low]
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def summarize(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"n": 0, "median": None, "q1": None, "q3": None, "min": None, "max": None}
    return {
        "n": len(values),
        "median": statistics.median(values),
        "q1": quantile(values, 0.25),
        "q3": quantile(values, 0.75),
        "min": min(values),
        "max": max(values),
    }


def relative_change(value: Any, reference: Any) -> float | None:
    if value is None or reference is None or abs(float(reference)) < 1e-12:
        return None
    return (float(value) - float(reference)) / float(reference)


def metric_values(rows: list[dict[str, Any]], field: str, respect_gates: bool) -> list[float]:
    values: list[float] = []
    for row in rows:
        if respect_gates and field in GATED_FIELDS and row["validation_saturated"]:
            continue
        value = row.get(field)
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            values.append(float(value))
    return values


def group_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    baselines = [row for row in rows if row["variant"] == "baseline"]
    positives = [row for row in baselines if row["expected_label"] == "dendritic"]
    negatives = [row for row in baselines if row["expected_label"] == "non-dendritic"]
    by_key = {(row["image"], row["variant"]): row for row in rows}

    result: dict[str, Any] = {
        "images": len(baselines),
        "dendritic_images": len(positives),
        "non_dendritic_controls": len(negatives),
        "saturated_baselines": sum(bool(row["validation_saturated"]) for row in baselines),
        "saturated_images": [
            row["image"] for row in baselines if row["validation_saturated"]
        ],
        "baseline": {
            "dendritic": {
                field: summarize(metric_values(positives, field, respect_gates=True))
                for field in SUMMARY_FIELDS
            },
            "non-dendritic": {
                field: summarize(metric_values(negatives, field, respect_gates=True))
                for field in SUMMARY_FIELDS
            },
        },
        "sensitivity": {},
        "product_flags": {},
    }

    flag_counts: dict[str, int] = {}
    for row in baselines:
        for flag in filter(None, str(row["product_quality_flags"]).split("|")):
            flag_counts[flag] = flag_counts.get(flag, 0) + 1
    result["product_flags"] = flag_counts

    for variant_name, _ in ANCHOR_VARIANTS + CROSS_VARIANTS:
        if not any(row["variant"] == variant_name for row in rows):
            continue
        changes: dict[str, list[float]] = {field: [] for field in SENSITIVITY_FIELDS}
        for baseline in positives:
            if variant_name not in {row["variant"] for row in rows if row["image"] == baseline["image"]}:
                continue
            variant_row = by_key.get((baseline["image"], variant_name))
            if variant_row is None:
                continue
            for field in changes:
                if field in GATED_FIELDS and baseline["validation_saturated"]:
                    continue
                change = relative_change(variant_row.get(field), baseline.get(field))
                if change is not None:
                    changes[field].append(change)
        result["sensitivity"][variant_name] = {
            field: {
                "median_relative_change": statistics.median(values) if values else None,
                "max_abs_relative_change": max((abs(value) for value in values), default=None),
            }
            for field, values in changes.items()
        }
    return result


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise RuntimeError(f"No rows to write to {path}")
    fields = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=None, help=" Analyse only the first N images.")
    args = parser.parse_args()

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    selected, all_records = build_selection()
    if args.limit is not None:
        selected = selected[: args.limit]
    if not selected:
        raise RuntimeError("No images selected; check data/metadata.csv and data/calibration.csv")

    tasks: list[dict[str, Any]] = []
    for record in selected:
        variants = (
            CROSS_VARIANTS
            if record["group"] == "cross_alloy_expanded"
            else ANCHOR_VARIANTS
        )
        for variant_name, overrides in [BASELINE] + variants:
            tasks.append(
                {"record": record, "variant_name": variant_name, "overrides": overrides}
            )

    supported = supported_settings()
    print(
        f"selected {len(selected)} images / {len(tasks)} analyses "
        f"(product flag inputs: {sorted({'scale_bar_px', 'scale_bar_confidence', 'bar_masked'} & supported)})"
    )

    # Pass 1 derives one label per baseline; pass 2 labels every variant below.
    saturation_labels = derive_saturation_labels(selected, supported)
    print(
        "derived saturated baselines: "
        f"{sum(saturation_labels.values())}/{len(saturation_labels)}"
    )
    for task in tasks:
        task["baseline_saturation"] = saturation_labels[task["record"]["image"]]

    rows: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(analyze_task, task, supported): task for task in tasks
        }
        for done, future in enumerate(as_completed(futures), start=1):
            task = futures[future]
            rows.append(future.result())
            if done % 25 == 0 or done == len(tasks):
                print(f"  {done}/{len(tasks)} analyses complete")

    rows.sort(
        key=lambda row: (
            row["group"],
            row["alloy_system"],
            0 if row["expected_label"] == "dendritic" else 1,
            natural_key(row["image"]),
            row["variant"] != "baseline",
            row["variant"],
        )
    )
    write_csv(OUTPUT_ROOT / "manifest.csv", all_records)
    write_csv(OUTPUT_ROOT / "measurements.csv", rows)

    if args.limit is None:
        check_known_saturated_derivation(
            rows, KNOWN_SATURATED_ANCHOR, fail=True
        )

    groups: dict[str, list[dict[str, Any]]] = {}
    alloys: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(row["group"], []).append(row)
        alloys.setdefault(row["alloy_system"], []).append(row)

    propagation = build_propagation_summary(
        rows,
        known_images=KNOWN_SATURATED_ANCHOR,
        limited=args.limit is not None,
        area_key="dendrite_area_fraction",
    )
    findings_gate = check_findings_gate(propagation, OUTPUT_ROOT / "FINDINGS.md")
    if not findings_gate["passed"]:
        raise RuntimeError(
            "unlinked unstable variants: "
            + json.dumps(findings_gate, indent=2, sort_keys=True, default=str)
        )

    summary: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_doi": DATASET_DOI,
        "selection": {
            "systems": [ANCHOR_SYSTEM, *CROSS_ALLOY_SYSTEMS],
            "min_bar_px": MIN_BAR_PX,
            "confidence": "high",
            "max_images_per_id_and_folder": MAX_PER_ID_FOLDER,
            "excluded_ambiguous_negative_descriptions": "any 'dendrit' match",
            "note": "Al-Si / Al-Si-Na have metadata but no locally available images in the archive.",
        },
        "analysis": {
            "provenance": analysis_provenance(),
            "preset": "rolling_ball / sigma 1 / Otsu offset 0 / min feature 50 px",
            "anchor_variants": [name for name, _ in ANCHOR_VARIANTS],
            "cross_alloy_variants": [name for name, _ in CROSS_VARIANTS],
            "product_flag_inputs": sorted(
                {"scale_bar_px", "scale_bar_confidence", "bar_masked"} & supported
            ),
            "product_flags_seen": any(row["product_quality_flags"] for row in rows),
        },
        "images": len({row["image"] for row in rows}),
        "analyses": len(rows),
        "groups": {name: group_summary(items) for name, items in sorted(groups.items())},
        "by_alloy": {name: group_summary(items) for name, items in sorted(alloys.items())},
        "propagation": propagation,
        "findings_gate": findings_gate,
    }
    with (OUTPUT_ROOT / "summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, default=str)
        handle.write("\n")

    print(f"wrote {OUTPUT_ROOT / 'manifest.csv'}")
    print(f"wrote {OUTPUT_ROOT / 'measurements.csv'}")
    print(f"wrote {OUTPUT_ROOT / 'summary.json'}")
    print(
        f"propagation_fix_validated: {propagation['propagation_fix_validated']}; "
        f"findings gate: {findings_gate['unstable_variants']} unstable variants"
    )
    print(f"overlay PNGs in {OVERLAY_ROOT}")


if __name__ == "__main__":
    main()
