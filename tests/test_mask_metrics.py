from __future__ import annotations

import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from dendrite.sample import synthetic_dendrite_image

MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "validation"
    / "mask_metrics"
    / "evaluate_masks.py"
)
_spec = importlib.util.spec_from_file_location("evaluate_masks", MODULE_PATH)
assert _spec is not None and _spec.loader is not None
evaluate_masks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(evaluate_masks)


class MaskMetricTests(unittest.TestCase):
    def test_overlap_metrics_exact_mask(self) -> None:
        mask = np.zeros((4, 4), dtype=bool)
        mask[1:3, 1:3] = True
        metrics = evaluate_masks.overlap_metrics(mask, mask.copy())
        self.assertEqual(metrics["dice"], 1.0)
        self.assertEqual(metrics["iou"], 1.0)
        self.assertEqual(metrics["area_fraction_relative_error"], 0.0)
        self.assertEqual(metrics["intersection_px"], 4)

    def test_overlap_metrics_partial_overlap(self) -> None:
        gt = np.array([[True, False], [True, False]])
        pred = np.array([[True, True], [False, False]])
        metrics = evaluate_masks.overlap_metrics(pred, gt)
        self.assertAlmostEqual(metrics["dice"], 0.5)
        self.assertAlmostEqual(metrics["iou"], 1.0 / 3.0)
        self.assertAlmostEqual(metrics["area_fraction_pred"], 0.5)
        self.assertAlmostEqual(metrics["area_fraction_gt"], 0.5)
        self.assertEqual(metrics["area_fraction_relative_error"], 0.0)

    def test_overlap_metrics_rejects_shape_mismatch(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_masks.overlap_metrics(
                np.zeros((2, 2), dtype=bool), np.zeros((3, 3), dtype=bool)
            )

    def test_boundary_displacement_exact_and_shifted(self) -> None:
        gt = np.zeros((8, 8), dtype=bool)
        gt[3, 3] = True
        exact = evaluate_masks.boundary_displacement(gt.copy(), gt.copy())
        self.assertEqual(exact["boundary_mean_px"], 0.0)
        self.assertEqual(exact["boundary_max_px"], 0.0)

        shifted = np.zeros((8, 8), dtype=bool)
        shifted[3, 4] = True
        moved = evaluate_masks.boundary_displacement(shifted, gt)
        self.assertEqual(moved["pred_to_gt_mean_px"], 1.0)
        self.assertEqual(moved["gt_to_pred_mean_px"], 1.0)
        self.assertEqual(moved["boundary_mean_px"], 1.0)
        self.assertEqual(moved["boundary_max_px"], 1.0)

    def test_empty_boundary_is_reported_as_undefined(self) -> None:
        empty = np.zeros((4, 4), dtype=bool)
        filled = np.ones((4, 4), dtype=bool)
        metrics = evaluate_masks.boundary_displacement(empty, filled)
        self.assertIsNone(metrics["boundary_mean_px"])
        self.assertIsNone(metrics["boundary_max_px"])

    def test_load_binary_mask_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mask.png"
            Image.fromarray(np.array([[0, 127], [128, 255]], dtype=np.uint8)).save(path)
            mask = evaluate_masks.load_binary_mask(path)
            np.testing.assert_array_equal(
                mask, np.array([[False, False], [True, True]])
            )

    def test_find_pairs_normalises_mask_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            slices = root / "slices"
            masks = root / "masks"
            slices.mkdir()
            masks.mkdir()
            (slices / "001.tif").touch()
            (slices / "002.tif").touch()
            (masks / "001_HandSeg.tif").touch()
            (masks / "HandSeg_002.tif").touch()
            pairs = evaluate_masks.find_pairs(slices, masks)
            self.assertEqual([pair[0] for pair in pairs], ["001", "002"])
            self.assertEqual(pairs[0][1].name, "001.tif")
            self.assertEqual(pairs[0][2].name, "001_HandSeg.tif")
            self.assertEqual(pairs[1][2].name, "HandSeg_002.tif")

    def test_find_pairs_reports_no_matches(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            slices = root / "slices"
            masks = root / "masks"
            slices.mkdir()
            masks.mkdir()
            (slices / "001.tif").touch()
            (masks / "999_HandSeg.tif").touch()
            with self.assertRaises(ValueError):
                evaluate_masks.find_pairs(slices, masks)

    def test_evaluate_pair_end_to_end(self) -> None:
        image, mask = synthetic_dendrite_image(
            shape=(128, 128), seed=7, spacing=32, width=6
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            slice_path = root / "s0001.png"
            mask_path = root / "s0001_HandSeg.png"
            Image.fromarray(np.round(image * 255).astype(np.uint8)).save(slice_path)
            Image.fromarray(mask.astype(np.uint8) * 255).save(mask_path)
            row = evaluate_masks.evaluate_pair(
                slice_path,
                mask_path,
                {
                    "background_method": "rolling_ball",
                    "background_radius_px": 12,
                    "min_feature_size_px": 5,
                },
            )
            self.assertEqual(row["pair"], "s0001")
            self.assertEqual(row["height_px"], 128)
            self.assertGreater(row["dice"], 0.5)
            self.assertGreater(row["iou"], 0.3)
            self.assertIsInstance(row["within_tolerance"], bool)
            self.assertIn("dice", row["checks"])

    def test_main_writes_csv_and_summary(self) -> None:
        image, mask = synthetic_dendrite_image(
            shape=(96, 96), seed=3, spacing=24, width=5
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            slices = root / "slices"
            masks = root / "masks"
            output = root / "output"
            slices.mkdir()
            masks.mkdir()
            Image.fromarray(np.round(image * 255).astype(np.uint8)).save(
                slices / "slice_01.png"
            )
            Image.fromarray(mask.astype(np.uint8) * 255).save(
                masks / "slice_01_HandSeg.png"
            )
            self.assertEqual(
                evaluate_masks.main(
                    [
                        "--slices",
                        str(slices),
                        "--masks",
                        str(masks),
                        "--output",
                        str(output),
                    ]
                ),
                0,
            )
            with (output / "measurements.csv").open(newline="", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["pair"], "slice_01")
            self.assertNotEqual(rows[0]["dice"], "")

            summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["pairs_evaluated"], 1)
            self.assertEqual(summary["settings"]["polarity"], "dark")
            self.assertIn("dice", summary["median"])

    def test_main_preset_applies_before_settings_overrides(self) -> None:
        image, mask = synthetic_dendrite_image(
            shape=(64, 64), seed=5, spacing=16, width=4
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            slices = root / "slices"
            masks = root / "masks"
            output = root / "output"
            slices.mkdir()
            masks.mkdir()
            Image.fromarray(np.round(image * 255).astype(np.uint8)).save(
                slices / "slice_01.png"
            )
            Image.fromarray(mask.astype(np.uint8) * 255).save(
                masks / "slice_01_HandSeg.png"
            )
            self.assertEqual(
                evaluate_masks.main(
                    [
                        "--slices",
                        str(slices),
                        "--masks",
                        str(masks),
                        "--output",
                        str(output),
                        "--preset",
                        "xct",
                        "--settings",
                        '{"min_feature_size_px": 7}',
                    ]
                ),
                0,
            )
            summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["settings"]["background_method"], "none")
            self.assertEqual(summary["settings"]["max_fill_hole_px"], 100)
            self.assertEqual(summary["settings"]["min_feature_size_px"], 7)
            self.assertEqual(summary["settings"]["polarity"], "dark")


if __name__ == "__main__":
    unittest.main()
