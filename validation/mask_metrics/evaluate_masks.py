"""Pixel-mask sign-off harness for the labelled MDF/XCT HandSeg slices.

Run from the repository root once the slice/mask pair set is available::

    python validation/mask_metrics/evaluate_masks.py \
        --slices data/mdf_xct/slices \
        --masks data/mdf_xct/HandSeg \
        --limit 8

This harness never downloads data and never edits the product's masks. It loads
each labelled slice, segments it with the declared settings, and compares the
resulting binary mask with the manual mask. Outputs are written to
``validation/mask_metrics/output/`` (or ``--output``) and are not committed.

The acceptance tolerances come from ACCEPTANCE.md: Dice >= 0.85, IoU >= 0.74,
boundary displacement <= 1 px and area-fraction relative error <= 10%. They are
diagnostic gates on this backup dataset, whose XCT contrast differs from the
optical Al-Cu anchor; a pass here does not by itself sign off the anchor.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dendrite.analysis import VALIDATED_PRESET, XCT_PRESET, analyze_image  # noqa: E402

DEFAULT_SLICES = ROOT / "data" / "mdf_xct" / "slices"
DEFAULT_MASKS = ROOT / "data" / "mdf_xct" / "HandSeg"
DEFAULT_OUTPUT = ROOT / "validation" / "mask_metrics" / "output"
DATASET_DOI = "10.18126/cxf3-hrum"

IMAGE_SUFFIXES = {".png", ".tif", ".tiff", ".jpg", ".jpeg", ".bmp"}
MASK_TOKENS = ("handseg", "segnet", "output", "mask", "seg", "label", "labels", "gt")

TOLERANCES = {
    "dice": 0.85,
    "iou": 0.74,
    "boundary_mean_px": 1.0,
    "area_fraction_relative_error": 0.10,
}
TARGETS = {"dice": 0.95, "iou": 0.90}
SIGNOFF_METRICS = (
    "dice",
    "iou",
    "boundary_mean_px",
    "area_fraction_relative_error",
)
MIN_SIGNOFF_PAIRS = 8
PRESETS: dict[str, dict[str, Any]] = {
    "validated": VALIDATED_PRESET,
    "xct": XCT_PRESET,
}


def _normalise_stem(stem: str) -> str:
    """Strip known HandSeg naming tokens so slice/mask stems can be paired."""
    parts = re.split(r"[^a-z0-9]+", stem.lower())
    while parts and parts[0] in MASK_TOKENS:
        parts.pop(0)
    while parts and parts[-1] in MASK_TOKENS:
        parts.pop()
    return "_".join(parts)


def find_pairs(slice_dir: Path, mask_dir: Path) -> list[tuple[str, Path, Path]]:
    """Pair slice and mask files by normalised stem, sorted by name."""

    def index(directory: Path) -> dict[str, Path]:
        found: dict[str, Path] = {}
        for path in sorted(directory.iterdir()):
            if not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            key = _normalise_stem(path.stem)
            if not key:
                continue
            if key in found:
                raise ValueError(f"duplicate normalised name {key!r} in {directory}")
            found[key] = path
        return found

    slices = index(slice_dir)
    masks = index(mask_dir)
    common = sorted(set(slices) & set(masks))
    if not common:
        raise ValueError(
            f"no matching slice/mask stems in {slice_dir} and {mask_dir}"
        )
    return [(key, slices[key], masks[key]) for key in common]


def load_binary_mask(path: Path) -> np.ndarray:
    """Load a binary manual mask as a boolean array (threshold 127)."""
    with Image.open(path) as image:
        gray = np.asarray(image.convert("L"))
    return gray > 127


def overlap_metrics(pred: np.ndarray, gt: np.ndarray) -> dict[str, Any]:
    """Dice, IoU and area-fraction error for two equally shaped binary masks."""
    pred = np.asarray(pred, dtype=bool)
    gt = np.asarray(gt, dtype=bool)
    if pred.shape != gt.shape:
        raise ValueError(f"mask shapes differ: {pred.shape} vs {gt.shape}")

    intersection = int(np.count_nonzero(pred & gt))
    union = int(np.count_nonzero(pred | gt))
    pred_count = int(np.count_nonzero(pred))
    gt_count = int(np.count_nonzero(gt))
    dice = (
        2.0 * intersection / (pred_count + gt_count)
        if pred_count + gt_count
        else 1.0
    )
    iou = intersection / union if union else 1.0
    area_pred = pred_count / pred.size
    area_gt = gt_count / gt.size
    relative_error = (
        abs(area_pred - area_gt) / area_gt if area_gt > 0 else None
    )
    return {
        "dice": float(dice),
        "iou": float(iou),
        "intersection_px": intersection,
        "pred_px": pred_count,
        "gt_px": gt_count,
        "area_fraction_pred": area_pred,
        "area_fraction_gt": area_gt,
        "area_fraction_relative_error": relative_error,
    }


def _boundary(mask: np.ndarray) -> np.ndarray:
    eroded = ndi.binary_erosion(
        np.asarray(mask, dtype=bool),
        structure=np.ones((3, 3), dtype=bool),
        border_value=False,
    )
    return np.asarray(mask, dtype=bool) & ~eroded


def boundary_displacement(pred: np.ndarray, gt: np.ndarray) -> dict[str, Any]:
    """Symmetric Euclidean distance between predicted and manual boundaries."""
    pred = np.asarray(pred, dtype=bool)
    gt = np.asarray(gt, dtype=bool)
    if pred.shape != gt.shape:
        raise ValueError(f"mask shapes differ: {pred.shape} vs {gt.shape}")

    pred_boundary = _boundary(pred)
    gt_boundary = _boundary(gt)
    empty = {
        "pred_to_gt_mean_px": None,
        "gt_to_pred_mean_px": None,
        "boundary_mean_px": None,
        "boundary_p95_px": None,
        "boundary_max_px": None,
    }
    if not pred_boundary.any() or not gt_boundary.any():
        return empty

    distances_to_gt = ndi.distance_transform_edt(~gt_boundary)[pred_boundary]
    distances_to_pred = ndi.distance_transform_edt(~pred_boundary)[gt_boundary]
    both = np.concatenate([distances_to_gt, distances_to_pred])
    return {
        "pred_to_gt_mean_px": float(np.mean(distances_to_gt)),
        "gt_to_pred_mean_px": float(np.mean(distances_to_pred)),
        "boundary_mean_px": float(np.mean(both)),
        "boundary_p95_px": float(np.percentile(both, 95)),
        "boundary_max_px": float(np.max(both)),
    }


def evaluate_pair(
    slice_path: Path, mask_path: Path, settings: dict[str, Any]
) -> dict[str, Any]:
    """Segment one slice and compare it with its manual mask."""
    gt = load_binary_mask(mask_path)
    result = analyze_image(slice_path, **settings)
    pred = np.asarray(result.mask, dtype=bool)
    overlap = overlap_metrics(pred, gt)
    boundary = boundary_displacement(pred, gt)

    checks = {
        "dice": overlap["dice"] >= TOLERANCES["dice"],
        "iou": overlap["iou"] >= TOLERANCES["iou"],
        "boundary_mean_px": (
            boundary["boundary_mean_px"] is not None
            and boundary["boundary_mean_px"] <= TOLERANCES["boundary_mean_px"]
        ),
        "area_fraction_relative_error": (
            overlap["area_fraction_relative_error"] is not None
            and overlap["area_fraction_relative_error"]
            <= TOLERANCES["area_fraction_relative_error"]
        ),
    }
    return {
        "pair": _normalise_stem(slice_path.stem),
        "slice": slice_path.name,
        "mask": mask_path.name,
        "height_px": int(gt.shape[0]),
        "width_px": int(gt.shape[1]),
        **overlap,
        **boundary,
        "quality_flags": list(result.quality_flags or []),
        "checks": checks,
        "within_tolerance": all(checks.values()),
    }


def analysis_provenance() -> dict[str, str]:
    """Record which analysis core produced the run, including uncommitted work."""
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        status = subprocess.check_output(
            ["git", "status", "--porcelain", "dendrite"], cwd=ROOT, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return {"commit": "unknown", "working_tree": "unknown"}
    return {"commit": commit, "working_tree": "dirty" if status else "clean"}


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    columns = [
        "pair",
        "slice",
        "mask",
        "height_px",
        "width_px",
        "gt_px",
        "pred_px",
        "intersection_px",
        "area_fraction_gt",
        "area_fraction_pred",
        "area_fraction_relative_error",
        "dice",
        "iou",
        "boundary_mean_px",
        "boundary_p95_px",
        "boundary_max_px",
        "quality_flags",
        "within_tolerance",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            prepared: dict[str, Any] = {}
            for key in columns:
                value = row.get(key, "")
                if isinstance(value, list):
                    value = ";".join(str(item) for item in value)
                elif isinstance(value, bool):
                    value = "true" if value else "false"
                prepared[key] = value
            writer.writerow(prepared)


def _signoff_number(value: Any) -> float | None:
    """Return a finite float, or None for blank/non-numeric/non-finite cells."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _signoff_count(value: Any) -> int | None:
    number = _signoff_number(value)
    if number is None or number < 0 or not number.is_integer():
        return None
    return int(number)


