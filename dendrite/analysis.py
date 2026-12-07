from __future__ import annotations

import copy
import io
import math
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import Voronoi, cKDTree

# Explicit limits keep a small JSON settings part (or a tiny compressed image)
# from turning into a multi-gigabyte allocation inside a worker thread.
MAX_IMAGE_PIXELS = 40_000_000
MAX_KERNEL_RADIUS_PX = 64
MAX_BACKGROUND_RADIUS_PX = 256
MAX_SMOOTHING_SIGMA_PX = 64
MAX_SEPARATION_PX = 64
MAX_GAP_PEAK_RADIUS_PX = 64
MAX_MIN_FEATURE_SIZE_PX = MAX_IMAGE_PIXELS
MAX_FILL_HOLE_PX = MAX_IMAGE_PIXELS
MAX_UM_PER_PX = 1_000_000.0
MAX_SCALE_BAR_PX = 1_000_000.0

# Quality gates. A field is merged/saturated when its segmented area fraction
# is above the threshold or it has at most three components: in that regime
# branch width, matrix gap, and spacing are artifacts of the merged mask.
MERGED_AREA_FRACTION_THRESHOLD = 0.9
MERGED_FEATURE_COUNT_THRESHOLD = 3
BASELINE_SATURATION_INVALID = "BASELINE_SATURATION_INVALID"
# A +/- 1 px edge reading on a bar of L px gives ~100/L % calibration error;
# a 50 px bar is therefore the shortest one meeting the 2% tolerance.
MIN_CALIBRATION_BAR_PX = 50.0
CALIBRATION_EDGE_ERROR_PX = 1.0

SUPPRESSED_MORPHOLOGY_METRICS = (
    "branch_width",
    "matrix_gap_width",
    "nearest_core_spacing",
    "voronoi_core_spacing",
    "density_pdas_px",
    "density_pdas_um",
)
SUPPRESSED_MORPHOLOGY_FEATURES = ("branch_width_px", "branch_width_um")
SUPPRESSED_MORPHOLOGY_DISTRIBUTIONS = (
    "branch_width_px",
    "matrix_gap_width_px",
    "nearest_core_spacing_px",
    "voronoi_core_spacing_px",
)
PHYSICAL_SUFFIXES = ("_um", "_um2", "_per_um")

QUALITY_FLAG_NAMES = (
    "merged_saturated",
    "bar_contamination",
    "calibration_low_confidence",
)

# The validated parameter neighbourhood from VALIDATION.md, minus bar_visible
# (the caller owns bar masking). It is exposed here so stability is measured
# with the same segmentation code that produces the reported metrics.
STABILITY_NEIGHBOURHOOD: tuple[tuple[str, dict[str, Any]], ...] = (
    ("baseline", {}),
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
)

STABILITY_TOLERANCE = {
    "area_fraction": 0.10,
    "feature_count": 0.20,
}

DEFAULTS: dict[str, Any] = {
    "polarity": "bright",
    "background_method": "rolling_ball",
    "background_radius_px": 30.0,
    "smoothing_sigma_px": 1.0,
    "threshold_offset": 0.0,
    "min_feature_size_px": 50,
    "fill_holes": True,
    # 0 keeps the historical unbounded fill. A positive value only fills
    # enclosed holes at most that many pixels, so large matrix cells enclosed
    # by a dendrite network stay open.
    "max_fill_hole_px": 0,
    "separation_px": 0,
    "connectivity": 2,
    "um_per_px": 1.0,
    "scale_bar_px": 0.0,
    "scale_bar_confidence": "none",
    "bar_masked": False,
    "voronoi_dcrit": 0.12,
    "gap_peak_radius_px": 3,
}

# The morphology settings held constant in the post-fix 28-image rerun and the
# 89-image expanded run. Polarity follows the imaging modality and calibration
# follows the scale bar, so those stay per image rather than in this preset.
VALIDATED_PRESET: dict[str, Any] = {
    "background_method": "rolling_ball",
    "background_radius_px": 30.0,
    "smoothing_sigma_px": 1.0,
    "threshold_offset": 0.0,
    "fill_holes": True,
    "max_fill_hole_px": 0,
    "separation_px": 0,
    "connectivity": 2,
    "min_feature_size_px": 50,
    "voronoi_dcrit": 0.12,
    "gap_peak_radius_px": 3,
}

# XCT slices from the MDF dendrite dataset have their own contrast. The
# validated rolling-ball path zero-inflates them (area ~5x the manual labels)
# and unbounded hole filling captures enclosed matrix cells (one ~346k-pixel
# hole, ~48% of the frame). This preset skips background subtraction and caps
# hole filling at noise scale so those matrix cells stay open. The cap is
# deliberately small: on the eight labelled XCT pairs, filling holes larger
# than ~100 px reduced Dice/IoU against the manual masks.
XCT_PRESET: dict[str, Any] = {
    "background_method": "none",
    "background_radius_px": 30.0,
    "smoothing_sigma_px": 1.0,
    "threshold_offset": 0.0,
    "fill_holes": True,
    "max_fill_hole_px": 100,
    "separation_px": 0,
    "connectivity": 2,
    "min_feature_size_px": 50,
    "voronoi_dcrit": 0.12,
    "gap_peak_radius_px": 3,
}


