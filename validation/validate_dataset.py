"""Validate the analysis core on a documented subset of real micrographs.

Inputs are downloaded locally under ``data/`` (see README.md). Outputs are
written to ``validation/`` and can be regenerated with:

    python validation/validate_dataset.py

The dataset has image-level labels only, so this script measures calibration,
stability, and negative-control behaviour; it does not claim pixel-level
accuracy.
"""

from __future__ import annotations

import csv
import json
import math
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dendrite.analysis import analyze_image, load_image, to_png_bytes

DATA_ROOT = ROOT / "data"
VALIDATION_ROOT = ROOT / "validation"
OVERLAY_ROOT = VALIDATION_ROOT / "overlays"

CALIBRATION_CSV = DATA_ROOT / "calibration.csv"

# Curated subset: image-level dendritic/non-dendritic pairs from the alloy
# systems with recognisable dendritic arrays. All entries have a confidently
# detected scale bar in calibration.csv.
POSITIVES = [
    "Dendritic/1.1.jpg",
    "Dendritic/2.1.jpg",
    "Dendritic/3.jpg",
    "Dendritic/4.1.jpg",
    "Dendritic/5.1.jpg",
    "Dendritic/6.1.jpg",
    "Dendritic/7.1.jpg",
    "Dendritic/8.1.jpg",
    "Dendritic/9.1.jpg",
    "Dendritic/10.jpg",
    "Dendritic/11.jpg",
    "Dendritic/12.1.jpg",
    "Dendritic/13.jpg",
    "Dendritic/20.1.gif",
]

NEGATIVES = [
    "Non-Dendritic/1.1.jpg",
    "Non-Dendritic/2.jpg",
    "Non-Dendritic/3.jpg",
    "Non-Dendritic/4.jpg",
    "Non-Dendritic/5.1.jpg",
    "Non-Dendritic/6.1.jpg",
    "Non-Dendritic/7.1.jpg",
    "Non-Dendritic/8.1.jpg",
    "Non-Dendritic/9.1.jpg",
    # 10.1 and 11 are excluded: their metadata describes cored dendrites,
    # so they are not clean negative controls despite the folder label.
    "Non-Dendritic/12.jpg",
    "Non-Dendritic/13.1.jpg",
    "Non-Dendritic/20.1.jpg",
    "Non-Dendritic/000212.jpg",
    "Non-Dendritic/000241.jpg",
]

BASELINE_NAME = "baseline"

VARIANTS: list[tuple[str, dict[str, Any]]] = [
    ("bar_visible", {}),
    ("background_none", {"background_method": "none"}),
    ("background_gaussian", {"background_method": "gaussian"}),
    ("background_radius_15", {"background_radius_px": 15.0}),
    ("background_radius_60", {"background_radius_px": 60.0}),
    ("smoothing_0", {"smoothing_sigma_px": 0.0}),
    ("smoothing_2", {"smoothing_sigma_px": 2.0}),
    ("threshold_-0.05", {"threshold_offset": -0.05}),
    ("threshold_+0.05", {"threshold_offset": 0.05}),
    ("min_feature_20", {"min_feature_size_px": 20}),
    ("min_feature_200", {"min_feature_size_px": 200}),
]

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


def load_calibration() -> dict[str, dict[str, str]]:
    with CALIBRATION_CSV.open(encoding="utf-8", newline="") as handle:
        return {row["image"]: row for row in csv.DictReader(handle)}


def choose_polarity(microscopy: str) -> str:
    """SEM/TEM micrographs in this dataset have dark dendrites."""
    lowered = microscopy.lower()
    if "sem" in lowered or "tem" in lowered:
        return "dark"
    return "bright"


def mask_scale_bar(gray: np.ndarray, row: dict[str, str]) -> np.ndarray:
    """Replace the overlaid scale bar with nearby tissue intensity."""
    prepared = gray.copy()
    x0, x1 = int(row["bar_x0"]), int(row["bar_x1"])
    y0, y1 = int(row["bar_y0"]), int(row["bar_y1"])
    pad = max(4, y1 - y0 + 1)

    above = gray[max(0, y0 - pad) : y0, x0:x1]
    below = gray[y1 + 1 : min(gray.shape[0], y1 + 1 + pad), x0:x1]
    samples = np.concatenate([part.ravel() for part in (above, below) if part.size])
    fill = float(np.median(samples)) if samples.size else float(np.median(gray))
    prepared[y0 : y1 + 1, x0:x1] = fill
    return prepared


SUMMARY_KEYS = {
    "branch_width_median_um": "branch_width",
    "matrix_gap_median_um": "matrix_gap_width",
    "nearest_core_spacing_median_um": "nearest_core_spacing",
    "voronoi_core_spacing_median_um": "voronoi_core_spacing",
}


