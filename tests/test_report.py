from __future__ import annotations

import csv
import io
import json
import unittest
from zipfile import ZipFile

import numpy as np

from dendrite.analysis import analyze_image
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

    def test_safe_report_name_sanitizes_input(self) -> None:
        self.assertEqual(safe_report_name("My Alloy 42!.tif"), "My_Alloy_42")
        self.assertEqual(safe_report_name(""), "image")


if __name__ == "__main__":
    unittest.main()