def _finite_float(value: Any, name: str) -> float:
    """Coerce a setting to a finite float, rejecting NaN and infinity."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number")
    return number


def _bounded_float(value: Any, name: str, low: float, high: float) -> float:
    number = _finite_float(value, name)
    if not low <= number <= high:
        raise ValueError(f"{name} must be between {low:g} and {high:g}")
    return number


def _bounded_int(value: Any, name: str, low: int, high: int) -> int:
    number = _bounded_float(value, name, low, high)
    if number != int(number):
        raise ValueError(f"{name} must be an integer")
    return int(number)


def _bounded_repr(value: Any, limit: int = 120) -> str:
    """Render one caller value without letting a hostile repr flood the log."""
    rendered = repr(value)
    if len(rendered) <= limit:
        return rendered
    return rendered[: limit - 3] + "..."


def _validate_baseline_saturation(value: Any) -> bool | None:
    """Accept only the explicit tri-state label, with no truthiness coercion."""
    if value is None or value is True or value is False:
        return value
    raise TypeError(
        f"{BASELINE_SATURATION_INVALID}: analyze_image baseline_saturation must "
        f"be None, True, or False; received {_bounded_repr(value)}; fix: pass "
        "baseline_saturation=None to derive it from the baseline; see "
        "API.md#baseline_saturation"
    )


def derive_baseline_saturation(result: Any) -> bool:
    """Derive the inherited saturation label from one baseline result.

    This is the single source of the signed-off threshold rule. It accepts an
    ``AnalysisResult`` or a metrics mapping so harnesses and presentation gates
    can call it without duplicating the derivation. Missing metrics count as
    "not saturated" so partial fallback payloads stay usable.
    """
    metrics = getattr(result, "metrics", result)
    if not isinstance(metrics, Mapping):
        raise TypeError("derive_baseline_saturation expects an AnalysisResult or metrics mapping")
    area_fraction = metrics.get("dendrite_area_fraction")
    feature_count = metrics.get("feature_count")
    area_above = (
        area_fraction is not None
        and float(area_fraction) > MERGED_AREA_FRACTION_THRESHOLD
    )
    count_at_or_below = (
        feature_count is not None
        and float(feature_count) <= MERGED_FEATURE_COUNT_THRESHOLD
    )
    return bool(area_above or count_at_or_below)


def _is_physical_field(name: str) -> bool:
    """Return True for metric/field names that depend on um_per_px."""
    return name.endswith(PHYSICAL_SUFFIXES)


def assess_quality(
    *,
    area_fraction: float,
    feature_count: int,
    scale_bar_px: float,
    scale_bar_confidence: str,
    bar_masked: bool,
    baseline_saturation: bool | None = None,
) -> tuple[list[str], float | None, dict[str, Any]]:
    """Compute the shared quality flags, calibration uncertainty, and detail.

    ``quality_flags`` is deliberately limited to the three contract flags so
    that API and report consumers can switch on a stable vocabulary. Anything
    more nuanced lives in ``quality_detail``.
    """
    flags: list[str] = []
    detail: dict[str, Any] = {
        "area_fraction": float(area_fraction),
        "feature_count": int(feature_count),
        "merged_thresholds": {
            "area_fraction_above": MERGED_AREA_FRACTION_THRESHOLD,
            "feature_count_at_or_below": MERGED_FEATURE_COUNT_THRESHOLD,
        },
        "scale_bar_px": float(scale_bar_px) if scale_bar_px > 0 else None,
        "scale_bar_confidence": str(scale_bar_confidence),
        "bar_masked": bool(bar_masked),
        "propagated_saturation": baseline_saturation is True,
        "saturation_reason": "none",
        "suppressed_metrics": [],
        "suppressed_fields": {
            "metrics": [],
            "features": [],
            "distributions": [],
        },
        "physical_units_withheld": False,
    }

    criteria_metrics = {
        "dendrite_area_fraction": area_fraction,
        "feature_count": feature_count,
    }
    areas_above = area_fraction > MERGED_AREA_FRACTION_THRESHOLD
    features_at_or_below = feature_count <= MERGED_FEATURE_COUNT_THRESHOLD
    direct_saturation = derive_baseline_saturation(criteria_metrics)
    inherited_saturation = baseline_saturation is True
    detail["merged_criteria"] = {
        "area_fraction_above": bool(areas_above),
        "feature_count_at_or_below": bool(features_at_or_below),
        "inherited_saturation": inherited_saturation,
    }
    if direct_saturation:
        detail["saturation_reason"] = "direct_threshold"
    elif inherited_saturation:
        detail["saturation_reason"] = "propagated_saturation"
    if direct_saturation or inherited_saturation:
        flags.append("merged_saturated")
        detail["suppressed_metrics"] = list(SUPPRESSED_MORPHOLOGY_METRICS)
        detail["suppressed_fields"]["metrics"] = list(SUPPRESSED_MORPHOLOGY_METRICS)
        detail["suppressed_fields"]["features"] = list(SUPPRESSED_MORPHOLOGY_FEATURES)
        detail["suppressed_fields"]["distributions"] = list(
            SUPPRESSED_MORPHOLOGY_DISTRIBUTIONS
        )

    bar_visible = scale_bar_confidence != "none"
    detail["bar_visible"] = bool(bar_visible)
    if bar_visible and not bar_masked:
        flags.append("bar_contamination")

    bar_length_known = scale_bar_px > 0
    uncertainty: float | None = None
    if bar_length_known:
        uncertainty = min(
            100.0, 100.0 * CALIBRATION_EDGE_ERROR_PX / float(scale_bar_px)
        )
    detail["calibration_uncertainty_basis"] = (
        "+/-1 px edge reading / scale_bar_px" if uncertainty is not None else None
    )
    detail["bar_length_meets_50px"] = bool(scale_bar_px >= MIN_CALIBRATION_BAR_PX)
    calibration_trusted = (
        scale_bar_confidence == "high" and detail["bar_length_meets_50px"]
    )
    detail["calibration_meets_2pct"] = bool(
        calibration_trusted and uncertainty is not None and uncertainty <= 2.0
    )
    if not calibration_trusted:
        flags.append("calibration_low_confidence")
        detail["physical_units_withheld"] = True

    return flags, uncertainty, detail


def apply_quality_gating(payload: dict[str, Any], detail: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a result dict with quality-gated fields nulled.

    Physical-unit fields are withheld when calibration is not trusted;
    morphology fields named in ``detail['suppressed_fields']`` are withheld on
    merged/saturated fields. Pixel-unit values stay available for QA.
    """
    gated = copy.deepcopy(payload)
    suppressed = detail.get("suppressed_fields", {})
    withhold_physical = bool(detail.get("physical_units_withheld"))

    def null_fields(row: dict[str, Any], names: tuple[str, ...] | list[str]) -> None:
        for name in names:
            if name not in row:
                continue
            value = row[name]
            # Keep nested summary schemas stable: branch_width.mean_px etc.
            row[name] = (
                {nested: None for nested in value}
                if isinstance(value, dict)
                else None
            )

    if withhold_physical:
        for section in ("metrics", "features", "distributions"):
            container = gated.get(section)
            if isinstance(container, dict):
                for key in list(container):
                    value = container[key]
                    if _is_physical_field(key):
                        container[key] = None
                    elif isinstance(value, dict):
                        container[key] = {
                            nested: (
                                None if _is_physical_field(nested) else nested_value
                            )
                            for nested, nested_value in value.items()
                        }
            elif isinstance(container, list):
                for item in container:
                    if isinstance(item, dict):
                        for key in list(item):
                            if _is_physical_field(key):
                                item[key] = None

    for section, names in suppressed.items():
        container = gated.get(section)
        if isinstance(container, dict):
            null_fields(container, names)
        elif isinstance(container, list):
            for item in container:
                if isinstance(item, dict):
                    null_fields(item, names)
    return gated