def _signoff_bool(value: Any) -> bool | None:
    """Return a boolean for common CSV/JSON spellings, else None."""
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return bool(value) if value in (0, 1) else None
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"true", "1", "yes"}:
            return True
        if text in {"false", "0", "no"}:
            return False
    return None


def mask_signoff_status(output_dir: str | Path) -> dict[str, Any]:
    """Read the mask artifacts and report whether the documented gate passes.

    This helper never writes artifacts and never changes the CLI exit status.
    Sign-off is blocked unless at least eight pairs were evaluated, every
    selected pair was evaluated, no pair carries an ``error``, every required
    metric is present as a finite number on every row, the summary reports
    every pair within tolerance, and every row is flagged ``within_tolerance``.
    """
    output = Path(output_dir)
    summary_path = output / "summary.json"
    measurements_path = output / "measurements.csv"
    problems: list[dict[str, str]] = []
    summary: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []

    if not summary_path.is_file():
        problems.append({"source": str(summary_path), "reason": "missing summary.json"})
    else:
        try:
            loaded = json.loads(summary_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            problems.append(
                {
                    "source": str(summary_path),
                    "reason": f"unreadable summary.json: {exc}",
                }
            )
        else:
            if isinstance(loaded, dict):
                summary = loaded
            else:
                problems.append(
                    {"source": str(summary_path), "reason": "summary.json is not an object"}
                )

    if not measurements_path.is_file():
        problems.append(
            {"source": str(measurements_path), "reason": "missing measurements.csv"}
        )
    else:
        try:
            with measurements_path.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
        except (OSError, UnicodeDecodeError, csv.Error) as exc:
            problems.append(
                {
                    "source": str(measurements_path),
                    "reason": f"unreadable measurements.csv: {exc}",
                }
            )
        if not rows:
            problems.append(
                {"source": str(measurements_path), "reason": "no measurement rows"}
            )

    pairs_total = _signoff_count(summary.get("pairs_total")) if summary else None
    pairs_evaluated = _signoff_count(summary.get("pairs_evaluated")) if summary else None
    pairs_within_tolerance = (
        _signoff_count(summary.get("pairs_within_tolerance")) if summary else None
    )
    for label, value in (
        ("pairs_total", pairs_total),
        ("pairs_evaluated", pairs_evaluated),
        ("pairs_within_tolerance", pairs_within_tolerance),
    ):
        if value is None:
            problems.append(
                {"source": str(summary_path), "reason": f"{label} is missing or invalid"}
            )
    if pairs_total is not None and pairs_evaluated is not None:
        if pairs_evaluated != pairs_total:
            problems.append(
                {
                    "source": str(summary_path),
                    "reason": (
                        f"pairs_evaluated ({pairs_evaluated}) != "
                        f"pairs_total ({pairs_total})"
                    ),
                }
            )
        if pairs_evaluated < MIN_SIGNOFF_PAIRS:
            problems.append(
                {
                    "source": str(summary_path),
                    "reason": (
                        f"pairs_evaluated ({pairs_evaluated}) < "
                        f"required {MIN_SIGNOFF_PAIRS}"
                    ),
                }
            )
    if (
        pairs_total is not None
        and pairs_within_tolerance is not None
        and pairs_within_tolerance != pairs_total
    ):
        outside = pairs_total - pairs_within_tolerance
        problems.append(
            {
                "source": str(summary_path),
                "reason": (
                    f"pairs_within_tolerance ({pairs_within_tolerance}) != "
                    f"pairs_total ({pairs_total}): "
                    f"{outside} pair(s) outside tolerance"
                ),
            }
        )

    summary_errors = summary.get("errors", []) if summary else []
    if summary_errors and not isinstance(summary_errors, list):
        problems.append(
            {"source": str(summary_path), "reason": "errors is not a list"}
        )
    elif isinstance(summary_errors, list):
        for index, item in enumerate(summary_errors, 1):
            if isinstance(item, dict):
                pair = str(item.get("pair", "")).strip() or f"error entry {index}"
                error = str(item.get("error", "")).strip()
            else:
                pair = f"error entry {index}"
                error = str(item).strip()
            if error:
                problems.append(
                    {"source": str(summary_path), "pair": pair, "reason": error}
                )

    for index, row in enumerate(rows, 1):
        pair = str(row.get("pair", "")).strip() or f"row {index}"
        error = str(row.get("error", "")).strip()
        if error:
            problems.append(
                {"source": str(measurements_path), "pair": pair, "reason": error}
            )
        for key in SIGNOFF_METRICS:
            if _signoff_number(row.get(key)) is None:
                problems.append(
                    {
                        "source": str(measurements_path),
                        "pair": pair,
                        "reason": f"{key} is blank, non-numeric or non-finite",
                    }
                )
        within_tolerance = _signoff_bool(row.get("within_tolerance"))
        if within_tolerance is None:
            problems.append(
                {
                    "source": str(measurements_path),
                    "pair": pair,
                    "reason": "within_tolerance is missing or invalid",
                }
            )
        elif not within_tolerance:
            problems.append(
                {
                    "source": str(measurements_path),
                    "pair": pair,
                    "reason": "pair is outside the provisional tolerance floors",
                }
            )

    passed = not problems
    return {
        "status": "signed_off" if passed else "blocked",
        "passed": passed,
        "pairs_total": pairs_total,
        "pairs_evaluated": pairs_evaluated,
        "pairs_within_tolerance": pairs_within_tolerance,
        "required_metrics": list(SIGNOFF_METRICS),
        "min_pairs": MIN_SIGNOFF_PAIRS,
        "problems": problems,
        "summary_path": str(summary_path),
        "measurements_path": str(measurements_path),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slices", type=Path, default=DEFAULT_SLICES)
    parser.add_argument("--masks", type=Path, default=DEFAULT_MASKS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--settings",
        default="{}",
        help="JSON object of analyze_image overrides, e.g. "
        '\'{"polarity": "dark"}\'',
    )
    parser.add_argument("--polarity", default="dark", choices=("bright", "dark"))
    parser.add_argument(
        "--preset",
        choices=sorted(PRESETS),
        help="Named analysis preset to start from: 'validated' (optical "
        "rolling-ball) or 'xct' (no background subtraction, size-capped fill). "
        "--settings overrides win over the preset.",
    )
    parser.add_argument("--limit", type=int, help="Evaluate only the first N pairs")
    args = parser.parse_args(argv)

    for label, directory in (("--slices", args.slices), ("--masks", args.masks)):
        if not directory.is_dir():
            parser.error(
                f"{label} directory does not exist: {directory}. "
                "See validation/mask_metrics/README.md for the expected layout."
            )
    pair_list = find_pairs(args.slices, args.masks)
    if args.limit is not None:
        pair_list = pair_list[: max(0, args.limit)]
    if not pair_list:
        parser.error("no slice/mask pairs selected")

    overrides = json.loads(args.settings)
    if not isinstance(overrides, dict):
        parser.error("--settings must be a JSON object")
    settings = {"polarity": args.polarity}
    if args.preset:
        settings.update(PRESETS[args.preset])
    settings.update(overrides)

    rows: list[dict[str, Any]] = []
    for name, slice_path, mask_path in pair_list:
        try:
            rows.append(evaluate_pair(slice_path, mask_path, settings))
        except Exception as exc:  # keep a failing pair visible in the summary
            rows.append(
                {
                    "pair": name,
                    "slice": slice_path.name,
                    "mask": mask_path.name,
                    "error": f"{type(exc).__name__}: {exc}",
                    "within_tolerance": False,
                }
            )

    args.output.mkdir(parents=True, exist_ok=True)
    _write_csv(args.output / "measurements.csv", rows)
    successful = [row for row in rows if "dice" in row]
    medians: dict[str, float] = {}
    for key in (
        "dice",
        "iou",
        "boundary_mean_px",
        "area_fraction_relative_error",
    ):
        values = [row[key] for row in successful if row.get(key) is not None]
        if values:
            medians[key] = float(np.median(values))
    summary = {
        "dataset_doi": DATASET_DOI,
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "provenance": analysis_provenance(),
        "settings": settings,
        "tolerances": TOLERANCES,
        "targets": TARGETS,
        "pairs_total": len(rows),
        "pairs_evaluated": len(successful),
        "pairs_within_tolerance": sum(
            1 for row in successful if row["within_tolerance"]
        ),
        "median": medians,
        "errors": [
            {"pair": row["pair"], "error": row["error"]}
            for row in rows
            if "error" in row
        ],
    }
    (args.output / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"{len(successful)}/{len(rows)} pairs evaluated; "
        f"{summary['pairs_within_tolerance']} within tolerance. "
        f"Output: {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
