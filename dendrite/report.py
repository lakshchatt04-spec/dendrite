from __future__ import annotations

import csv
import io
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Iterable
from zipfile import ZIP_DEFLATED, ZipFile

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from .analysis import AnalysisResult, to_png_bytes
from .calibration import (
    MORPHOLOGY_METRIC_KEYS,
    SUPPRESSED_DISTRIBUTIONS,
    QualityView,
    gated_features,
    gated_metrics,
    json_safe,
    quality_view,
)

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
uncertainty.json     Parameter-neighbourhood runs, median/IQR, and stability flags.
uncertainty.csv      Flat table of the same sensitivity data (only when requested).
settings.json        Exact analysis parameters used for this run.
quality.json         Quality flags, calibration uncertainty, and applied gates.
manifest.json        File sizes for everything in this report.
overlay.png          Original grayscale with dendrite mask, skeleton, and cores.
mask.png             Binary dendrite mask used for measurements.
corrected.png        Background-corrected intensity image used for thresholding.
plots/*.png          Area, morphology, branch, gap, and spacing charts.

Scope caveat
------------
This report is measurement-only. A nonzero dendrite-area measurement means
"the selected regions look like dendrites under these settings", not that the
alloy is classified as dendritic. v1 does not classify micrographs;
classification requires separate labelled data and acceptance criteria and is
not part of v1.

Units and conventions
---------------------
- Area fraction is an area fraction of the segmented 2D image. It is not a
  volume fraction unless a stereological assumption is stated separately.
- Values ending in _px or _px2 are in pixels or square pixels.
- Values ending in _um or _um2 use the supplied um_per_px calibration. They
  are blank when calibration is low-confidence or absent; pixels are retained.
- Perimeter counts foreground/background pixel edges and is therefore a digital
  approximation rather than a true Euclidean contour length.
- matrix_gap_width is twice the distance-transform value at background medial
  axis maxima. It is a matrix channel width, not a dendrite core spacing.
- nearest_core_spacing uses dendrite core points estimated from distance-transform
  maxima. voronoi_core_spacing keeps Voronoi neighbours whose ridge length is at
  least voronoi_dcrit times sqrt(image_area / core_count).
- density_pdas_px is sqrt(image_area / core_count) with a coefficient of 1.0.

Quality gates
-------------
quality_flags, calibration_uncertainty_pct, and quality_detail are reported in
quality.json and summary.csv. calibration_uncertainty_pct is the relative
scale-bar edge-reading uncertainty, 100 / scale_bar_px (capped at 100%).

- merged_saturated: branch width, matrix gap width, and all spacing metrics
  are nulled in summary.csv, features.csv, distributions.csv, and the API
  result. Their plots are replaced with a withheld notice.
- bar_contamination: a detected scale bar was not masked before segmentation;
  area and width measurements may be biased.
- calibration_low_confidence (or no high-confidence scale bar): every value in
  physical units is nulled; pixel values and dimensionless fractions remain.
  Plots that require physical units switch to pixel axes rather than publishing
  an uncalibrated number.

Parameter-neighbourhood uncertainty
-----------------------------------
When requested, uncertainty.json/csv record the declared parameter variants:
background method/radius, smoothing, threshold offset, and minimum feature size.
The reported median, q1 and q3 describe the spread of area fraction and feature
count across those variants. They are sensitivity diagnostics, not a confidence
interval, a measurement error, or a probability that the segmentation is wrong.
Gating is not applied to the diagnostic runs; each run carries its own
quality_flags, and unstable_variants names runs outside the stated tolerance.
"""


def _flatten(prefix: str, value: Any) -> Iterable[tuple[str, Any]]:
    if isinstance(value, dict):
        for key, nested in value.items():
            yield from _flatten(f"{prefix}.{key}", nested)
    else:
        yield prefix, value


def _csv_value(value: Any) -> Any:
    """Render nested quality metadata as a stable CSV cell."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return ",".join(str(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(json_safe(value), sort_keys=True)
    return value


def _csv_string(rows: list[list[Any]]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def _feature_csv(features: list[dict[str, Any]], view: QualityView) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=FEATURE_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for feature in gated_features(features, view):
        writer.writerow(feature)
    return buffer.getvalue().encode("utf-8")


def _summary_csv(result: AnalysisResult, view: QualityView) -> bytes:
    rows: list[list[Any]] = [["metric", "value"]]
    for metric, value in sorted(gated_metrics(result.metrics, view).items()):
        for flat_key, flat_value in _flatten(metric, value):
            rows.append([flat_key, _csv_value(flat_value)])
    rows.append(["otsu_threshold", result.otsu_threshold])
    rows.append(["applied_threshold", result.applied_threshold])
    rows.append(["quality_flags", _csv_value(view.flags)])
    rows.append(["calibration_uncertainty_pct", _csv_value(view.uncertainty_pct)])
    for key, value in _flatten("quality_detail", view.detail):
        rows.append([key, _csv_value(value)])
    return _csv_string(rows)


def _distributions_csv(result: AnalysisResult, view: QualityView) -> bytes:
    um_per_px = float(result.settings["um_per_px"])
    rows: list[list[Any]] = [["metric", "index", "value_px", "value_um"]]
    for name, values in result.distributions.items():
        suppressed = view.suppress_morphology and name in SUPPRESSED_DISTRIBUTIONS
        for index, value in enumerate(values):
            converted = None if view.withhold_physical else float(value) * um_per_px
            rows.append(
                [
                    name,
                    index,
                    "" if suppressed else value,
                    "" if suppressed else _csv_value(converted),
                ]
            )
    return _csv_string(rows)


def _uncertainty_json(uncertainty: Mapping[str, Any]) -> bytes:
    """Serialize the parameter-neighbourhood result without non-finite values."""
    return json.dumps(
        json_safe(uncertainty), indent=2, sort_keys=True, allow_nan=False
    ).encode("utf-8")


def _uncertainty_csv(uncertainty: Mapping[str, Any]) -> bytes:
    """Flatten neighbourhood runs and summary statistics into a CSV table."""
    rows: list[list[Any]] = [["section", "name", "detail", "value"]]
    rows.append(["meta", "baseline_variant", "", uncertainty.get("baseline_variant")])
    rows.append(
        [
            "meta",
            "unstable_variants",
            "",
            _csv_value(uncertainty.get("unstable_variants", [])),
        ]
    )
    for metric_name, stats in sorted(uncertainty.get("metrics", {}).items()):
        for stat_name, value in sorted(stats.items()):
            rows.append(["summary", metric_name, stat_name, _csv_value(value)])
    for flag_name, stats in sorted(uncertainty.get("flag_stability", {}).items()):
        for stat_name, value in sorted(stats.items()):
            rows.append(["flag_stability", flag_name, stat_name, _csv_value(value)])
    for run in uncertainty.get("runs", []):
        variant = run.get("variant", "")
        for name in ("area_fraction", "feature_count", "quality_flags"):
            rows.append(["variant", variant, name, _csv_value(run.get(name))])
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


def _withheld_plot(title: str, reason: str) -> bytes:
    """Render a placeholder instead of a plot whose data is gated."""
    figure, axis = plt.subplots(figsize=(6, 4))
    axis.text(0.5, 0.5, reason, ha="center", va="center", transform=axis.transAxes)
    axis.set_title(title)
    axis.set_xticks([])
    axis.set_yticks([])
    return _figure_png(figure)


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


def _feature_area_plot(result: AnalysisResult, view: QualityView) -> bytes:
    if view.withhold_physical:
        areas = [feature.get("area_px2") for feature in result.features]
        return _histogram(areas, "Dendrite feature areas", "Area (px^2)", "#f97316")
    areas = [feature.get("area_um2") for feature in result.features]
    return _histogram(areas, "Dendrite feature areas", "Area (um^2)", "#f97316")


def _spacing_plot(result: AnalysisResult, view: QualityView) -> bytes:
    if view.suppress_morphology:
        return _withheld_plot("Dendrite core spacing", "Withheld: merged_saturated")

    nearest = np.asarray(result.distributions["nearest_core_spacing_px"], dtype=float)
    voronoi = np.asarray(result.distributions["voronoi_core_spacing_px"], dtype=float)
    um_per_px = 1.0 if view.withhold_physical else float(result.settings["um_per_px"])
    unit = "px" if view.withhold_physical else "um"

    figure, axis = plt.subplots(figsize=(6, 4))
    if nearest.size:
        axis.hist(nearest * um_per_px, bins=15, alpha=0.6, label="Nearest core", color="#2563eb")
    if voronoi.size:
        axis.hist(voronoi * um_per_px, bins=15, alpha=0.6, label="Voronoi core", color="#16a34a")
    if not nearest.size and not voronoi.size:
        axis.text(0.5, 0.5, "No core spacing values", ha="center", va="center", transform=axis.transAxes)
    axis.set_title("Dendrite core spacing")
    axis.set_xlabel(f"Spacing ({unit})")
    axis.set_ylabel("Count")
    if nearest.size or voronoi.size:
        axis.legend()
    axis.grid(alpha=0.2)
    return _figure_png(figure)


def _quality_json(result: AnalysisResult, view: QualityView) -> bytes:
    payload = {
        "quality_flags": None if view.flags is None else list(view.flags),
        "calibration_uncertainty_pct": view.uncertainty_pct,
        "quality_detail": json_safe(view.detail),
        "gating": {
            "suppress_morphology": view.suppress_morphology,
            "withhold_physical_units": view.withhold_physical,
            "suppressed_metrics": [
                key for key in MORPHOLOGY_METRIC_KEYS if key in result.metrics
            ],
            "suppressed_distributions": [
                name for name in SUPPRESSED_DISTRIBUTIONS if name in result.distributions
            ],
        },
    }
    return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False).encode("utf-8")


def build_report_files(
    result: AnalysisResult,
    *,
    quality: QualityView | None = None,
    calibration: Mapping[str, Any] | None = None,
    uncertainty: Mapping[str, Any] | None = None,
) -> dict[str, bytes]:
    """Build all report artifacts in memory, keyed by relative file path.

    ``quality`` comes from the API job so the API and report apply the same
    gates. Standalone callers can pass raw ``calibration`` inputs instead.
    ``uncertainty`` is the opt-in parameter-neighbourhood result from
    ``analysis.neighbourhood_stability``.
    """
    view = quality if quality is not None else quality_view(result, calibration)
    corrected = np.asarray(result.corrected, dtype=np.float32)
    peak = float(np.max(corrected)) if corrected.size else 0.0
    corrected_display = corrected / peak if peak > 1e-6 else corrected

    branch_plot = (
        _withheld_plot("Branch width", "Withheld: merged_saturated")
        if view.suppress_morphology
        else _histogram(
            result.distributions["branch_width_px"],
            "Branch width",
            "Width (px)",
            "#8b5cf6",
        )
    )
    gap_plot = (
        _withheld_plot("Matrix gap width", "Withheld: merged_saturated")
        if view.suppress_morphology
        else _histogram(
            result.distributions["matrix_gap_width_px"],
            "Matrix gap width",
            "Gap width (px)",
            "#0ea5e9",
        )
    )

    files: dict[str, bytes] = {
        "README.txt": REPORT_NOTES.encode("utf-8"),
        "settings.json": json.dumps(result.settings, indent=2, sort_keys=True).encode("utf-8"),
        "summary.csv": _summary_csv(result, view),
        "features.csv": _feature_csv(result.features, view),
        "distributions.csv": _distributions_csv(result, view),
        "quality.json": _quality_json(result, view),
        "overlay.png": to_png_bytes(result.overlay),
        "mask.png": to_png_bytes((result.mask.astype(np.uint8) * 255)),
        "corrected.png": to_png_bytes(corrected_display),
        "plots/area_fraction.png": _area_plot(result),
        "plots/feature_areas.png": _feature_area_plot(result, view),
        "plots/branch_width.png": branch_plot,
        "plots/matrix_gap_width.png": gap_plot,
        "plots/core_spacing.png": _spacing_plot(result, view),
    }
    if uncertainty is not None:
        files["uncertainty.json"] = _uncertainty_json(uncertainty)
        files["uncertainty.csv"] = _uncertainty_csv(uncertainty)

    manifest = {
        name: {"bytes": len(content)} for name, content in sorted(files.items())
    }
    files["manifest.json"] = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")
    return files


def build_report_zip(
    result: AnalysisResult,
    source_name: str = "image",
    *,
    quality: QualityView | None = None,
    calibration: Mapping[str, Any] | None = None,
    uncertainty: Mapping[str, Any] | None = None,
) -> bytes:
    """Build a ZIP report for a completed analysis result."""
    files = build_report_files(
        result, quality=quality, calibration=calibration, uncertainty=uncertainty
    )
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        for name, content in sorted(files.items()):
            archive.writestr(name, content)
    return buffer.getvalue()


def write_report(
    result: AnalysisResult,
    path: str | Path,
    source_name: str = "image",
    *,
    quality: QualityView | None = None,
    calibration: Mapping[str, Any] | None = None,
) -> Path:
    """Write a ZIP report to disk and return the final path."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(
        build_report_zip(
            result, source_name=source_name, quality=quality, calibration=calibration
        )
    )
    return destination


def safe_report_name(source_name: str) -> str:
    """Return a filesystem-safe stem suitable for report filenames."""
    stem = Path(source_name).stem or "image"
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._")
    return cleaned or "image"
