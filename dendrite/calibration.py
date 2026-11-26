"""Calibration inputs, quality flags, and presentation-time quality gates.

The analysis core owns the scientific decisions: it computes
``quality_flags``, ``calibration_uncertainty_pct``, and ``quality_detail`` on
``AnalysisResult``. This module owns the *contract* around those fields:

* parsing and validating the four calibration inputs that accompany a run;
* serializing the fields into the API result; and
* applying the publish gates so that unusable metrics are nulled instead of
  being silently reported as measurements.

The gates are deliberately implemented here rather than in ``analysis.py`` or
``report.py`` so the API and the report bundle apply identical rules.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .analysis import (
    MERGED_AREA_FRACTION_THRESHOLD,
    MERGED_FEATURE_COUNT_THRESHOLD,
    derive_baseline_saturation,
)

CALIBRATION_KEYS = (
    "um_per_px",
    "scale_bar_px",
    "scale_bar_confidence",
    "bar_masked",
)

QUALITY_FLAGS = (
    "merged_saturated",
    "bar_contamination",
    "calibration_low_confidence",
)

MERGED_SATURATED = "merged_saturated"
BAR_CONTAMINATION = "bar_contamination"
CALIBRATION_LOW_CONFIDENCE = "calibration_low_confidence"

CONFIDENCES = ("high", "low", "none")

# Presentation gates mirror ACCEPTANCE.md: a bar shorter than 50 px cannot
# meet the 2% edge-reading tolerance. Merged/saturation thresholds have exactly
# one source in analysis.derive_baseline_saturation.
MIN_RELIABLE_BAR_PX = 50.0
MAX_UM_PER_PX = 1_000_000.0
MAX_SCALE_BAR_PX = 1_000_000.0

# Metrics suppressed outright on merged/saturated fields (px *and* um forms).
MORPHOLOGY_METRIC_KEYS = (
    "branch_width",
    "matrix_gap_width",
    "nearest_core_spacing",
    "voronoi_core_spacing",
    "density_pdas_px",
    "density_pdas_um",
)

# Raw distributions corresponding to the suppressed metric summaries.
SUPPRESSED_DISTRIBUTIONS = (
    "branch_width_px",
    "matrix_gap_width_px",
    "nearest_core_spacing_px",
    "voronoi_core_spacing_px",
)

PHYSICAL_SUFFIXES = ("_um", "_um2", "_per_um")

DEFAULT_CALIBRATION: dict[str, Any] = {
    "um_per_px": None,
    "scale_bar_px": None,
    "scale_bar_confidence": "none",
    "bar_masked": False,
}


def _finite_float(value: Any, name: str) -> float | None:
    """Return a finite float, or None for a missing/null value."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number")
    return number


def _positive_float(value: Any, name: str, high: float) -> float | None:
    number = _finite_float(value, name)
    if number is None:
        return None
    if not 0.0 < number <= high:
        raise ValueError(f"{name} must be between 0 and {high:g}")
    return number


