from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

import json

from dendrite.analysis import (
    BASELINE_SATURATION_INVALID,
    DEFAULTS,
    SUPPRESSED_MORPHOLOGY_METRICS,
    VALIDATED_PRESET,
    XCT_PRESET,
    _fill_holes,
    analyze_image,
    derive_baseline_saturation,
    neighbourhood_stability,
    validate_settings,
)
from dendrite.sample import (
    synthetic_band_sample,
    synthetic_core_array,
    synthetic_dendrite_image,
    synthetic_touching_branches,
)


def dice(left: np.ndarray, right: np.ndarray) -> float:
    left = np.asarray(left, dtype=bool)
    right = np.asarray(right, dtype=bool)
    denominator = left.sum() + right.sum()
    if denominator == 0:
        return 1.0
    return float(2.0 * np.logical_and(left, right).sum() / denominator)


def iou(left: np.ndarray, right: np.ndarray) -> float:
    left = np.asarray(left, dtype=bool)
    right = np.asarray(right, dtype=bool)
    union = np.logical_or(left, right).sum()
    if union == 0:
        return 1.0
    return float(np.logical_and(left, right).sum() / union)


class AnalysisTests(unittest.TestCase):
    def test_validated_preset_matches_default_morphology_settings(self) -> None:
        for key, value in VALIDATED_PRESET.items():
            self.assertIn(key, DEFAULTS)
            self.assertEqual(DEFAULTS[key], value)
            self.assertEqual(validate_settings(VALIDATED_PRESET)[key], value)
        self.assertNotIn("polarity", VALIDATED_PRESET)
        self.assertNotIn("um_per_px", VALIDATED_PRESET)

    def test_xct_preset_is_valid_and_bounded(self) -> None:
        self.assertEqual(XCT_PRESET["background_method"], "none")
        self.assertTrue(XCT_PRESET["fill_holes"])
        self.assertGreater(XCT_PRESET["max_fill_hole_px"], 0)
        settings = validate_settings(XCT_PRESET)
        for key, value in XCT_PRESET.items():
            self.assertEqual(settings[key], value)
        self.assertNotIn("polarity", XCT_PRESET)

    def test_max_fill_hole_px_defaults_to_unbounded(self) -> None:
        self.assertEqual(validate_settings()["max_fill_hole_px"], 0)
        self.assertEqual(
            validate_settings({"max_fill_hole_px": 250})["max_fill_hole_px"], 250
        )
        with self.assertRaises(ValueError):
            validate_settings({"max_fill_hole_px": -1})

    def test_capped_hole_fill_keeps_large_enclosed_regions_open(self) -> None:
        mask = np.zeros((30, 30), dtype=bool)
        mask[2:20, 2:20] = True
        mask[5:10, 5:10] = False  # 25-pixel hole
        mask[14:16, 14:16] = False  # 4-pixel hole

        unbounded = _fill_holes(mask, 0)
        self.assertTrue(unbounded[5:10, 5:10].all())
        self.assertTrue(unbounded[14:16, 14:16].all())

        capped = _fill_holes(mask, 9)
        self.assertFalse(capped[5:10, 5:10].any())
        self.assertTrue(capped[14:16, 14:16].all())
        # The cap never removes existing foreground.
        self.assertTrue(np.array_equal(capped & mask, mask))

    def test_clean_bright_dendrites_segment_well(self) -> None:
        image, truth = synthetic_dendrite_image(
            shape=(256, 256), seed=3, width=6, spacing=48
        )
        result = analyze_image(
            image,
            background_method="none",
            smoothing_sigma_px=0.8,
            min_feature_size_px=20,
        )

        self.assertGreater(dice(result.mask, truth), 0.90)
        self.assertGreater(iou(result.mask, truth), 0.82)
        self.assertGreater(result.metrics["feature_count"], 0)

    def test_dark_polarity_is_handled(self) -> None:
        image, truth = synthetic_dendrite_image(
            shape=(256, 256), seed=4, width=6, spacing=48, polarity="dark"
        )
        result = analyze_image(
            image,
            polarity="dark",
            background_method="none",
            smoothing_sigma_px=0.8,
            min_feature_size_px=20,
        )

        self.assertGreater(dice(result.mask, truth), 0.90)

    def test_background_correction_improves_uneven_illumination(self) -> None:
        image, truth = synthetic_dendrite_image(
            shape=(256, 256), seed=5, width=6, spacing=48, illumination=0.45
        )
        common = {
            "smoothing_sigma_px": 1.0,
            "min_feature_size_px": 20,
        }
        naive = analyze_image(image, background_method="none", **common)
        corrected = analyze_image(
            image,
            background_method="rolling_ball",
            background_radius_px=24,
            **common,
        )

        naive_score = dice(naive.mask, truth)
        corrected_score = dice(corrected.mask, truth)
        self.assertGreater(corrected_score, naive_score + 0.02)
        self.assertGreater(corrected_score, 0.85)

    def test_noise_and_small_speckles_are_removed(self) -> None:
        image, truth = synthetic_dendrite_image(
            shape=(256, 256),
            seed=6,
            width=6,
            spacing=48,
            noise=0.06,
            salt_pepper=0.02,
        )
        result = analyze_image(
            image,
            background_method="rolling_ball",
            background_radius_px=24,
            smoothing_sigma_px=1.0,
            min_feature_size_px=40,
        )

        self.assertGreater(dice(result.mask, truth), 0.85)

    def test_optional_erosion_separates_touching_arms(self) -> None:
        image, _ = synthetic_touching_branches(shape=(128, 128), seed=7)
        common = {
            "background_method": "none",
            "smoothing_sigma_px": 0.5,
            "min_feature_size_px": 20,
        }
        joined = analyze_image(image, separation_px=0, **common)
        separated = analyze_image(image, separation_px=3, **common)

        self.assertEqual(joined.metrics["feature_count"], 1)
        self.assertGreater(separated.metrics["feature_count"], 1)

    def test_branch_width_matches_known_band_width(self) -> None:
        image, _ = synthetic_band_sample(
            shape=(128, 128), band_width=8, spacing=32, n_bands=3
        )
        result = analyze_image(
            image,
            background_method="none",
            smoothing_sigma_px=0.5,
            min_feature_size_px=50,
        )

        widths = [feature["branch_width_px"] for feature in result.features]
        self.assertEqual(len(widths), 3)
        for width in widths:
            self.assertLessEqual(abs(width - 8.0), 1.5)

    def test_core_spacing_matches_regular_grid(self) -> None:
        image, _, cores = synthetic_core_array(
            shape=(256, 256), rows=4, cols=4, spacing=64, radius=7
        )
        result = analyze_image(
            image,
            background_method="none",
            smoothing_sigma_px=0.5,
            min_feature_size_px=20,
        )

        self.assertEqual(result.metrics["feature_count"], 16)
        self.assertEqual(len(result.core_points), 16)

        nearest = result.distributions["nearest_core_spacing_px"]
        voronoi = result.distributions["voronoi_core_spacing_px"]
        self.assertEqual(len(nearest), 16)
        self.assertGreater(len(voronoi), 0)
        self.assertAlmostEqual(float(np.median(nearest)), 64.0, delta=2.0)
        self.assertAlmostEqual(float(np.median(voronoi)), 64.0, delta=3.0)
        self.assertAlmostEqual(result.metrics["density_pdas_px"], 64.0, delta=0.1)

        expected_cores = np.sort(cores, axis=0)
        actual_cores = np.sort(result.core_points, axis=0)
        self.assertTrue(np.allclose(expected_cores, actual_cores, atol=1.0))

    def test_empty_image_returns_zero_metrics(self) -> None:
        image = np.zeros((64, 64), dtype=np.float32)
        result = analyze_image(image, background_method="none", min_feature_size_px=10)

        self.assertEqual(result.metrics["feature_count"], 0)
        self.assertEqual(result.metrics["dendrite_pixels"], 0)
        self.assertEqual(result.metrics["dendrite_area_fraction"], 0.0)
        self.assertEqual(result.metrics["matrix_area_fraction"], 1.0)
        self.assertEqual(result.distributions["nearest_core_spacing_px"], [])
        self.assertIsNone(result.metrics["density_pdas_px"])