@dataclass
class AnalysisResult:
    """Structured output of one dendrite image analysis."""

    metrics: dict[str, Any]
    features: list[dict[str, Any]]
    distributions: dict[str, list[float]]
    settings: dict[str, Any]
    mask: np.ndarray
    skeleton: np.ndarray
    core_points: np.ndarray
    background: np.ndarray
    corrected: np.ndarray
    overlay: np.ndarray
    otsu_threshold: float
    applied_threshold: float
    # None means no calibration metadata was supplied to the core; presentation
    # layers then derive the flags from their own calibration inputs.
    quality_flags: list[str] | None
    calibration_uncertainty_pct: float | None
    quality_detail: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-serializable part of the result, including QA fields."""
        return {
            "metrics": self.metrics,
            "features": self.features,
            "distributions": self.distributions,
            "settings": self.settings,
            "otsu_threshold": self.otsu_threshold,
            "applied_threshold": self.applied_threshold,
            "quality_flags": (
                None if self.quality_flags is None else list(self.quality_flags)
            ),
            "calibration_uncertainty_pct": self.calibration_uncertainty_pct,
            "quality_detail": self.quality_detail,
        }

    def gated_dict(self) -> dict[str, Any]:
        """Return the serializable result with quality-gated fields nulled."""
        return apply_quality_gating(self.to_dict(), self.quality_detail)


def load_image(
    source: str | os.PathLike[str] | bytes | bytearray | Image.Image | np.ndarray,
) -> np.ndarray:
    """Load an image as a float grayscale array in the range [0, 1]."""
    if isinstance(source, Image.Image):
        array = np.asarray(source.convert("L"))
    elif isinstance(source, (str, os.PathLike)):
        with Image.open(Path(source)) as image:
            array = np.asarray(image.convert("L"))
    elif isinstance(source, (bytes, bytearray)):
        with Image.open(io.BytesIO(bytes(source))) as image:
            array = np.asarray(image.convert("L"))
    else:
        array = np.asarray(source)

    if array.ndim not in (2, 3):
        raise ValueError(f"Expected a 2D or 3D image, got shape {array.shape}")

    original_dtype = array.dtype
    if array.ndim == 3:
        if array.shape[-1] >= 3:
            rgb = array[..., :3].astype(np.float32)
            gray = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
        else:
            gray = array[..., 0].astype(np.float32)
    else:
        gray = array.astype(np.float32)

    if np.issubdtype(original_dtype, np.integer):
        gray = gray / float(np.iinfo(original_dtype).max)
    elif float(np.max(gray, initial=0.0)) > 1.0:
        gray = gray / 255.0

    normalized = np.clip(gray, 0.0, 1.0).astype(np.float32)
    if normalized.size > MAX_IMAGE_PIXELS:
        raise ValueError(
            f"Image has {normalized.size} pixels; the limit is {MAX_IMAGE_PIXELS}"
        )
    if not np.isfinite(normalized).all():
        raise ValueError("Image contains non-finite pixel values")
    return normalized


def _disk(radius_px: float) -> np.ndarray:
    radius = int(
        max(1, min(round(_finite_float(radius_px, "radius_px")), MAX_KERNEL_RADIUS_PX))
    )
    y, x = np.ogrid[-radius : radius + 1, -radius : radius + 1]
    return (x * x + y * y) <= radius * radius


def estimate_background(
    image: np.ndarray,
    method: str = "rolling_ball",
    radius_px: float = 30.0,
) -> np.ndarray:
    """Estimate a smooth background from an oriented grayscale image.

    ``rolling_ball`` uses a disk-shaped grayscale opening, following the
    metallography application of Rodrigues & Militzer (2020). Large images are
    processed at reduced resolution to keep the opening practical.
    """
    if method == "none":
        return np.zeros_like(image, dtype=np.float32)

    if method == "gaussian":
        sigma = max(float(radius_px) / 2.0, 0.5)
        return ndi.gaussian_filter(image, sigma=sigma, mode="nearest").astype(np.float32)

    if method != "rolling_ball":
        raise ValueError(f"Unknown background method: {method!r}")

    radius = int(max(1, min(round(radius_px), 64)))
    max_dimension = max(image.shape)
    factor = max(1, int(math.ceil(max_dimension / 1024)))

    if factor == 1:
        return ndi.grey_opening(image, footprint=_disk(radius), mode="nearest").astype(
            np.float32
        )

    small = image[::factor, ::factor]
    small_radius = max(1, round(radius / factor))
    small_background = ndi.grey_opening(
        small, footprint=_disk(small_radius), mode="nearest"
    )
    zoom = (
        image.shape[0] / small_background.shape[0],
        image.shape[1] / small_background.shape[1],
    )
    background = ndi.zoom(small_background, zoom=zoom, order=1)
    return np.clip(background, 0.0, 1.0).astype(np.float32)


def otsu_threshold(values: np.ndarray) -> float:
    """Compute Otsu's threshold on a float image with 256 histogram bins."""
    flat = np.asarray(values, dtype=np.float32).ravel()
    if flat.size == 0:
        return 0.0

    low = float(np.min(flat))
    high = float(np.max(flat))
    if not np.isfinite(low) or not np.isfinite(high):
        return 0.0
    if high - low < 1e-6:
        return high + 1e-6

    counts, edges = np.histogram(flat, bins=256, range=(low, high))
    if np.count_nonzero(counts) <= 1:
        return high + 1e-6

    centers = (edges[:-1] + edges[1:]) / 2.0
    probabilities = counts.astype(np.float64) / counts.sum()
    cumulative = np.cumsum(probabilities)
    cumulative_mean = np.cumsum(probabilities * centers)

    total_mean = cumulative_mean[-1]
    background_weight = cumulative
    foreground_weight = 1.0 - background_weight

    valid_background = background_weight > 0
    valid_foreground = foreground_weight > 0
    mean_background = np.divide(
        cumulative_mean,
        background_weight,
        out=np.zeros_like(cumulative_mean),
        where=valid_background,
    )
    mean_foreground = np.divide(
        total_mean - cumulative_mean,
        foreground_weight,
        out=np.zeros_like(cumulative_mean),
        where=valid_foreground,
    )

    between_class = (
        background_weight
        * foreground_weight
        * (mean_background - mean_foreground) ** 2
    )
    return float(centers[int(np.argmax(between_class))])


