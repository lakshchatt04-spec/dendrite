from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any, Iterable
from zipfile import ZIP_DEFLATED, ZipFile

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from .analysis import AnalysisResult, to_png_bytes

FEATURE_FIELDS = [
    "label",
    "area_px2",
    "area_um2",
    "equivalent_diameter_px",
    "equivalent_diameter_um",
    "perimeter_px",
    "perimeter_um",
    "centroid_row_px",
    "centroid_col_px",
    "core_row_px",
    "core_col_px",
    "bbox_min_row",
    "bbox_max_row",
    "bbox_min_col",
    "bbox_max_col",
    "skeleton_length_px",
    "skeleton_length_um",
    "branch_width_px",
    "branch_width_um",
    "endpoint_count",
    "junction_count",
]

REPORT_NOTES = """Dendrite analysis report
========================

Files
-----
summary.csv          Flat metric/value table, including nested summary statistics.
features.csv         One row per connected dendrite component.
distributions.csv    Raw pixel/physical values behind the distribution summaries.
settings.json        Exact analysis parameters used for this run.
manifest.json        File sizes for everything in this report.
overlay.png          Original grayscale with dendrite mask, skeleton, and cores.
mask.png             Binary dendrite mask used for measurements.
corrected.png        Background-corrected intensity image used for thresholding.
plots/*.png          Area, morphology, branch, gap, and spacing charts.

Units and conventions
---------------------
- Area fraction is an area fraction of the segmented 2D image. It is not a
  volume fraction unless a stereological assumption is stated separately.
- Values ending in _px or _px2 are in pixels or square pixels.
- Values ending in _um or _um2 use the supplied um_per_px calibration.
- Perimeter counts foreground/background pixel edges and is therefore a digital
  approximation rather than a true Euclidean contour length.
- matrix_gap_width is twice the distance-transform value at background medial
  axis maxima. It is a matrix channel width, not a dendrite core spacing.
- nearest_core_spacing uses dendrite core points estimated from distance-transform
  maxima. voronoi_core_spacing keeps Voronoi neighbours whose ridge length is at
  least voronoi_dcrit times sqrt(image_area / core_count).
- density_pdas_px is sqrt(image_area / core_count) with a coefficient of 1.0.
"""


def _flatten(prefix: str, value: Any) -> Iterable[tuple[str, Any]]:
    if isinstance(value, dict):
        for key, nested in value.items():
            yield from _flatten(f"{prefix}.{key}", nested)
    else:
        yield prefix, value