class QualityFlagTests(unittest.TestCase):
    def _saturated_image(self) -> np.ndarray:
        image = np.full((96, 96), 0.9, dtype=np.float32)
        image[40:48, 40:48] = 0.1
        return image

    def test_missing_calibration_defers_flags_and_withholds_physical_units(self) -> None:
        result = analyze_image(
            self._saturated_image(), background_method="none", min_feature_size_px=1
        )

        # No calibration inputs: the presentation layer derives flags from its
        # own calibration view. The core still records the gating requirements.
        self.assertIsNone(result.quality_flags)
        self.assertIsNone(result.calibration_uncertainty_pct)
        self.assertTrue(result.quality_detail["physical_units_withheld"])
        self.assertEqual(result.quality_detail["scale_bar_confidence"], "none")
        self.assertIsNone(result.gated_dict()["metrics"]["dendrite_area_um2"])

    def test_high_confidence_bar_has_calibration_uncertainty(self) -> None:
        image, _, _ = synthetic_core_array(shape=(128, 128), rows=3, cols=3, radius=6)
        result = analyze_image(
            image,
            background_method="none",
            min_feature_size_px=20,
            um_per_px=0.2,
            scale_bar_px=250,
            scale_bar_confidence="high",
            bar_masked=True,
        )

        self.assertNotIn("merged_saturated", result.quality_flags)
        self.assertNotIn("bar_contamination", result.quality_flags)
        self.assertNotIn("calibration_low_confidence", result.quality_flags)
        self.assertAlmostEqual(result.calibration_uncertainty_pct, 0.4)
        self.assertTrue(result.quality_detail["calibration_meets_2pct"])
        self.assertFalse(result.quality_detail["physical_units_withheld"])
        self.assertAlmostEqual(result.metrics["dendrite_area_um2"], 0.04 * result.metrics["dendrite_area_px2"])

    def test_visible_unmasked_bar_is_flagged(self) -> None:
        image, _, _ = synthetic_core_array(shape=(128, 128), rows=3, cols=3, radius=6)
        common = {
            "background_method": "none",
            "min_feature_size_px": 20,
            "scale_bar_px": 120,
        }
        clean = analyze_image(
            image,
            **common,
            scale_bar_confidence="high",
            bar_masked=True,
        )
        contaminated = analyze_image(
            image,
            **common,
            scale_bar_confidence="low",
            bar_masked=False,
        )

        self.assertEqual(clean.quality_flags, [])
        self.assertEqual(
            contaminated.quality_flags,
            ["bar_contamination", "calibration_low_confidence"],
        )
        # The relative edge-reading uncertainty is still quantitative, but the
        # low-confidence flag withholds the physical values it qualifies.
        self.assertAlmostEqual(contaminated.calibration_uncertainty_pct, 100.0 / 120.0)
        self.assertFalse(contaminated.quality_detail["calibration_meets_2pct"])

    def test_high_confidence_unmasked_bar_only_flags_bar(self) -> None:
        image, _, _ = synthetic_core_array(shape=(128, 128), rows=3, cols=3, radius=6)
        result = analyze_image(
            image,
            background_method="none",
            min_feature_size_px=20,
            scale_bar_px=120,
            scale_bar_confidence="high",
            bar_masked=False,
        )

        self.assertEqual(result.quality_flags, ["bar_contamination"])
        self.assertAlmostEqual(result.calibration_uncertainty_pct, 100.0 / 120.0)

    def test_short_bar_is_low_confidence_even_when_marked_high(self) -> None:
        image, _, _ = synthetic_core_array(shape=(128, 128), rows=3, cols=3, radius=6)
        result = analyze_image(
            image,
            background_method="none",
            min_feature_size_px=20,
            scale_bar_px=40,
            scale_bar_confidence="high",
            bar_masked=True,
        )

        self.assertEqual(result.quality_flags, ["calibration_low_confidence"])
        self.assertAlmostEqual(result.calibration_uncertainty_pct, 2.5)
        self.assertFalse(result.quality_detail["calibration_meets_2pct"])

    def test_gated_dict_nulls_nested_physical_summary_values(self) -> None:
        image, _, _ = synthetic_core_array(shape=(128, 128), rows=3, cols=3, radius=10)
        result = analyze_image(
            image,
            background_method="none",
            min_feature_size_px=20,
            scale_bar_px=100,
            scale_bar_confidence="low",
            bar_masked=True,
        )

        self.assertEqual(result.quality_flags, ["calibration_low_confidence"])
        payload = result.gated_dict()
        self.assertIsNone(payload["metrics"]["image_area_um2"])
        self.assertIsNone(payload["metrics"]["branch_width"]["mean_um"])
        self.assertIsNotNone(payload["metrics"]["branch_width"]["mean_px"])
        for feature in payload["features"]:
            self.assertIsNone(feature["area_um2"])
            self.assertIsNotNone(feature["area_px2"])

    def test_saturated_field_nulls_morphology_and_physical_fields(self) -> None:
        image = self._saturated_image()
        result = analyze_image(
            image,
            background_method="none",
            min_feature_size_px=1,
            um_per_px=0.5,
            scale_bar_px=200,
            scale_bar_confidence="high",
            bar_masked=True,
        )

        self.assertIn("merged_saturated", result.quality_flags)
        self.assertGreater(result.metrics["dendrite_area_fraction"], 0.9)
        payload = result.gated_dict()
        for key in (
            "branch_width",
            "matrix_gap_width",
            "nearest_core_spacing",
            "voronoi_core_spacing",
            "density_pdas_px",
            "density_pdas_um",
        ):
            value = payload["metrics"][key]
            if isinstance(value, dict):
                self.assertTrue(all(item is None for item in value.values()))
            else:
                self.assertIsNone(value)
        self.assertEqual(payload["metrics"]["dendrite_area_fraction"], result.metrics["dendrite_area_fraction"])
        self.assertEqual(payload["metrics"]["dendrite_pixels"], result.metrics["dendrite_pixels"])
        for feature in payload["features"]:
            self.assertIsNone(feature["branch_width_px"])
            self.assertIsNone(feature["branch_width_um"])
        for values in payload["distributions"].values():
            self.assertIsNone(values)

    def test_low_feature_count_also_flags_merged_field(self) -> None:
        image, _, _ = synthetic_core_array(
            shape=(128, 128), rows=1, cols=2, spacing=64, radius=6
        )
        result = analyze_image(
            image,
            background_method="none",
            min_feature_size_px=20,
            scale_bar_px=120,
            scale_bar_confidence="high",
            bar_masked=True,
        )

        self.assertEqual(result.metrics["feature_count"], 2)
        self.assertIn("merged_saturated", result.quality_flags)
        self.assertTrue(result.quality_detail["merged_criteria"]["feature_count_at_or_below"])

    def test_quality_fields_are_json_serializable(self) -> None:
        result = analyze_image(
            self._saturated_image(), background_method="none", min_feature_size_px=1
        )
        json.dumps(result.to_dict(), allow_nan=False)
        json.dumps(result.gated_dict(), allow_nan=False)

    def test_quality_settings_are_validated(self) -> None:
        with self.assertRaises(ValueError):
            validate_settings({"scale_bar_confidence": "medium"})
        with self.assertRaises(ValueError):
            validate_settings({"bar_masked": "yes"})
        with self.assertRaises(ValueError):
            validate_settings({"scale_bar_px": -1})
        settings = validate_settings(
            {"scale_bar_px": 275, "scale_bar_confidence": "high", "bar_masked": True}
        )
        self.assertEqual(settings["scale_bar_px"], 275.0)
        self.assertIs(settings["bar_masked"], True)