def flatten_metrics(result: Any) -> dict[str, Any]:
    metrics = result.metrics
    flat: dict[str, Any] = {}
    for field in METRIC_FIELDS:
        if field in SUMMARY_KEYS:
            flat[field] = metrics[SUMMARY_KEYS[field]]["median_um"]
        else:
            flat[field] = metrics[field]
    flat["otsu_threshold"] = result.otsu_threshold
    flat["applied_threshold"] = result.applied_threshold
    return flat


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


def summarize(values: list[float]) -> dict[str, float | None]:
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


def relative_change(value: float, reference: float) -> float | None:
    if abs(reference) < 1e-12:
        return None
    return (value - reference) / reference


def main() -> None:
    VALIDATION_ROOT.mkdir(exist_ok=True)
    OVERLAY_ROOT.mkdir(exist_ok=True)

    calibration = load_calibration()
    selected = [(name, "dendritic") for name in POSITIVES] + [
        (name, "non-dendritic") for name in NEGATIVES
    ]

    baseline_rows: list[dict[str, Any]] = []
    sensitivity_rows: list[dict[str, Any]] = []

    for image_name, expected_label in selected:
        row = calibration[image_name]
        gray = load_image(DATA_ROOT / "images" / image_name)
        prepared = mask_scale_bar(gray, row)
        um_per_px = float(row["scale_bar_um"]) / float(row["bar_px"])
        polarity = choose_polarity(row["microscopy"])
        common = {
            "polarity": polarity,
            "um_per_px": um_per_px,
        }

        baseline: dict[str, Any] | None = None
        for variant_name, overrides in [(BASELINE_NAME, {})] + VARIANTS:
            source = gray if variant_name == "bar_visible" else prepared
            result = analyze_image(source, **common, **overrides)
            flat = flatten_metrics(result)
            record = {
                "image": image_name,
                "expected_label": expected_label,
                "micrograph_id": row["micrograph_id"],
                "alloy_system": row["alloy_system"],
                "microscopy": row["microscopy"],
                "scale_bar_um": row["scale_bar_um"],
                "scale_bar_px": row["bar_px"],
                "um_per_px": um_per_px,
                "polarity": polarity,
                "variant": variant_name,
                **flat,
            }
            sensitivity_rows.append(record)
            if variant_name == BASELINE_NAME:
                baseline = flat
                baseline_rows.append(record)
                if expected_label == "dendritic":
                    target = OVERLAY_ROOT / (image_name.replace("/", "__") + ".png")
                    target.write_bytes(to_png_bytes(result.overlay))

        if baseline is None:
            raise RuntimeError(f"No baseline result for {image_name}")

    baseline_fields = list(baseline_rows[0])
    with (VALIDATION_ROOT / "baseline.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=baseline_fields)
        writer.writeheader()
        writer.writerows(baseline_rows)

    sensitivity_fields = list(sensitivity_rows[0])
    with (VALIDATION_ROOT / "sensitivity.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=sensitivity_fields)
        writer.writeheader()
        writer.writerows(sensitivity_rows)

    by_key = {(row["image"], row["variant"]): row for row in sensitivity_rows}
    positive_baselines = [row for row in baseline_rows if row["expected_label"] == "dendritic"]
    negative_baselines = [row for row in baseline_rows if row["expected_label"] == "non-dendritic"]

    summary: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_doi": "10.17632/nyb6mycvfd.1",
        "images": len(baseline_rows),
        "positives": len(positive_baselines),
        "negatives": len(negative_baselines),
        "baseline": {},
        "sensitivity": {},
    }

    for label, rows in (("dendritic", positive_baselines), ("non-dendritic", negative_baselines)):
        summary["baseline"][label] = {
            field: summarize([float(row[field]) for row in rows])
            for field in (
                "dendrite_area_fraction",
                "feature_count",
                "branch_width_median_um",
                "matrix_gap_median_um",
                "density_pdas_um",
            )
        }

    for variant_name, _ in VARIANTS:
        changes: dict[str, list[float]] = {
            "dendrite_area_fraction": [],
            "feature_count": [],
            "branch_width_median_um": [],
            "density_pdas_um": [],
        }
        for row in positive_baselines:
            variant_row = by_key[(row["image"], variant_name)]
            for field in changes:
                change = relative_change(
                    float(variant_row[field]), float(row[field])
                )
                if change is not None:
                    changes[field].append(change)
        summary["sensitivity"][variant_name] = {
            field: {
                "median_relative_change": statistics.median(values) if values else None,
                "max_abs_relative_change": max((abs(value) for value in values), default=None),
            }
            for field, values in changes.items()
        }

    with (VALIDATION_ROOT / "summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
        handle.write("\n")

    print(f"validated {len(baseline_rows)} images, {len(sensitivity_rows)} analyses")
    print(f"wrote {VALIDATION_ROOT / 'baseline.csv'}")
    print(f"wrote {VALIDATION_ROOT / 'sensitivity.csv'}")
    print(f"wrote {VALIDATION_ROOT / 'summary.json'}")


if __name__ == "__main__":
    main()
