"""Deterministic artifact checks for the accepted sign-off gates."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def load_module(name: str, relative: str) -> Any:
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


review_package = load_module(
    "signoff_make_review_package", "validation/review/make_review_package.py"
)
mask_evaluator = load_module(
    "signoff_evaluate_masks", "validation/mask_metrics/evaluate_masks.py"
)


def anchor_row(anchor_id: int, **overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "image": f"Dendritic/{anchor_id}.1.jpg",
        "alloy_system": "Al-Cu",
        "micrograph_id": str(anchor_id),
        "automated_area_fraction": "0.50",
        "validation_saturated": "False",
        "product_quality_flags": "",
        "expert_point_count_dendritic": "50",
        "expert_point_count_total": "100",
        "reviewer": "Dr Expert",
        "reviewed_at": "2026-11-26",
    }
    row.update(overrides)
    return row


def complete_anchor_rows() -> list[dict[str, Any]]:
    fractions = {1: "0.50", 2: "0.52", 3: "0.54", 4: "0.56", 5: "0.58"}
    return [
        anchor_row(anchor_id, automated_area_fraction=fraction)
        for anchor_id, fraction in fractions.items()
    ]


class AnchorPointCountTests(unittest.TestCase):
    def test_complete_id_set_is_measured(self) -> None:
        result = review_package.check_anchor_point_counts(complete_anchor_rows())
        self.assertEqual(result["status"], "measured", result)
        self.assertEqual(result["n_rows"], 5)
        self.assertEqual(result["measured_rows"], 5)
        self.assertEqual(result["missing_ids"], [])
        self.assertAlmostEqual(result["median_area_fraction_error_pct"], 8.0)

        row_3 = next(item for item in result["rows"] if item["micrograph_id"] == "3")
        self.assertAlmostEqual(float(row_3["expert_area_fraction"]), 0.5)
        self.assertAlmostEqual(float(row_3["expert_area_fraction_error_pct"]), 8.0)

    def test_zero_and_missing_totals_are_unmeasured(self) -> None:
        for label, total, reason in (
            ("zero", "0", "expert_point_count_total must be > 0"),
            ("missing", "", "expert_point_count_total is blank"),
        ):
            with self.subTest(label=label):
                rows = complete_anchor_rows()
                rows[0]["expert_point_count_total"] = total
                result = review_package.check_anchor_point_counts(rows)
                self.assertEqual(result["status"], "unmeasured")
                self.assertTrue(
                    any(item["reason"] == reason for item in result["errors"]), result
                )

    def test_non_numeric_and_non_finite_cells_are_unmeasured(self) -> None:
        rows = complete_anchor_rows()
        rows[0]["expert_point_count_dendritic"] = "many"
        rows[1]["automated_area_fraction"] = "nan"
        result = review_package.check_anchor_point_counts(rows)
        self.assertEqual(result["status"], "unmeasured")
        reasons = [item["reason"] for item in result["errors"]]
        self.assertIn("expert_point_count_dendritic is not an integer", reasons)
        self.assertIn("automated_area_fraction is not finite", reasons)

    def test_dendritic_count_cannot_exceed_total(self) -> None:
        rows = complete_anchor_rows()
        rows[0]["expert_point_count_dendritic"] = "101"
        result = review_package.check_anchor_point_counts(rows)
        self.assertEqual(result["status"], "unmeasured")
        self.assertTrue(
            any(
                item["reason"] == "expert_point_count_dendritic exceeds total"
                for item in result["errors"]
            )
        )

    def test_gated_rows_are_excluded_from_median(self) -> None:
        rows = complete_anchor_rows()
        rows[3]["product_quality_flags"] = "merged_saturated"
        rows[3]["expert_point_count_total"] = ""
        rows[4]["validation_saturated"] = "true"
        rows[4]["expert_point_count_dendritic"] = ""
        result = review_package.check_anchor_point_counts(rows)
        self.assertEqual(result["status"], "measured", result)
        self.assertEqual(result["measured_rows"], 3)
        self.assertEqual(result["missing_ids"], [])
        self.assertEqual(result["excluded"]["total"], 2)
        self.assertEqual(result["excluded"]["validation_saturated"], 1)
        self.assertEqual(result["excluded"]["merged_saturated"], 1)
        self.assertEqual(result["errors"], [])
        self.assertAlmostEqual(result["median_area_fraction_error_pct"], 4.0)

    def test_non_anchor_rows_are_ignored(self) -> None:
        rows = [
            anchor_row(6),
            anchor_row(1, alloy_system="Cu-Ni"),
        ]
        result = review_package.check_anchor_point_counts(rows)
        self.assertEqual(result["status"], "unmeasured")
        self.assertEqual(result["n_rows"], 0)
        self.assertEqual(result["missing_ids"], list(review_package.ANCHOR_IDS))

    def test_reviewer_and_date_are_required(self) -> None:
        rows = complete_anchor_rows()
        rows[0]["reviewer"] = ""
        rows[1]["reviewed_at"] = ""
        result = review_package.check_anchor_point_counts(rows)
        self.assertEqual(result["status"], "unmeasured")
        reasons = [item["reason"] for item in result["errors"]]
        self.assertIn("reviewer is blank", reasons)
        self.assertIn("reviewed_at is blank", reasons)

    def test_write_anchor_error_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "anchor_error.json"
            result = review_package.write_anchor_error(complete_anchor_rows(), path)
            loaded = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(loaded, result)
            self.assertEqual(loaded["status"], "measured")
            self.assertEqual(
                loaded["median_area_fraction_error_pct"],
                result["median_area_fraction_error_pct"],
            )

    def test_missing_review_writes_unmeasured_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "anchor_error.json"
            result = review_package.write_anchor_error([], path)
            self.assertEqual(result["status"], "unmeasured")
            self.assertEqual(result["n_rows"], 0)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["status"], "unmeasured")

    def test_generated_template_and_default_artifact_are_present(self) -> None:
        template = ROOT / "validation" / "review" / "annotation_template.csv"
        with template.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertTrue(set(review_package.POINT_COUNT_FIELDS).issubset(rows[0]))
        anchor_ids = {
            row["micrograph_id"]
            for row in rows
            if row["alloy_system"].lower() == "al-cu"
        }
        self.assertTrue(set(review_package.ANCHOR_IDS).issubset(anchor_ids))

        artifact = json.loads(
            review_package.ANCHOR_ERROR.read_text(encoding="utf-8")
        )
        self.assertIn(artifact["status"], ("measured", "unmeasured"))
        self.assertIn("median_area_fraction_error_pct", artifact)


def write_mask_artifacts(
    output: Path,
    *,
    pairs_total: int = 8,
    pairs_evaluated: int | None = None,
    error_pair: int | None = None,
    missing_metric: str | None = None,
    missing_pair: int | None = None,
    bad_value: str | None = None,
    outside_pair: int | None = None,
    missing_flag_pair: int | None = None,
    summary_within: int | None = None,
) -> None:
    output.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "pair",
        "dice",
        "iou",
        "boundary_mean_px",
        "area_fraction_relative_error",
        "error",
        "within_tolerance",
    ]
    rows: list[dict[str, str]] = []
    summary_errors: list[dict[str, str]] = []
    for index in range(pairs_total):
        pair = f"s{index:03d}"
        row = {
            "pair": pair,
            "dice": "0.95",
            "iou": "0.92",
            "boundary_mean_px": "0.5",
            "area_fraction_relative_error": "0.02",
            "error": "",
            "within_tolerance": "true",
        }
        if error_pair is not None and index == error_pair:
            row["error"] = "ValueError: bad mask"
            row["within_tolerance"] = "false"
            summary_errors.append({"pair": pair, "error": row["error"]})
        if outside_pair is not None and index == outside_pair:
            row["within_tolerance"] = "false"
        if missing_flag_pair is not None and index == missing_flag_pair:
            row["within_tolerance"] = ""
        if missing_pair is not None and index == missing_pair:
            assert missing_metric is not None
            row[missing_metric] = "" if bad_value is None else bad_value
        rows.append(row)

    with (output / "measurements.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    within = sum(1 for row in rows if row["within_tolerance"] == "true")
    summary = {
        "pairs_total": pairs_total,
        "pairs_evaluated": pairs_total if pairs_evaluated is None else pairs_evaluated,
        "pairs_within_tolerance": within if summary_within is None else summary_within,
        "errors": summary_errors,
    }
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


class MaskSignoffStatusTests(unittest.TestCase):
    def test_eight_clean_pairs_pass_and_files_stay_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_mask_artifacts(output)
            summary_bytes = (output / "summary.json").read_bytes()
            csv_bytes = (output / "measurements.csv").read_bytes()

            status = mask_evaluator.mask_signoff_status(output)

            self.assertTrue(status["passed"], status)
            self.assertEqual(status["status"], "signed_off")
            self.assertEqual(status["pairs_total"], 8)
            self.assertEqual(status["pairs_evaluated"], 8)
            self.assertEqual(status["pairs_within_tolerance"], 8)
            self.assertEqual(status["problems"], [])
            self.assertEqual((output / "summary.json").read_bytes(), summary_bytes)
            self.assertEqual((output / "measurements.csv").read_bytes(), csv_bytes)

    def test_out_of_tolerance_pair_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_mask_artifacts(output, outside_pair=2)
            status = mask_evaluator.mask_signoff_status(output)
            self.assertFalse(status["passed"])
            self.assertEqual(status["status"], "blocked")
            self.assertEqual(status["pairs_within_tolerance"], 7)
            self.assertTrue(
                any(
                    problem.get("pair") == "s002"
                    and "outside the provisional tolerance" in problem["reason"]
                    for problem in status["problems"]
                ),
                status,
            )
            self.assertTrue(
                any(
                    "pairs_within_tolerance (7) != pairs_total (8)" in problem["reason"]
                    for problem in status["problems"]
                ),
                status,
            )

    def test_row_outside_tolerance_blocks_even_when_summary_claims_all_pass(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_mask_artifacts(output, outside_pair=4, summary_within=8)
            status = mask_evaluator.mask_signoff_status(output)
            self.assertFalse(status["passed"])
            self.assertTrue(
                any(
                    problem.get("pair") == "s004"
                    and "outside the provisional tolerance" in problem["reason"]
                    for problem in status["problems"]
                ),
                status,
            )

    def test_tolerance_summary_mismatch_blocks_even_when_rows_pass(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_mask_artifacts(output, summary_within=7)
            status = mask_evaluator.mask_signoff_status(output)
            self.assertFalse(status["passed"])
            self.assertTrue(
                any(
                    "pairs_within_tolerance (7) != pairs_total (8)" in problem["reason"]
                    for problem in status["problems"]
                ),
                status,
            )

    def test_missing_tolerance_flag_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_mask_artifacts(output, missing_flag_pair=1)
            status = mask_evaluator.mask_signoff_status(output)
            self.assertFalse(status["passed"])
            self.assertTrue(
                any(
                    problem.get("pair") == "s001"
                    and "within_tolerance is missing" in problem["reason"]
                    for problem in status["problems"]
                ),
                status,
            )

    def test_one_error_row_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_mask_artifacts(output, error_pair=2)
            status = mask_evaluator.mask_signoff_status(output)
            self.assertFalse(status["passed"])
            self.assertEqual(status["status"], "blocked")
            self.assertTrue(
                any(
                    problem.get("pair") == "s002"
                    and "bad mask" in problem["reason"]
                    for problem in status["problems"]
                ),
                status,
            )

    def test_one_missing_metric_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_mask_artifacts(output, missing_metric="iou", missing_pair=1)
            status = mask_evaluator.mask_signoff_status(output)
            self.assertFalse(status["passed"])
            self.assertTrue(
                any("iou is blank" in problem["reason"] for problem in status["problems"]),
                status,
            )

    def test_non_finite_metric_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_mask_artifacts(
                output,
                missing_metric="dice",
                missing_pair=1,
                bad_value="inf",
            )
            status = mask_evaluator.mask_signoff_status(output)
            self.assertFalse(status["passed"])
            self.assertTrue(
                any("dice is blank" in problem["reason"] for problem in status["problems"]),
                status,
            )

    def test_seven_evaluated_pairs_block(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_mask_artifacts(output, pairs_evaluated=7)
            status = mask_evaluator.mask_signoff_status(output)
            self.assertFalse(status["passed"])
            reasons = [problem["reason"] for problem in status["problems"]]
            self.assertTrue(
                any("pairs_evaluated (7) != pairs_total (8)" in reason for reason in reasons),
                status,
            )
            self.assertTrue(
                any("pairs_evaluated (7) < required 8" in reason for reason in reasons),
                status,
            )

    def test_missing_artifacts_block(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            status = mask_evaluator.mask_signoff_status(Path(directory))
            self.assertFalse(status["passed"])
            reasons = [problem["reason"] for problem in status["problems"]]
            self.assertIn("missing summary.json", reasons)
            self.assertIn("missing measurements.csv", reasons)


if __name__ == "__main__":
    unittest.main()