def _remove_small_objects(
    mask: np.ndarray,
    min_size: int,
    structure: np.ndarray,
) -> np.ndarray:
    if min_size <= 1:
        return mask
    labels, count = ndi.label(mask, structure=structure)
    if count == 0:
        return mask
    sizes = np.bincount(labels.ravel())
    keep = sizes >= int(min_size)
    keep[0] = False
    return keep[labels]


def _fill_holes(mask: np.ndarray, max_hole_px: int = 0) -> np.ndarray:
    """Fill enclosed holes, optionally capped by hole area.

    ``max_hole_px == 0`` returns ``binary_fill_holes`` unchanged, preserving the
    historical unbounded behaviour. A positive cap fills only holes whose area
    is at most ``max_hole_px``; larger enclosed regions (for example matrix
    cells enclosed by a dendrite network) are left open.
    """
    filled = ndi.binary_fill_holes(mask)
    if max_hole_px <= 0:
        return filled
    holes = filled & ~mask
    if not holes.any():
        return mask
    labels, count = ndi.label(holes)
    if count == 0:
        return mask
    sizes = np.bincount(labels.ravel())
    keep = sizes <= int(max_hole_px)
    keep[0] = False
    return mask | keep[labels]


def _neighbor_values(padded: np.ndarray) -> list[np.ndarray]:
    """Return neighbors P2..P9 for a one-pixel-padded image."""
    return [
        padded[:-2, 1:-1],  # P2 north
        padded[:-2, 2:],  # P3 north-east
        padded[1:-1, 2:],  # P4 east
        padded[2:, 2:],  # P5 south-east
        padded[2:, 1:-1],  # P6 south
        padded[2:, :-2],  # P7 south-west
        padded[1:-1, :-2],  # P8 west
        padded[:-2, :-2],  # P9 north-west
    ]


def zhang_suen_thinning(binary: np.ndarray, max_iterations: int = 1000) -> np.ndarray:
    """Reduce a binary mask to a one-pixel centreline using Zhang-Suen thinning."""
    if not np.any(binary):
        return np.zeros_like(binary, dtype=bool)

    pixels = np.pad(binary.astype(np.uint8), 1, mode="constant", constant_values=0)
    center = pixels[1:-1, 1:-1]

    for _ in range(max_iterations):
        changed = False

        for step in (1, 2):
            neighbors = _neighbor_values(pixels)
            neighbor_count = sum(neighbors)
            transitions = np.zeros_like(center, dtype=np.uint8)
            for index in range(8):
                transitions += (neighbors[index] == 0) & (
                    neighbors[(index + 1) % 8] == 1
                )

            eligible = (
                (center == 1)
                & (neighbor_count >= 2)
                & (neighbor_count <= 6)
                & (transitions == 1)
            )

            if step == 1:
                eligible &= (neighbors[0] * neighbors[2] * neighbors[4]) == 0
                eligible &= (neighbors[2] * neighbors[4] * neighbors[6]) == 0
            else:
                eligible &= (neighbors[0] * neighbors[2] * neighbors[6]) == 0
                eligible &= (neighbors[0] * neighbors[4] * neighbors[6]) == 0

            if np.any(eligible):
                center[eligible] = 0
                changed = True

        if not changed:
            break

    return center.astype(bool)


def _neighbor_count(binary: np.ndarray) -> np.ndarray:
    padded = np.pad(binary, 1, mode="constant", constant_values=False)
    neighbors = _neighbor_values(padded)
    return sum(neighbors).astype(np.int16)