class StabilityTests(unittest.TestCase):
    def test_threshold_offset_scales_with_class_contrast(self) -> None:
        # Speckles stretch the full intensity range to ~1.0 while the Otsu
        # class separation stays near 0.3. The offset must use the latter.
        image = np.full((128, 128), 0.4, dtype=np.float32)
        image[:, 40:48] = 0.7
        image[0, 0] = 0.0
        image[0, 1] = 1.0
        result = analyze_image(
            image,
            background_method="none",
            smoothing_sigma_px=0.0,
            min_feature_size_px=1,
            threshold_offset=0.05,
        )
        scale = result.quality_detail["threshold_scale"]
        self.assertGreater(scale, 0.2)
        self.assertLess(scale, 0.5)
        self.assertAlmostEqual(
            result.applied_threshold, result.otsu_threshold + 0.05 * scale
        )

    def test_offset_neighbourhood_keeps_area_within_tolerance(self) -> None:
        image, _, _ = synthetic_core_array(
            shape=(128, 128), rows=4, cols=4, spacing=28, radius=10, illumination=0.6
        )
        common = {
            "background_method": "none",
            "smoothing_sigma_px": 1.0,
            "min_feature_size_px": 20,
        }
        areas = [
            analyze_image(image, **common, threshold_offset=offset).metrics[
                "dendrite_area_fraction"
            ]
            for offset in (-0.05, 0.0, 0.05)
        ]
        baseline = areas[1]
        self.assertGreater(baseline, 0.0)
        for area in areas:
            self.assertLessEqual(abs(area - baseline) / baseline, 0.10)

    def test_nonvalidated_background_methods_are_marked_in_detail(self) -> None:
        image, _, _ = synthetic_core_array(shape=(128, 128), rows=3, cols=3, radius=10)
        rolling = analyze_image(image, background_method="rolling_ball")
        gaussian = analyze_image(image, background_method="gaussian")

        self.assertTrue(rolling.quality_detail["background_method_validated"])
        self.assertFalse(gaussian.quality_detail["background_method_validated"])

    def test_neighbourhood_stability_reports_variants_and_flags(self) -> None:
        image, _, _ = synthetic_core_array(
            shape=(128, 128), rows=4, cols=4, spacing=28, radius=10
        )
        summary = neighbourhood_stability(
            image,
            background_method="none",
            min_feature_size_px=20,
            scale_bar_px=200,
            scale_bar_confidence="high",
            bar_masked=True,
        )

        self.assertEqual(len(summary["runs"]), 11)
        self.assertEqual(summary["baseline_variant"], "baseline")
        self.assertTrue(summary["metrics"]["area_fraction"]["within_tolerance"])
        self.assertTrue(summary["metrics"]["feature_count"]["within_tolerance"])
        self.assertEqual(summary["unstable_variants"], [])
        self.assertTrue(summary["flag_stability"]["merged_saturated"]["stable"])
        self.assertEqual(
            summary["runs"][0]["quality_flags"], []
        )


