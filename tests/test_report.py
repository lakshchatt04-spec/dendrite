from __future__ import annotations

import csv
import io
import json
import unittest
from zipfile import ZipFile

import numpy as np

from dendrite.analysis import analyze_image, neighbourhood_stability
from dendrite.calibration import quality_view
from dendrite.report import build_report_files, build_report_zip, safe_report_name
from dendrite.sample import synthetic_dendrite_image

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


class ReportTests(unittest.TestCase):
    def test_report_zip_contains_expected_artifacts(self) -> None:
        image, _ = synthetic_dendrite_image(shape=(256, 256), seed=11)
        result = analyze_image(
            image,
            background_method="rolling_ball",
            background_radius_px=24,
            min_feature_size_px=20,
        )

        payload = build_report_zip(result, source_name="sample image.png")
        self.assertGreater(len(payload), 1000)

        with ZipFile(io.BytesIO(payload)) as archive:
            names = set(archive.namelist())
            expected = {
                "README.txt",
                "settings.json",
                "summary.csv",
                "features.csv",
                "distributions.csv",
                "manifest.json",
                "overlay.png",
                "mask.png",
                "corrected.png",
                "plots/area_fraction.png",
                "plots/branch_width.png",
                "plots/matrix_gap_width.png",
                "plots/core_spacing.png",
            }
            self.assertTrue(expected.issubset(names))

            self.assertEqual(archive.read("overlay.png")[:8], PNG_MAGIC)
            self.assertEqual(archive.read("plots/core_spacing.png")[:8], PNG_MAGIC)

            summary_rows = list(csv.reader(io.StringIO(archive.read("summary.csv").decode())))
            self.assertEqual(summary_rows[0], ["metric", "value"])
            summary_keys = {row[0] for row in summary_rows[1:]}
            self.assertIn("dendrite_area_fraction", summary_keys)
            self.assertIn("branch_width.mean_px", summary_keys)

            settings = json.loads(archive.read("settings.json").decode())
            self.assertEqual(settings["polarity"], "bright")
            self.assertEqual(settings["background_method"], "rolling_ball")

            manifest = json.loads(archive.read("manifest.json").decode())
            self.assertEqual(manifest["summary.csv"]["bytes"], len(archive.read("summary.csv")))

    def test_empty_image_report_is_valid(self) -> None:
        result = analyze_image(
            np.zeros((32, 32), dtype=np.float32),
            background_method="none",
            min_feature_size_px=5,
        )
        files = build_report_files(result)

        feature_rows = list(csv.reader(io.StringIO(files["features.csv"].decode())))
        self.assertEqual(len(feature_rows), 1)
        self.assertEqual(feature_rows[0][0], "label")

        self.assertEqual(files["overlay.png"][:8], PNG_MAGIC)
        self.assertEqual(files["plots/core_spacing.png"][:8], PNG_MAGIC)

    def test_merged_field_gates_morphology_in_report(self) -> None:
        image, _ = synthetic_dendrite_image(shape=(256, 256), seed=11)
        result = analyze_image(
            image,
            background_method="rolling_ball",
            min_feature_size_px=20,
            um_per_px=0.5,
            scale_bar_px=100,
            scale_bar_confidence="high",
            bar_masked=True,
        )
        self.assertEqual(result.quality_flags, [])
        result.quality_flags = ["merged_saturated"]
        result.quality_detail = {"source": "test"}
        result.calibration_uncertainty_pct = 1.0

        files = build_report_files(
            result,
            calibration={
                "um_per_px": 0.5,
                "scale_bar_px": 100,
                "scale_bar_confidence": "high",
                "bar_masked": True,
            },
        )
        summary = dict(
            (row[0], row[1] if len(row) > 1 else "")
            for row in csv.reader(io.StringIO(files["summary.csv"].decode()))
        )
        for key in (
            "branch_width.mean_px",
            "matrix_gap_width.mean_um",
            "nearest_core_spacing.mean_px",
            "voronoi_core_spacing.mean_px",
        ):
            self.assertEqual(summary[key], "", key)
        self.assertNotEqual(summary["dendrite_area_fraction"], "")
        self.assertNotEqual(summary["dendrite_area_um2"], "")

        features = list(csv.DictReader(io.StringIO(files["features.csv"].decode())))
        self.assertTrue(features)
        self.assertEqual(features[0]["branch_width_px"], "")
        self.assertEqual(features[0]["branch_width_um"], "")
        self.assertNotEqual(features[0]["area_um2"], "")

        distributions = list(csv.DictReader(io.StringIO(files["distributions.csv"].decode())))
        branch_rows = [row for row in distributions if row["metric"] == "branch_width_px"]
        self.assertTrue(branch_rows)
        self.assertTrue(all(row["value_px"] == "" for row in branch_rows))

        quality = json.loads(files["quality.json"].decode())
        self.assertEqual(quality["quality_flags"], ["merged_saturated"])
        self.assertTrue(quality["gating"]["suppress_morphology"])
        self.assertFalse(quality["gating"]["withhold_physical_units"])
        for name in ("branch_width.png", "matrix_gap_width.png", "core_spacing.png"):
            self.assertEqual(files[f"plots/{name}"][:8], PNG_MAGIC)

    def test_low_confidence_calibration_withholds_physical_units(self) -> None:
        image, _ = synthetic_dendrite_image(shape=(256, 256), seed=11)
        result = analyze_image(
            image,
            background_method="rolling_ball",
            min_feature_size_px=20,
            um_per_px=0.5,
            scale_bar_px=100,
            scale_bar_confidence="low",
            bar_masked=False,
        )
        files = build_report_files(
            result,
            calibration={
                "um_per_px": 0.5,
                "scale_bar_px": 100,
                "scale_bar_confidence": "low",
                "bar_masked": False,
            },
        )
        quality = json.loads(files["quality.json"].decode())
        self.assertIn("calibration_low_confidence", quality["quality_flags"])
        self.assertIn("bar_contamination", quality["quality_flags"])
        self.assertEqual(quality["calibration_uncertainty_pct"], 1.0)
        self.assertTrue(quality["gating"]["withhold_physical_units"])

        summary = dict(
            (row[0], row[1] if len(row) > 1 else "")
            for row in csv.reader(io.StringIO(files["summary.csv"].decode()))
        )
        self.assertEqual(summary["image_area_um2"], "")
        self.assertNotEqual(summary["image_area_px2"], "")
        self.assertNotEqual(summary["dendrite_area_fraction"], "")

        features = list(csv.DictReader(io.StringIO(files["features.csv"].decode())))
        self.assertTrue(features)
        self.assertEqual(features[0]["area_um2"], "")
        self.assertNotEqual(features[0]["area_px2"], "")
        self.assertNotEqual(features[0]["area_px2"], "")

        distributions = list(csv.DictReader(io.StringIO(files["distributions.csv"].decode())))
        self.assertTrue(distributions)
        self.assertTrue(all(row["value_um"] == "" for row in distributions))
        self.assertTrue(any(row["value_px"] != "" for row in distributions))

    def test_explicit_quality_view_is_honored(self) -> None:
        image, _ = synthetic_dendrite_image(shape=(256, 256), seed=11)
        result = analyze_image(
            image,
            background_method="rolling_ball",
            min_feature_size_px=20,
            um_per_px=0.5,
            scale_bar_px=100,
            scale_bar_confidence="high",
            bar_masked=True,
        )
        view = quality_view(
            result,
            {
                "um_per_px": 0.5,
                "scale_bar_px": 100,
                "scale_bar_confidence": "high",
                "bar_masked": True,
            },
        )
        self.assertFalse(view.withhold_physical)
        self.assertEqual(view.uncertainty_pct, 1.0)
        files = build_report_files(result, quality=view)
        quality = json.loads(files["quality.json"].decode())
        self.assertEqual(quality["quality_flags"], [])
        self.assertFalse(quality["gating"]["withhold_physical_units"])

    def test_neighbourhood_uncertainty_is_bundled_in_report(self) -> None:
        image, _ = synthetic_dendrite_image(shape=(96, 96), seed=11)
        settings = {
            "background_method": "rolling_ball",
            "background_radius_px": 12,
            "min_feature_size_px": 5,
        }
        result = analyze_image(image, **settings)
        uncertainty = neighbourhood_stability(image, **settings)

        files = build_report_files(result, uncertainty=uncertainty)
        self.assertIn("uncertainty.json", files)
        self.assertIn("uncertainty.csv", files)

        payload = json.loads(files["uncertainty.json"].decode())
        self.assertEqual(payload["baseline_variant"], "baseline")
        self.assertIn("median", payload["metrics"]["area_fraction"])
        self.assertIn("q1", payload["metrics"]["area_fraction"])
        self.assertIn("q3", payload["metrics"]["area_fraction"])

        rows = list(csv.DictReader(io.StringIO(files["uncertainty.csv"].decode())))
        self.assertTrue(
            any(
                row["section"] == "summary"
                and row["name"] == "area_fraction"
                and row["detail"] == "q3"
                for row in rows
            )
        )
        manifest = json.loads(files["manifest.json"].decode())
        self.assertEqual(
            manifest["uncertainty.json"]["bytes"], len(files["uncertainty.json"])
        )

    def test_safe_report_name_sanitizes_input(self) -> None:
        self.assertEqual(safe_report_name("My Alloy 42!.tif"), "My_Alloy_42")
        self.assertEqual(safe_report_name(""), "image")


if __name__ == "__main__":
    unittest.main()
