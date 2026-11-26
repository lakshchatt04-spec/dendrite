"""Frozen-math regression for ``baseline_saturation=None`` (D47).

The golden snapshot was captured from the pre-change analysis core at commit
``1aa8870``. Quality/gating changes must not alter the mask or any reported
segmentation/measurement number for the default, unlabelled path.
"""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path
from typing import Any

from dendrite.analysis import analyze_image
from dendrite.sample import synthetic_dendrite_image

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "frozen_math_baseline_none.json"

MASK_KEYS = (
    "dendrite_area_fraction",
    "matrix_area_fraction",
    "feature_count",
    "dendrite_pixels",
    "branch_width",
    "matrix_gap_width",
    "nearest_core_spacing",
    "voronoi_core_spacing",
    "density_pdas_px",
)
DIST_KEYS = (
    "branch_width_px",
    "matrix_gap_width_px",
    "nearest_core_spacing_px",
    "voronoi_core_spacing_px",
)


def plain(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    return float(value)


def snapshot(result: Any) -> dict[str, Any]:
    mask = result.mask
    return {
        "mask_sha256": hashlib.sha256(mask.tobytes()).hexdigest(),
        "mask_shape": list(mask.shape),
        "mask_dtype": str(mask.dtype),
        "metrics": {key: plain(result.metrics[key]) for key in MASK_KEYS},
        "distributions": {key: plain(result.distributions[key]) for key in DIST_KEYS},
    }


class FrozenMathTests(unittest.TestCase):
    def test_default_path_is_bit_identical_to_pre_change_core(self) -> None:
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        sample = fixture["sample"]
        image, _ = synthetic_dendrite_image(
            shape=tuple(sample["shape"]),
            seed=sample["seed"],
            width=sample["width"],
            spacing=sample["spacing"],
        )
        result = analyze_image(image, baseline_saturation=None, **fixture["settings"])

        self.assertEqual(snapshot(result), fixture["snapshot"])
        self.assertNotIn("baseline_saturation", result.settings)
        self.assertEqual(fixture["source_commit"], "1aa8870")


if __name__ == "__main__":
    unittest.main()
