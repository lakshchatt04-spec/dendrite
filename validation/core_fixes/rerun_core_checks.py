"""Re-run the curated real-image checks after the Agent C core fixes.

Outputs (all under validation/core_fixes/):

* ``measurements.csv`` - one row per image/variant with quality flags.
* ``summary.json`` - neighbourhood stability, flag stability, and a comparison
  with the pre-fix numbers recorded in validation/summary.json.

By default the dataset is re-analysed. Pass ``--from-measurements`` to rebuild
``summary.json`` from the existing ``measurements.csv`` instead; this is useful
when only the summary logic changed.

This script never writes to validation/ root: Agent D and the coordinator own
those files. It uses the locally downloaded, git-ignored dataset under data/.
"""

from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dendrite.analysis import (  # noqa: E402
    MERGED_AREA_FRACTION_THRESHOLD,
    MERGED_FEATURE_COUNT_THRESHOLD,
    analyze_image,
    load_image,
)
from validation.validate_dataset import (  # noqa: E402
    NEGATIVES,
    POSITIVES,
    VARIANTS,
    choose_polarity,
    mask_scale_bar,
)

DATA_ROOT = ROOT / "data"
OUTPUT_ROOT = ROOT / "validation" / "core_fixes"
MEASUREMENTS = OUTPUT_ROOT / "measurements.csv"
PRE_FIX_SUMMARY = ROOT / "validation" / "summary.json"
REUSE_MEASUREMENTS = "--from-measurements" in sys.argv[1:]

KNOWN_SATURATED = {
    "Dendritic/5.1.jpg",
    "Dendritic/11.jpg",
    "Dendritic/12.1.jpg",
    "Dendritic/13.jpg",
}
VARIANTS_BY_NAME = {name: overrides for name, overrides in VARIANTS}

FIELDNAMES = [
    "image",
    "expected_label",
    "variant",
    "area_fraction",
    "feature_count",
    "quality_flags",
    "calibration_uncertainty_pct",
    "physical_units_withheld",
    "bar_contamination",
    "merged_saturated",
]


def load_calibration() -> dict[str, dict[str, str]]:
    with (DATA_ROOT / "calibration.csv").open(encoding="utf-8", newline="") as handle:
        return {row["image"]: row for row in csv.DictReader(handle)}


def median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def load_measurements() -> list[dict[str, Any]]:
    """Reload a previous run so summary-only changes avoid re-analysis."""
    if not MEASUREMENTS.exists():
        raise SystemExit(f"missing {MEASUREMENTS}; run without --from-measurements first")
    with MEASUREMENTS.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row["area_fraction"] = float(row["area_fraction"])
        row["feature_count"] = int(row["feature_count"])
        uncertainty = row["calibration_uncertainty_pct"]
        row["calibration_uncertainty_pct"] = float(uncertainty) if uncertainty else None
        for key in (
            "physical_units_withheld",
            "bar_contamination",
            "merged_saturated",
        ):
            row[key] = row[key] == "True"
    return rows


