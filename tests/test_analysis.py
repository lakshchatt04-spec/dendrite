from __future__ import annotations

import unittest

import numpy as np

from dendrite.analysis import analyze_image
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


if __name__ == "__main__":
    unittest.main()