def _csv_string(rows: list[list[Any]]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def _feature_csv(features: list[dict[str, Any]]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=FEATURE_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for feature in features:
        writer.writerow(feature)
    return buffer.getvalue().encode("utf-8")


def _summary_csv(result: AnalysisResult) -> bytes:
    rows: list[list[Any]] = [["metric", "value"]]
    for metric, value in sorted(result.metrics.items()):
        for flat_key, flat_value in _flatten(metric, value):
            rows.append([flat_key, "" if flat_value is None else flat_value])
    rows.append(["otsu_threshold", result.otsu_threshold])
    rows.append(["applied_threshold", result.applied_threshold])
    return _csv_string(rows)


def _distributions_csv(result: AnalysisResult) -> bytes:
    um_per_px = float(result.settings["um_per_px"])
    rows: list[list[Any]] = [["metric", "index", "value_px", "value_um"]]
    for name, values in result.distributions.items():
        for index, value in enumerate(values):
            rows.append([name, index, value, float(value) * um_per_px])
    return _csv_string(rows)


def _figure_png(figure: plt.Figure) -> bytes:
    buffer = io.BytesIO()
    try:
        figure.tight_layout()
        figure.savefig(buffer, format="png", dpi=150)
        return buffer.getvalue()
    finally:
        # Always release matplotlib's figure registry, even on a failed save.
        plt.close(figure)


def _histogram(
    values: list[float] | np.ndarray,
    title: str,
    xlabel: str,
    color: str = "#3b82f6",
) -> bytes:
    figure, axis = plt.subplots(figsize=(6, 4))
    values = np.asarray(values, dtype=float)
    if values.size:
        axis.hist(values, bins=min(30, max(5, int(np.sqrt(values.size)) + 1)), color=color, edgecolor="white")
        axis.axvline(float(np.median(values)), color="#111827", linestyle="--", linewidth=1)
    else:
        axis.text(0.5, 0.5, "No values", ha="center", va="center", transform=axis.transAxes)
    axis.set_title(title)
    axis.set_xlabel(xlabel)
    axis.set_ylabel("Count")
    axis.grid(alpha=0.2)
    return _figure_png(figure)


def _area_plot(result: AnalysisResult) -> bytes:
    figure, axis = plt.subplots(figsize=(5, 4))
    labels = ["Dendrite", "Matrix"]
    fractions = [
        result.metrics["dendrite_area_fraction"],
        result.metrics["matrix_area_fraction"],
    ]
    axis.bar(labels, fractions, color=["#ef4444", "#94a3b8"])
    axis.set_ylim(0, 1)
    axis.set_ylabel("Area fraction")
    axis.set_title("Area composition")
    for index, value in enumerate(fractions):
        axis.text(index, value + 0.02, f"{value:.3f}", ha="center")
    axis.grid(alpha=0.2, axis="y")
    return _figure_png(figure)


def _feature_area_plot(result: AnalysisResult) -> bytes:
    areas = [feature["area_um2"] for feature in result.features]
    return _histogram(areas, "Dendrite feature areas", "Area (um^2)", "#f97316")


def _spacing_plot(result: AnalysisResult) -> bytes:
    nearest = np.asarray(result.distributions["nearest_core_spacing_px"], dtype=float)
    voronoi = np.asarray(result.distributions["voronoi_core_spacing_px"], dtype=float)
    um_per_px = float(result.settings["um_per_px"])

    figure, axis = plt.subplots(figsize=(6, 4))
    if nearest.size:
        axis.hist(nearest * um_per_px, bins=15, alpha=0.6, label="Nearest core", color="#2563eb")
    if voronoi.size:
        axis.hist(voronoi * um_per_px, bins=15, alpha=0.6, label="Voronoi core", color="#16a34a")
    if not nearest.size and not voronoi.size:
        axis.text(0.5, 0.5, "No core spacing values", ha="center", va="center", transform=axis.transAxes)
    axis.set_title("Dendrite core spacing")
    axis.set_xlabel("Spacing (um)")
    axis.set_ylabel("Count")
    if nearest.size or voronoi.size:
        axis.legend()
    axis.grid(alpha=0.2)
    return _figure_png(figure)


def build_report_files(result: AnalysisResult) -> dict[str, bytes]:
    """Build all report artifacts in memory, keyed by relative file path."""
    corrected = np.asarray(result.corrected, dtype=np.float32)
    peak = float(np.max(corrected)) if corrected.size else 0.0
    corrected_display = corrected / peak if peak > 1e-6 else corrected

    files: dict[str, bytes] = {
        "README.txt": REPORT_NOTES.encode("utf-8"),
        "settings.json": json.dumps(result.settings, indent=2, sort_keys=True).encode("utf-8"),
        "summary.csv": _summary_csv(result),
        "features.csv": _feature_csv(result.features),
        "distributions.csv": _distributions_csv(result),
        "overlay.png": to_png_bytes(result.overlay),
        "mask.png": to_png_bytes((result.mask.astype(np.uint8) * 255)),
        "corrected.png": to_png_bytes(corrected_display),
        "plots/area_fraction.png": _area_plot(result),
        "plots/feature_areas.png": _feature_area_plot(result),
        "plots/branch_width.png": _histogram(
            result.distributions["branch_width_px"], "Branch width", "Width (px)", "#8b5cf6"
        ),
        "plots/matrix_gap_width.png": _histogram(
            result.distributions["matrix_gap_width_px"], "Matrix gap width", "Gap width (px)", "#0ea5e9"
        ),
        "plots/core_spacing.png": _spacing_plot(result),
    }

    manifest = {
        name: {"bytes": len(content)} for name, content in sorted(files.items())
    }
    files["manifest.json"] = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")
    return files


def build_report_zip(result: AnalysisResult, source_name: str = "image") -> bytes:
    """Build a ZIP report for a completed analysis result."""
    files = build_report_files(result)
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        for name, content in sorted(files.items()):
            archive.writestr(name, content)
    return buffer.getvalue()


def write_report(result: AnalysisResult, path: str | Path, source_name: str = "image") -> Path:
    """Write a ZIP report to disk and return the final path."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(build_report_zip(result, source_name=source_name))
    return destination


def safe_report_name(source_name: str) -> str:
    """Return a filesystem-safe stem suitable for report filenames."""
    stem = Path(source_name).stem or "image"
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._")
    return cleaned or "image"