def _boundary_edge_counts(labels: np.ndarray) -> np.ndarray:
    """Count foreground-background and foreground-foreground pixel edges."""
    if labels.size == 0 or labels.max() == 0:
        return np.zeros(1, dtype=np.int64)

    padded = np.pad(labels, 1, mode="constant", constant_values=-1)
    neighbors = [
        padded[:-2, 1:-1],
        padded[2:, 1:-1],
        padded[1:-1, :-2],
        padded[1:-1, 2:],
    ]
    boundary = np.zeros(labels.shape, dtype=bool)
    for neighbor in neighbors:
        boundary |= labels != neighbor

    return np.bincount(labels[boundary], minlength=int(labels.max()) + 1)


def _gap_widths(mask: np.ndarray, structure: np.ndarray, peak_radius_px: int) -> list[float]:
    if not np.any(mask) or np.all(mask):
        return []

    distance = ndi.distance_transform_edt(~mask).astype(np.float32)
    distance[0, :] = 0.0
    distance[-1, :] = 0.0
    distance[:, 0] = 0.0
    distance[:, -1] = 0.0

    size = 2 * max(1, int(peak_radius_px)) + 1
    local_max = ndi.maximum_filter(distance, size=size, mode="constant", cval=0.0)
    peaks = (distance == local_max) & (distance > 0)

    peak_labels, count = ndi.label(peaks, structure=structure)
    if count == 0:
        return []

    # One linear pass instead of allocating a full-size boolean mask per peak.
    peak_maxima = np.zeros(count + 1, dtype=np.float32)
    np.maximum.at(peak_maxima, peak_labels[peaks], distance[peaks])
    return [2.0 * float(value) for value in peak_maxima[1:] if value > 0.0]


def _spacing_metrics(
    core_points: np.ndarray,
    image_shape: tuple[int, int],
    um_per_px: float,
    voronoi_dcrit: float,
) -> tuple[list[float], list[float], float | None]:
    points = np.asarray(core_points, dtype=np.float64)
    count = points.shape[0]
    if count == 0:
        return [], [], None

    image_area = float(image_shape[0] * image_shape[1])
    density_pdas_px = math.sqrt(image_area / count)

    nearest_px: list[float] = []
    voronoi_px: list[float] = []

    if count >= 2:
        # cKDTree is O(N log N) in time and O(N) in memory; the previous
        # all-pairs matrix was O(N^2) in both.
        tree = cKDTree(points)
        nearest_px = [float(value) for value in tree.query(points, k=2)[0][:, 1]]

    if count >= 4:
        try:
            # Voronoi expects (x, y); our core points are stored as (row, col).
            voronoi = Voronoi(points[:, ::-1])
            scale = density_pdas_px
            for (left, right), vertices in zip(
                voronoi.ridge_points, voronoi.ridge_vertices
            ):
                if any(vertex < 0 for vertex in vertices):
                    continue
                ends = voronoi.vertices[vertices]
                ridge_length = float(np.linalg.norm(ends[0] - ends[1]))
                if ridge_length < voronoi_dcrit * scale:
                    continue
                separation = float(np.linalg.norm(points[left] - points[right]))
                voronoi_px.append(separation)
        except Exception:
            # Degenerate core layouts can make Qhull fail. Nearest-neighbour
            # spacing is still available in that case.
            voronoi_px = []

    return nearest_px, voronoi_px, density_pdas_px


def _summary(values_px: list[float] | np.ndarray, um_per_px: float) -> dict[str, Any]:
    values = np.asarray(values_px, dtype=np.float64)
    values = values[np.isfinite(values)]
    keys = [
        "count",
        "mean_px",
        "median_px",
        "std_px",
        "min_px",
        "max_px",
        "mean_um",
        "median_um",
        "std_um",
        "min_um",
        "max_um",
    ]
    if values.size == 0:
        return {key: (0 if key == "count" else None) for key in keys}

    return {
        "count": int(values.size),
        "mean_px": float(np.mean(values)),
        "median_px": float(np.median(values)),
        "std_px": float(np.std(values)),
        "min_px": float(np.min(values)),
        "max_px": float(np.max(values)),
        "mean_um": float(np.mean(values)) * um_per_px,
        "median_um": float(np.median(values)) * um_per_px,
        "std_um": float(np.std(values)) * um_per_px,
        "min_um": float(np.min(values)) * um_per_px,
        "max_um": float(np.max(values)) * um_per_px,
    }


def render_overlay(
    gray: np.ndarray,
    mask: np.ndarray,
    skeleton: np.ndarray | None = None,
    core_points: np.ndarray | None = None,
) -> np.ndarray:
    """Render an RGB overlay: dendrite regions red, skeleton green, cores yellow."""
    base = np.repeat(np.clip(gray, 0.0, 1.0)[..., None], 3, axis=2)
    output = base.copy()

    if np.any(mask):
        tint = np.array([1.0, 0.18, 0.10], dtype=np.float32)
        output[mask] = 0.45 * base[mask] + 0.55 * tint

    if skeleton is not None and np.any(skeleton):
        output[skeleton] = np.array([0.05, 1.0, 0.25], dtype=np.float32)

    if core_points is not None and len(core_points):
        centers = np.rint(np.asarray(core_points, dtype=np.float64)).astype(int)
        rows = np.clip(centers[:, 0], 0, output.shape[0] - 1)
        columns = np.clip(centers[:, 1], 0, output.shape[1] - 1)
        for row_offset in (-1, 0, 1):
            for column_offset in (-1, 0, 1):
                output[
                    np.clip(rows + row_offset, 0, output.shape[0] - 1),
                    np.clip(columns + column_offset, 0, output.shape[1] - 1),
                ] = [1.0, 1.0, 0.0]

    return (np.clip(output, 0.0, 1.0) * 255).astype(np.uint8)