class BaselineSaturationTests(unittest.TestCase):
    def _saturated_image(self) -> np.ndarray:
        image = np.full((96, 96), 0.9, dtype=np.float32)
        image[40:48, 40:48] = 0.1
        return image

    def test_derive_baseline_saturation_from_area_and_count(self) -> None:
        saturated = analyze_image(
            self._saturated_image(),
            background_method="none",
            min_feature_size_px=1,
        )
        self.assertTrue(derive_baseline_saturation(saturated))
        self.assertTrue(derive_baseline_saturation(saturated.metrics))

        image, _, _ = synthetic_core_array(
            shape=(128, 128), rows=4, cols=4, spacing=28, radius=10
        )
        clean = analyze_image(
            image, background_method="none", min_feature_size_px=20
        )
        self.assertFalse(derive_baseline_saturation(clean))

        low_count_image, _, _ = synthetic_core_array(
            shape=(128, 128), rows=1, cols=2, spacing=64, radius=6
        )
        low_count = analyze_image(
            low_count_image, background_method="none", min_feature_size_px=20
        )
        self.assertEqual(low_count.metrics["feature_count"], 2)
        self.assertTrue(derive_baseline_saturation(low_count))

    def test_explicit_label_is_not_an_analysis_setting(self) -> None:
        image, _, _ = synthetic_core_array(
            shape=(128, 128), rows=4, cols=4, spacing=28, radius=10
        )
        result = analyze_image(
            image,
            background_method="none",
            min_feature_size_px=20,
            baseline_saturation=True,
        )
        self.assertNotIn("baseline_saturation", result.settings)
        self.assertNotIn("baseline_saturation", result.to_dict()["settings"])
        with self.assertRaises(ValueError):
            validate_settings({"baseline_saturation": True})

    def test_invalid_values_raise_documented_type_error_before_segmentation(self) -> None:
        for value in (0, 1, "true", np.bool_(True), "None", [], {}):
            with self.subTest(value=value):
                with patch("dendrite.analysis.load_image") as load_image:
                    with self.assertRaises(TypeError) as context:
                        analyze_image(
                            np.zeros((8, 8), dtype=np.float32),
                            baseline_saturation=value,
                        )
                load_image.assert_not_called()
                message = str(context.exception)
                self.assertIn(BASELINE_SATURATION_INVALID, message)
                self.assertIn("analyze_image baseline_saturation", message)
                self.assertIn("None, True, or False", message)
                self.assertIn(f"received {value!r}", message)
                self.assertIn("baseline_saturation=None", message)
                self.assertIn("API.md#baseline_saturation", message)

    def test_invalid_repr_is_bounded(self) -> None:
        with patch("dendrite.analysis.load_image"):
            with self.assertRaises(TypeError) as context:
                analyze_image(
                    np.zeros((8, 8), dtype=np.float32),
                    baseline_saturation="x" * 300,
                )
        rendered = str(context.exception).split("received ", 1)[1].split("; fix:", 1)[0]
        self.assertEqual(len(rendered), 120)
        self.assertTrue(rendered.endswith("..."))
        self.assertLess(rendered.count("x"), 120)