def main() -> None:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    if REUSE_MEASUREMENTS:
        rows = load_measurements()
        selected = [
            (row["image"], row["expected_label"])
            for row in rows
            if row["variant"] == "baseline"
        ]
    else:
        calibration = load_calibration()
        rows: list[dict[str, Any]] = []
        selected = [(name, "dendritic") for name in POSITIVES] + [
            (name, "non-dendritic") for name in NEGATIVES
        ]
        for image_name, expected_label in selected:
            row = calibration[image_name]
            gray = load_image(DATA_ROOT / "images" / image_name)
            prepared = mask_scale_bar(gray, row)
            common = {
                "polarity": choose_polarity(row["microscopy"]),
                "um_per_px": float(row["um_per_px"]),
                "scale_bar_px": float(row["bar_px"]),
                "scale_bar_confidence": "high",
                "bar_masked": True,
            }

            variants: list[tuple[str, Any]] = [("baseline", prepared)]
            variants += [
                (name, prepared) for name, _ in VARIANTS if name != "bar_visible"
            ]
            # The bar_visible control keeps the bar in the image and declares it
            # unmasked, so the core can raise bar_contamination.
            variants.append(("bar_visible", gray))
            for variant_name, source in variants:
                settings = dict(common)
                if variant_name == "bar_visible":
                    settings["bar_masked"] = False
                    overrides: dict[str, Any] = {}
                else:
                    overrides = dict(VARIANTS_BY_NAME.get(variant_name, {}))
                result = analyze_image(source, **settings, **overrides)
                flags = list(result.quality_flags or [])
                rows.append(
                    {
                        "image": image_name,
                        "expected_label": expected_label,
                        "variant": variant_name,
                        "area_fraction": result.metrics["dendrite_area_fraction"],
                        "feature_count": result.metrics["feature_count"],
                        "quality_flags": " ".join(flags),
                        "calibration_uncertainty_pct": (
                            result.calibration_uncertainty_pct
                        ),
                        "physical_units_withheld": result.quality_detail[
                            "physical_units_withheld"
                        ],
                        "bar_contamination": "bar_contamination" in flags,
                        "merged_saturated": "merged_saturated" in flags,
                    }
                )

        with (OUTPUT_ROOT / "measurements.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)

    by_key = {(row["image"], row["variant"]): row for row in rows}
    positives = [name for name, _ in selected if name in POSITIVES]
    change: dict[str, dict[str, list[float]]] = {}
    for variant_name, _ in VARIANTS:
        if variant_name == "bar_visible":
            continue
        change[variant_name] = {"area_fraction": [], "feature_count": []}
        for image_name in positives:
            base = by_key[(image_name, "baseline")]
            variant = by_key[(image_name, variant_name)]
            for field in ("area_fraction", "feature_count"):
                reference = float(base[field])
                if abs(reference) > 1e-12:
                    change[variant_name][field].append(
                        (float(variant[field]) - reference) / reference
                    )
    stability = {
        name: {
            field: {
                "median_relative_change": median(values),
                "max_abs_relative_change": max((abs(value) for value in values), default=None),
            }
            for field, values in fields.items()
        }
        for name, fields in change.items()
    }

    saturated_rows = [row for row in rows if row["image"] in KNOWN_SATURATED]
    unflagged_saturated = [
        {
            "image": row["image"],
            "variant": row["variant"],
            "area_fraction": float(row["area_fraction"]),
            "feature_count": int(row["feature_count"]),
        }
        for row in saturated_rows
        if not row["merged_saturated"]
    ]
    bar_rows = [row for row in rows if row["variant"] == "bar_visible"]
    flag_summary = {
        "known_saturated_images": sorted(KNOWN_SATURATED),
        "saturated_runs": len(saturated_rows),
        "saturated_runs_flagged": sum(row["merged_saturated"] for row in saturated_rows),
        "unflagged_saturated_runs": unflagged_saturated,
        "unflagged_interpretation": (
            "The gate is evaluated on each analysed variant; these labelled "
            "saturated images fall below the area/count gate under the listed "
            "background variants."
        ),
        "bar_visible_runs": len(bar_rows),
        "bar_visible_runs_flagged": sum(row["bar_contamination"] for row in bar_rows),
        "masked_runs_flagged_as_bar": sum(
            row["bar_contamination"]
            for row in rows
            if row["variant"] != "bar_visible"
        ),
        "gates": {
            "area_fraction_above": MERGED_AREA_FRACTION_THRESHOLD,
            "feature_count_at_or_below": MERGED_FEATURE_COUNT_THRESHOLD,
        },
    }

    before: dict[str, Any] = {}
    if PRE_FIX_SUMMARY.exists():
        documented = json.loads(PRE_FIX_SUMMARY.read_text(encoding="utf-8"))
        sensitivity = documented.get("sensitivity", {})
        # validation/summary.json uses the same variant names as VARIANTS; do
        # not translate them to the friendlier labels used in VALIDATION.md.
        for variant_name in stability:
            old = sensitivity.get(variant_name, {})
            entry: dict[str, float] = {}
            for source_key, target_key in (
                ("dendrite_area_fraction", "area_fraction_median_relative_change"),
                ("feature_count", "feature_count_median_relative_change"),
            ):
                value = old.get(source_key, {}).get("median_relative_change")
                if value is not None:
                    entry[target_key] = value
            if entry:
                before[variant_name] = entry

    summary = {
        "images": len(selected),
        "runs": len(rows),
        "thresholds": flag_summary,
        "stability": stability,
        "documented_pre_fix": before,
    }
    (OUTPUT_ROOT / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )

    if REUSE_MEASUREMENTS:
        print(f"reused {MEASUREMENTS}")
    else:
        print(f"wrote {MEASUREMENTS}")
    print(f"wrote {OUTPUT_ROOT / 'summary.json'}")
    print(
        f"saturated flags: {flag_summary['saturated_runs_flagged']}/"
        f"{flag_summary['saturated_runs']}; bar flags: "
        f"{flag_summary['bar_visible_runs_flagged']}/{flag_summary['bar_visible_runs']}"
    )
    if unflagged_saturated:
        labels = ", ".join(
            f"{item['image']} {item['variant']}" for item in unflagged_saturated
        )
        print(f"unflagged saturated runs: {len(unflagged_saturated)} ({labels})")
    for name in ("threshold_-0.05", "threshold_+0.05"):
        current = stability[name]["area_fraction"]["median_relative_change"]
        previous = before.get(name, {}).get("area_fraction_median_relative_change")
        print(f"{name}: area median change {current:.3f} (pre-fix {previous})")


if __name__ == "__main__":
    main()