def to_png_bytes(image: np.ndarray) -> bytes:
    """Encode an RGB or grayscale array as PNG bytes."""
    array = np.asarray(image)
    if array.dtype != np.uint8:
        if np.issubdtype(array.dtype, np.floating):
            array = np.clip(array, 0.0, 1.0) * 255.0
        else:
            array = np.clip(array, 0, 255)
        array = array.astype(np.uint8)

    buffer = io.BytesIO()
    Image.fromarray(array).save(buffer, format="PNG")
    return buffer.getvalue()


def _validate_settings(overrides: dict[str, Any] | None) -> dict[str, Any]:
    settings = dict(DEFAULTS)
    if overrides:
        if not isinstance(overrides, dict):
            raise ValueError("settings must be a JSON object")
        unknown = set(overrides) - set(DEFAULTS)
        if unknown:
            raise ValueError(f"Unknown analysis settings: {sorted(unknown)}")
        settings.update(overrides)

    if settings["polarity"] not in {"bright", "dark"}:
        raise ValueError("polarity must be 'bright' or 'dark'")
    if settings["background_method"] not in {"none", "gaussian", "rolling_ball"}:
        raise ValueError("background_method must be 'none', 'gaussian', or 'rolling_ball'")
    if settings["scale_bar_confidence"] not in {"high", "low", "none"}:
        raise ValueError("scale_bar_confidence must be 'high', 'low', or 'none'")
    for boolean_setting in ("fill_holes", "bar_masked"):
        if not isinstance(settings[boolean_setting], bool):
            raise ValueError(f"{boolean_setting} must be a boolean")

    # Coerce once here so every downstream consumer sees plain, bounded,
    # finite Python numbers instead of re-parsing attacker-controlled values.
    settings["background_radius_px"] = _bounded_float(
        settings["background_radius_px"],
        "background_radius_px",
        0.0,
        MAX_BACKGROUND_RADIUS_PX,
    )
    settings["smoothing_sigma_px"] = _bounded_float(
        settings["smoothing_sigma_px"],
        "smoothing_sigma_px",
        0.0,
        MAX_SMOOTHING_SIGMA_PX,
    )
    settings["threshold_offset"] = _bounded_float(
        settings["threshold_offset"], "threshold_offset", -1.0, 1.0
    )
    settings["min_feature_size_px"] = _bounded_int(
        settings["min_feature_size_px"],
        "min_feature_size_px",
        0,
        MAX_MIN_FEATURE_SIZE_PX,
    )
    settings["max_fill_hole_px"] = _bounded_int(
        settings["max_fill_hole_px"],
        "max_fill_hole_px",
        0,
        MAX_FILL_HOLE_PX,
    )
    settings["separation_px"] = _bounded_int(
        settings["separation_px"], "separation_px", 0, MAX_SEPARATION_PX
    )
    settings["connectivity"] = _bounded_int(settings["connectivity"], "connectivity", 1, 2)
    settings["um_per_px"] = _bounded_float(
        settings["um_per_px"], "um_per_px", 1e-9, MAX_UM_PER_PX
    )
    # Zero means "not supplied": a bar length is required to trust calibration.
    settings["scale_bar_px"] = _bounded_float(
        settings["scale_bar_px"], "scale_bar_px", 0.0, MAX_SCALE_BAR_PX
    )
    settings["voronoi_dcrit"] = _bounded_float(
        settings["voronoi_dcrit"], "voronoi_dcrit", 0.0, 1.0
    )
    settings["gap_peak_radius_px"] = _bounded_int(
        settings["gap_peak_radius_px"],
        "gap_peak_radius_px",
        0,
        MAX_GAP_PEAK_RADIUS_PX,
    )

    return settings