class SaturationPropagationTests(unittest.TestCase):
    def _control_image(self) -> np.ndarray:
        image, _, _ = synthetic_core_array(
            shape=(128, 128), rows=4, cols=4, spacing=28, radius=10
        )
        return image

    def _calibrated_gaussian_settings(self) -> dict[str, object]:
        return {
            "background_method": "gaussian",
            "min_feature_size_px": 20,
            "um_per_px": 0.5,
            "scale_bar_px": 100,
            "scale_bar_confidence": "high",
            "bar_masked": True,
        }

    def test_inherited_saturation_flags_non_saturated_variant(self) -> None:
        result = analyze_image(
            self._control_image(),
            **self._calibrated_gaussian_settings(),
            baseline_saturation=True,
        )
        self.assertFalse(derive_baseline_saturation(result))
        self.assertIn("merged_saturated", result.quality_flags)
        self.assertTrue(result.quality_detail["propagated_saturation"])
        self.assertEqual(
            result.quality_detail["saturation_reason"], "propagated_saturation"
        )
        self.assertEqual(
            result.quality_detail["suppressed_fields"]["metrics"],
            list(SUPPRESSED_MORPHOLOGY_METRICS),
        )
        gated = result.gated_dict()
        for key in SUPPRESSED_MORPHOLOGY_METRICS:
            value = gated["metrics"][key]
            self.assertTrue(
                all(item is None for item in value.values())
                if isinstance(value, dict)
                else value is None,
                key,
            )

    def test_non_saturated_control_stays_unflagged(self) -> None:
        result = analyze_image(
            self._control_image(),
            **self._calibrated_gaussian_settings(),
            baseline_saturation=False,
        )
        self.assertNotIn("merged_saturated", result.quality_flags)
        self.assertFalse(result.quality_detail["propagated_saturation"])
        self.assertEqual(result.quality_detail["saturation_reason"], "none")
        self.assertEqual(
            result.quality_detail["suppressed_fields"]["metrics"], []
        )

    def test_direct_threshold_takes_precedence_over_inherited_label(self) -> None:
        image = np.full((96, 96), 0.9, dtype=np.float32)
        image[40:48, 40:48] = 0.1
        result = analyze_image(
            image,
            background_method="none",
            min_feature_size_px=1,
            um_per_px=0.5,
            scale_bar_px=100,
            scale_bar_confidence="high",
            bar_masked=True,
            baseline_saturation=True,
        )
        self.assertTrue(derive_baseline_saturation(result))
        self.assertIn("merged_saturated", result.quality_flags)
        self.assertEqual(result.quality_detail["saturation_reason"], "direct_threshold")

    def test_no_calibration_keeps_flags_null_but_gates_inherited_saturation(self) -> None:
        result = analyze_image(
            self._control_image(),
            background_method="gaussian",
            min_feature_size_px=20,
            baseline_saturation=True,
        )
        self.assertIsNone(result.quality_flags)
        self.assertTrue(result.quality_detail["physical_units_withheld"])
        self.assertTrue(result.quality_detail["propagated_saturation"])
        self.assertEqual(
            result.quality_detail["saturation_reason"], "propagated_saturation"
        )
        gated = result.gated_dict()
        for key in SUPPRESSED_MORPHOLOGY_METRICS:
            value = gated["metrics"][key]
            self.assertTrue(
                all(item is None for item in value.values())
                if isinstance(value, dict)
                else value is None,
                key,
            )
        for key in ("dendrite_area_um2", "image_area_um2", "density_pdas_um"):
            self.assertIsNone(gated["metrics"][key], key)