def _as_bool(value: Any, name: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes", "on"}:
            return True
        if lowered in {"false", "0", "no", "off"}:
            return False
    raise ValueError(f"{name} must be a boolean")


def validate_calibration(values: Mapping[str, Any] | None) -> dict[str, Any]:
    """Normalize calibration inputs, raising ValueError for invalid values.

    Missing/null values are omitted so callers can distinguish "not supplied"
    from an explicit value. ``scale_bar_px`` and ``um_per_px`` may be supplied
    as strings (multipart form parts) or numbers (JSON settings).
    """
    if values is None:
        return {}
    if not isinstance(values, Mapping):
        raise ValueError("calibration inputs must be a mapping")

    result: dict[str, Any] = {}
    if "um_per_px" in values:
        number = _positive_float(values["um_per_px"], "um_per_px", MAX_UM_PER_PX)
        if number is not None:
            result["um_per_px"] = number

    if "scale_bar_px" in values:
        number = _positive_float(
            values["scale_bar_px"], "scale_bar_px", MAX_SCALE_BAR_PX
        )
        if number is not None:
            result["scale_bar_px"] = number

    if "scale_bar_confidence" in values:
        raw = values["scale_bar_confidence"]
        if raw is not None and (not isinstance(raw, str) or raw.strip()):
            confidence = str(raw).strip().lower()
            if confidence not in CONFIDENCES:
                raise ValueError(
                    "scale_bar_confidence must be 'high', 'low', or 'none'"
                )
            result["scale_bar_confidence"] = confidence

    if "bar_masked" in values:
        raw = values["bar_masked"]
        if raw is not None and (not isinstance(raw, str) or raw.strip()):
            result["bar_masked"] = _as_bool(raw, "bar_masked")

    return result


def parse_calibration(
    fields: Mapping[str, str],
    settings: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Read calibration inputs from multipart fields, falling back to settings.

    Dedicated form parts take precedence over the same key in the JSON settings
    part. This lets a UI send calibration metadata without having to duplicate
    it inside the analysis settings object.
    """
    raw: dict[str, Any] = {}
    if settings:
        for key in CALIBRATION_KEYS:
            if key in settings:
                raw[key] = settings[key]
    for key in CALIBRATION_KEYS:
        if key in fields:
            raw[key] = fields[key]
    return validate_calibration(raw)


def calibration_uncertainty_pct(scale_bar_px: Any) -> float | None:
    """Relative scale-bar calibration uncertainty for a +/-1 px edge reading.

    Returns ``100 / bar_length_px`` (capped at 100%), or None when no bar
    length is available.
    """
    bar_px = _finite_float(scale_bar_px, "scale_bar_px")
    if bar_px is None or bar_px <= 0.0:
        return None
    return min(100.0, 100.0 / bar_px)


def derive_quality_flags(
    calibration: Mapping[str, Any] | None,
    metrics: Mapping[str, Any] | None = None,
) -> list[str]:
    """Fallback flags for results produced before the core emits them.

    Once ``analysis.py`` supplies ``quality_flags``, those flags are
    authoritative and this function is not used for presentation.
    """
    cal = calibration or {}
    flags: list[str] = []

    confidence = str(cal.get("scale_bar_confidence", "none")).lower()
    bar_px = _finite_float(cal.get("scale_bar_px"), "scale_bar_px")
    um_per_px = _finite_float(cal.get("um_per_px"), "um_per_px")
    if (
        confidence != "high"
        or bar_px is None
        or bar_px < MIN_RELIABLE_BAR_PX
        or um_per_px is None
    ):
        flags.append(CALIBRATION_LOW_CONFIDENCE)

    if confidence != "none" and not _as_bool(cal.get("bar_masked", False), "bar_masked"):
        flags.append(BAR_CONTAMINATION)

    values = metrics or {}
    if derive_baseline_saturation(values):
        flags.append(MERGED_SATURATED)

    return flags


def _fallback_quality_detail(
    calibration: Mapping[str, Any],
    flags: list[str],
    uncertainty_pct: float | None,
) -> dict[str, Any]:
    cal = dict(calibration)
    confidence = str(cal.get("scale_bar_confidence", "none")).lower()
    return {
        "source": "presentation_fallback",
        "calibration": {
            "um_per_px": _finite_float(cal.get("um_per_px"), "um_per_px"),
            "scale_bar_px": _finite_float(cal.get("scale_bar_px"), "scale_bar_px"),
            "scale_bar_confidence": confidence,
            "bar_masked": _as_bool(cal.get("bar_masked", False), "bar_masked"),
        },
        "calibration_uncertainty_pct": uncertainty_pct,
        "thresholds": {
            "min_reliable_bar_px": MIN_RELIABLE_BAR_PX,
            "max_area_fraction": MERGED_AREA_FRACTION_THRESHOLD,
            "max_features": MERGED_FEATURE_COUNT_THRESHOLD,
        },
        "flags": list(flags),
    }


def _detail_suppresses_morphology(detail: Mapping[str, Any]) -> bool:
    """Recognize saturation recorded in core detail even without top-level flags."""
    if detail.get("propagated_saturation") is True:
        return True
    reason = detail.get("saturation_reason")
    return bool(reason) and str(reason) != "none"


@dataclass(frozen=True)
class QualityView:
    """Resolved quality metadata and the resulting publish gates."""

    flags: list[str] | None
    uncertainty_pct: float | None
    detail: dict[str, Any]
    suppress_morphology: bool
    withhold_physical: bool


def quality_view(
    result: Any,
    calibration: Mapping[str, Any] | None = None,
) -> QualityView:
    """Resolve an ``AnalysisResult`` plus calibration inputs into gate state.

    Flags emitted by the analysis core win. Missing fields fall back to the
    declared rules in this module so an older core cannot publish untrustworthy
    physical values.
    """
    cal = dict(calibration or {})
    metrics = getattr(result, "metrics", None)
    if not isinstance(metrics, Mapping):
        metrics = {}

    raw_flags = getattr(result, "quality_flags", None)
    if isinstance(raw_flags, (list, tuple, set)):
        flags: list[str] | None = [str(flag) for flag in raw_flags]
    elif not hasattr(result, "quality_flags"):
        # Older core: derive every flag from the inputs it could not emit.
        flags = derive_quality_flags(cal, metrics)
    elif raw_flags is None:
        # The current core uses None to mean "no calibration was supplied".
        # Keep that contract in the API/report; presentation calibration still
        # produces fallback flags when the caller supplied any.
        flags = derive_quality_flags(cal, metrics) if cal else None
    else:
        flags = [str(raw_flags)]

    has_uncertainty = hasattr(result, "calibration_uncertainty_pct")
    raw_uncertainty = getattr(result, "calibration_uncertainty_pct", None)
    uncertainty_pct = _finite_float(raw_uncertainty, "calibration_uncertainty_pct")
    if not has_uncertainty and uncertainty_pct is None:
        # Only fill this in for an older core that does not emit the field.
        # The analysis core's explicit None means "calibration not trusted".
        uncertainty_pct = calibration_uncertainty_pct(cal.get("scale_bar_px"))

    raw_detail = getattr(result, "quality_detail", None)
    if isinstance(raw_detail, Mapping):
        detail = dict(raw_detail)
    else:
        detail = _fallback_quality_detail(cal, flags or [], uncertainty_pct)

    active_flags = flags or []
    confidence = str(cal.get("scale_bar_confidence", "none")).lower()
    withhold_physical = (
        CALIBRATION_LOW_CONFIDENCE in active_flags
        or confidence == "none"
        or bool(detail.get("physical_units_withheld"))
    )
    # Saturation shown in quality_detail gates morphology even when the core
    # deliberately left quality_flags null because calibration was absent.
    suppress_morphology = (
        MERGED_SATURATED in active_flags
        or derive_baseline_saturation(metrics)
        or _detail_suppresses_morphology(detail)
    )

    return QualityView(
        flags=flags,
        uncertainty_pct=uncertainty_pct,
        detail=detail,
        suppress_morphology=suppress_morphology,
        withhold_physical=withhold_physical,
    )


def is_physical_key(key: str) -> bool:
    """True for metric/feature keys expressed in physical units."""
    return str(key).endswith(PHYSICAL_SUFFIXES)


def gated_metrics(metrics: Mapping[str, Any], view: QualityView) -> dict[str, Any]:
    """Return metrics with suppressed and withheld values set to None."""
    gated: dict[str, Any] = {}
    for key, value in metrics.items():
        if view.suppress_morphology and key in MORPHOLOGY_METRIC_KEYS:
            # Keep the nested schema stable: consumers still see
            # branch_width.mean_px etc., but every value is nulled.
            if isinstance(value, Mapping):
                gated[key] = {nested_key: None for nested_key in value}
            else:
                gated[key] = None
        elif isinstance(value, Mapping):
            gated[key] = {
                nested_key: (
                    None
                    if view.withhold_physical and is_physical_key(nested_key)
                    else nested_value
                )
                for nested_key, nested_value in value.items()
            }
        elif view.withhold_physical and is_physical_key(key):
            gated[key] = None
        else:
            gated[key] = value
    return gated


def gated_features(
    features: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    view: QualityView,
) -> list[dict[str, Any]]:
    """Return feature rows with unusable measurements nulled."""
    gated: list[dict[str, Any]] = []
    for feature in features:
        row = dict(feature)
        if view.suppress_morphology:
            row["branch_width_px"] = None
            row["branch_width_um"] = None
        if view.withhold_physical:
            for key in row:
                if is_physical_key(key):
                    row[key] = None
        gated.append(row)
    return gated


def gated_distributions(
    distributions: Mapping[str, Any],
    view: QualityView,
) -> dict[str, Any]:
    """Null the raw distributions whose summaries were suppressed."""
    return {
        name: (
            None
            if view.suppress_morphology and name in SUPPRESSED_DISTRIBUTIONS
            else value
        )
        for name, value in distributions.items()
    }


def json_safe(value: Any) -> Any:
    """Convert numpy values and non-finite floats into JSON-safe values."""
    if isinstance(value, Mapping):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if hasattr(value, "tolist") and not isinstance(value, (str, bytes)):
        return json_safe(value.tolist())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def apply_quality_gates(payload: dict[str, Any], view: QualityView) -> dict[str, Any]:
    """Return an API result payload with quality fields and gates applied."""
    gated = dict(payload)
    if "metrics" in gated and isinstance(gated["metrics"], Mapping):
        gated["metrics"] = gated_metrics(gated["metrics"], view)
    if "features" in gated and isinstance(gated["features"], list):
        gated["features"] = gated_features(gated["features"], view)
    if "distributions" in gated and isinstance(gated["distributions"], Mapping):
        gated["distributions"] = gated_distributions(gated["distributions"], view)
    gated["quality_flags"] = None if view.flags is None else list(view.flags)
    gated["calibration_uncertainty_pct"] = view.uncertainty_pct
    gated["quality_detail"] = json_safe(view.detail)
    return gated