def validate_settings(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate and fill in analysis settings."""
    return _validate_settings(overrides)


def analyze_image(
    image: str | os.PathLike[str] | bytes | bytearray | Image.Image | np.ndarray,
    *,
    baseline_saturation: bool | None = None,
    **overrides: Any,
) -> AnalysisResult:
    """Segment a dendrite image and compute area, branch, gap, and spacing metrics.

    ``baseline_saturation`` is an explicit Python-only diagnostic label. It is
    validated before image loading and never becomes an analysis setting.
    """
    baseline_saturation = _validate_baseline_saturation(baseline_saturation)
    settings = _validate_settings(overrides)
    gray = load_image(image)

    oriented = gray if settings["polarity"] == "bright" else 1.0 - gray
    background = estimate_background(
        oriented,
        method=settings["background_method"],
        radius_px=float(settings["background_radius_px"]),
    )
    corrected = np.clip(oriented - background, 0.0, None).astype(np.float32)

    sigma = float(settings["smoothing_sigma_px"])
    smoothed = (
        ndi.gaussian_filter(corrected, sigma=sigma, mode="nearest")
        if sigma > 0
        else corrected
    )

    otsu = otsu_threshold(smoothed)
    # Scale the offset by Otsu's own class separation, not by the full intensity
    # range. A few illumination outliers or speckles otherwise inflate the
    # range and move the threshold (and area fraction) by >10% for a +/-0.05
    # offset. Class contrast is the physically relevant threshold scale.
    foreground = smoothed[smoothed >= otsu]
    background_values = smoothed[smoothed < otsu]
    if foreground.size and background_values.size:
        threshold_scale = max(
            float(np.mean(foreground) - np.mean(background_values)), 1e-6
        )
    else:
        threshold_scale = max(
            float(np.max(smoothed) - np.min(smoothed)), 1e-6
        )
    applied = otsu + float(settings["threshold_offset"]) * threshold_scale
    mask = smoothed >= applied

    if settings["fill_holes"]:
        mask = _fill_holes(mask, int(settings["max_fill_hole_px"]))

    structure = ndi.generate_binary_structure(2, int(settings["connectivity"]))
    mask = _remove_small_objects(mask, int(settings["min_feature_size_px"]), structure)

    separation = int(settings["separation_px"])
    if separation > 0:
        mask = ndi.binary_erosion(
            mask,
            structure=_disk(separation),
            border_value=0,
        )
        mask = _remove_small_objects(
            mask, int(settings["min_feature_size_px"]), structure
        )

    labels, feature_count = ndi.label(mask, structure=structure)
    skeleton = zhang_suen_thinning(mask)
    skeleton_neighbors = _neighbor_count(skeleton)
    foreground_distance = ndi.distance_transform_edt(mask).astype(np.float32)
    boundary_edges = _boundary_edge_counts(labels)
    objects = ndi.find_objects(labels)

    um_per_px = float(settings["um_per_px"])
    area_scale = um_per_px * um_per_px

    features: list[dict[str, Any]] = []
    core_points: list[tuple[float, float]] = []
    branch_widths_px: list[float] = []
    # A single indexed call avoids rescanning the full image once per feature.
    centroids = (
        ndi.center_of_mass(mask, labels, list(range(1, feature_count + 1)))
        if feature_count
        else []
    )

    for label_id in range(1, feature_count + 1):
        region = objects[label_id - 1]
        component = labels[region] == label_id
        component_skeleton = skeleton[region] & component
        skeleton_region = skeleton_neighbors[region]
        distance_region = foreground_distance[region]

        area_px = float(np.count_nonzero(component))
        centroid = centroids[label_id - 1]
        equivalent_diameter_px = 2.0 * math.sqrt(area_px / math.pi)

        distance_values = np.where(component, distance_region, -np.inf)
        core_index = int(np.argmax(distance_values))
        core_local_row, core_local_column = np.unravel_index(
            core_index, distance_values.shape
        )
        core_row = region[0].start + core_local_row
        core_column = region[1].start + core_local_column
        core_points.append((float(core_row), float(core_column)))

        interior = component_skeleton & (skeleton_region == 2)
        width_source = interior if np.any(interior) else component_skeleton
        if np.any(width_source):
            width_px = float(2.0 * np.median(distance_region[width_source]))
        else:
            width_px = 0.0
        branch_widths_px.append(width_px)

        skeleton_length_px = float(np.count_nonzero(component_skeleton))
        endpoint_count = int(np.count_nonzero(component_skeleton & (skeleton_region == 1)))
        junction_count = int(np.count_nonzero(component_skeleton & (skeleton_region >= 3)))

        features.append(
            {
                "label": label_id,
                "area_px2": area_px,
                "area_um2": area_px * area_scale,
                "equivalent_diameter_px": equivalent_diameter_px,
                "equivalent_diameter_um": equivalent_diameter_px * um_per_px,
                "perimeter_px": float(boundary_edges[label_id]),
                "perimeter_um": float(boundary_edges[label_id]) * um_per_px,
                "centroid_row_px": float(centroid[0]),
                "centroid_col_px": float(centroid[1]),
                "core_row_px": float(core_row),
                "core_col_px": float(core_column),
                "bbox_min_row": int(region[0].start),
                "bbox_max_row": int(region[0].stop - 1),
                "bbox_min_col": int(region[1].start),
                "bbox_max_col": int(region[1].stop - 1),
                "skeleton_length_px": skeleton_length_px,
                "skeleton_length_um": skeleton_length_px * um_per_px,
                "branch_width_px": width_px,
                "branch_width_um": width_px * um_per_px,
                "endpoint_count": endpoint_count,
                "junction_count": junction_count,
            }
        )

    core_array = (
        np.asarray(core_points, dtype=np.float64)
        if core_points
        else np.empty((0, 2), dtype=np.float64)
    )
    gap_widths_px = _gap_widths(
        mask, structure, int(settings["gap_peak_radius_px"])
    )
    nearest_px, voronoi_px, density_pdas_px = _spacing_metrics(
        core_array,
        gray.shape,
        um_per_px,
        float(settings["voronoi_dcrit"]),
    )

    total_skeleton_px = float(np.count_nonzero(skeleton))
    image_area_px = float(gray.shape[0] * gray.shape[1])
    dendrite_pixels = int(np.count_nonzero(mask))

    metrics: dict[str, Any] = {
        "image_height_px": int(gray.shape[0]),
        "image_width_px": int(gray.shape[1]),
        "image_area_px2": image_area_px,
        "image_area_um2": image_area_px * area_scale,
        "dendrite_pixels": dendrite_pixels,
        "dendrite_area_px2": float(dendrite_pixels),
        "dendrite_area_um2": float(dendrite_pixels) * area_scale,
        "dendrite_area_fraction": float(dendrite_pixels) / image_area_px,
        "matrix_area_fraction": 1.0 - float(dendrite_pixels) / image_area_px,
        "feature_count": int(feature_count),
        "total_skeleton_length_px": total_skeleton_px,
        "total_skeleton_length_um": total_skeleton_px * um_per_px,
        "branch_length_density_per_px": total_skeleton_px / image_area_px,
        "branch_length_density_per_um": total_skeleton_px / (image_area_px * area_scale),
        "endpoint_count": sum(feature["endpoint_count"] for feature in features),
        "junction_count": sum(feature["junction_count"] for feature in features),
        "branch_width": _summary(branch_widths_px, um_per_px),
        "matrix_gap_width": _summary(gap_widths_px, um_per_px),
        "nearest_core_spacing": _summary(nearest_px, um_per_px),
        "voronoi_core_spacing": _summary(voronoi_px, um_per_px),
        "density_pdas_px": density_pdas_px,
        "density_pdas_um": (
            None if density_pdas_px is None else density_pdas_px * um_per_px
        ),
    }

    distributions = {
        "branch_width_px": branch_widths_px,
        "matrix_gap_width_px": gap_widths_px,
        "nearest_core_spacing_px": nearest_px,
        "voronoi_core_spacing_px": voronoi_px,
    }

    quality_flags, calibration_uncertainty_pct, quality_detail = assess_quality(
        area_fraction=metrics["dendrite_area_fraction"],
        feature_count=feature_count,
        scale_bar_px=float(settings["scale_bar_px"]),
        scale_bar_confidence=str(settings["scale_bar_confidence"]),
        bar_masked=bool(settings["bar_masked"]),
        baseline_saturation=baseline_saturation,
    )
    quality_detail["threshold_offset_basis"] = "otsu_class_contrast"
    quality_detail["threshold_scale"] = float(threshold_scale)
    quality_detail["background_method"] = settings["background_method"]
    # Only rolling-ball correction is inside the validated preset; the other
    # methods stay available as diagnostics because they move topology.
    quality_detail["background_method_validated"] = bool(
        settings["background_method"] == "rolling_ball"
    )
    calibration_supplied = (
        settings["scale_bar_confidence"] != "none"
        or settings["scale_bar_px"] > 0
        or settings["bar_masked"]
    )
    if not calibration_supplied:
        quality_flags = None

    return AnalysisResult(
        metrics=metrics,
        features=features,
        distributions=distributions,
        settings=settings,
        mask=mask,
        skeleton=skeleton,
        core_points=core_array,
        background=background,
        corrected=corrected,
        overlay=render_overlay(gray, mask, skeleton, core_array),
        otsu_threshold=float(otsu),
        applied_threshold=float(applied),
        quality_flags=quality_flags,
        calibration_uncertainty_pct=calibration_uncertainty_pct,
        quality_detail=quality_detail,
    )


def neighbourhood_stability(
    image: str | os.PathLike[str] | bytes | bytearray | Image.Image | np.ndarray,
    *,
    primary_result: AnalysisResult | None = None,
    baseline_saturation: bool | None = None,
    **base_settings: Any,
) -> dict[str, Any]:
    """Run the declared parameter neighbourhood and summarise its stability.

    This is deliberately a separate, opt-in call: it re-runs segmentation once
    per variant, so it is meant for validation and for an explicit "show me the
    uncertainty" action, not for every upload. When ``primary_result`` is
    supplied, feature-count instability is written onto its ``quality_detail``
    before the caller applies presentation gates. The same inherited saturation
    label is passed to every variant.
    """
    if baseline_saturation is None and primary_result is not None:
        baseline_saturation = derive_baseline_saturation(primary_result)

    runs: list[dict[str, Any]] = []
    for name, overrides in STABILITY_NEIGHBOURHOOD:
        settings = dict(base_settings)
        settings.update(overrides)
        result = analyze_image(
            image,
            baseline_saturation=baseline_saturation,
            **settings,
        )
        runs.append(
            {
                "variant": name,
                "overrides": dict(overrides),
                "area_fraction": float(result.metrics["dendrite_area_fraction"]),
                "feature_count": int(result.metrics["feature_count"]),
                "quality_flags": list(result.quality_flags or []),
                "calibration_uncertainty_pct": result.calibration_uncertainty_pct,
            }
        )

    baseline = runs[0]
    metrics: dict[str, Any] = {}
    unstable_variants: set[str] = set()
    for key, tolerance in STABILITY_TOLERANCE.items():
        values = np.asarray([run[key] for run in runs], dtype=np.float64)
        reference = float(values[0])
        if abs(reference) < 1e-12:
            changes = np.full(values.shape, np.nan)
        else:
            changes = (values - reference) / reference
        finite_changes = changes[np.isfinite(changes)]
        max_change = float(np.max(np.abs(finite_changes))) if finite_changes.size else None
        metrics[key] = {
            "median": float(np.median(values)),
            "q1": float(np.percentile(values, 25)),
            "q3": float(np.percentile(values, 75)),
            "min": float(np.min(values)),
            "max": float(np.max(values)),
            "max_abs_relative_change": max_change,
            "tolerance": float(tolerance),
            "within_tolerance": bool(
                max_change is not None and max_change <= tolerance
            ),
        }
        for run, change in zip(runs[1:], changes[1:]):
            if np.isfinite(change) and abs(change) > tolerance:
                unstable_variants.add(run["variant"])

    detail = getattr(primary_result, "quality_detail", None)
    if primary_result is not None and isinstance(detail, dict):
        feature_stats = metrics["feature_count"]
        max_change = feature_stats["max_abs_relative_change"]
        tolerance = feature_stats["tolerance"]
        if max_change is not None and max_change > tolerance:
            detail["unstable_feature_count"] = True
            detail["unstable_feature_count_max_abs_relative_change"] = float(max_change)
        else:
            detail.pop("unstable_feature_count", None)
            detail.pop("unstable_feature_count_max_abs_relative_change", None)

    flag_stability: dict[str, Any] = {}
    for flag in QUALITY_FLAG_NAMES:
        flagged = [flag in run["quality_flags"] for run in runs]
        flag_stability[flag] = {
            "runs_flagged": int(sum(flagged)),
            "total_runs": len(runs),
            "stable": bool(all(flagged) or not any(flagged)),
        }

    return {
        "baseline_variant": baseline["variant"],
        "runs": runs,
        "metrics": metrics,
        "flag_stability": flag_stability,
        "unstable_variants": sorted(unstable_variants),
    }