class StabilityPropagationTests(unittest.TestCase):
    def test_unstable_feature_count_lands_on_primary_result(self) -> None:
        image, _, _ = synthetic_core_array(
            shape=(128, 128), rows=3, cols=3, spacing=32, radius=6
        )
        settings = {"background_method": "rolling_ball", "min_feature_size_px": 20}
        result = analyze_image(image, **settings)
        self.assertNotIn("unstable_feature_count", result.quality_detail)

        summary = neighbourhood_stability(image, primary_result=result, **settings)
        stats = summary["metrics"]["feature_count"]
        self.assertGreater(stats["max_abs_relative_change"], stats["tolerance"])
        self.assertTrue(result.quality_detail["unstable_feature_count"])
        self.assertAlmostEqual(
            result.quality_detail["unstable_feature_count_max_abs_relative_change"],
            stats["max_abs_relative_change"],
        )

    def test_derived_label_reaches_every_variant(self) -> None:
        primary = SimpleNamespace(
            metrics={"dendrite_area_fraction": 0.98, "feature_count": 2},
            quality_detail={},
        )

        def fake_analyze(image: object, **kwargs: object) -> SimpleNamespace:
            self.assertIs(kwargs.get("baseline_saturation"), True)
            return SimpleNamespace(
                metrics={"dendrite_area_fraction": 0.2, "feature_count": 100},
                quality_flags=[],
                calibration_uncertainty_pct=None,
            )

        with patch("dendrite.analysis.analyze_image", side_effect=fake_analyze) as mocked:
            neighbourhood_stability(
                np.zeros((8, 8), dtype=np.float32),
                primary_result=primary,
                background_method="none",
            )
        self.assertEqual(mocked.call_count, 11)
        self.assertNotIn("unstable_feature_count", primary.quality_detail)


if __name__ == "__main__":
    unittest.main()
