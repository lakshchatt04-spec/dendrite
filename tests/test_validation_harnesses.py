"""Tests for the shared validation propagation and findings gates."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from validation.propagation_gates import (
    FINDINGS_SECTION,
    KNOWN_SATURATED_ANCHOR,
    PROPAGATION_CONTROL,
    PROPAGATION_FIXTURE,
    build_propagation_summary,
    check_findings_gate,
    check_known_saturated_derivation,
    check_propagation_fixture,
    collect_unstable_variants,
    find_unlinked_unstable_variants,
    parse_findings_unstable_rows,
    render_findings_table,
)

ROOT = Path(__file__).resolve().parents[1]
ANCHOR_ROOT = ROOT / "validation" / "anchor_expansion"
CORE_ROOT = ROOT / "validation" / "core_fixes"
CORE_HARNESS = CORE_ROOT / "rerun_core_checks.py"
ANCHOR_HARNESS = ROOT / "validation" / "anchor_expansion" / "run_expanded_validation.py"


def row(
    image: str,
    variant: str,
    *,
    area_fraction: float,
    feature_count: int,
    flags: str = "",
    derived: bool = False,
    reason: str = "none",
) -> dict[str, Any]:
    return {
        "image": image,
        "variant": variant,
        "area_fraction": area_fraction,
        "feature_count": feature_count,
        "quality_flags": flags,
        "product_quality_flags": flags,
        "baseline_saturation_derived": derived,
        "saturation_reason": reason,
    }


def valid_fixture_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for image in sorted({image for image, _ in PROPAGATION_FIXTURE}):
        rows.append(
            row(
                image,
                "baseline",
                area_fraction=0.95,
                feature_count=2,
                flags="merged_saturated",
                derived=True,
                reason="direct_threshold",
            )
        )
    for image, variant in PROPAGATION_FIXTURE:
        rows.append(
            row(
                image,
                variant,
                area_fraction=0.366,
                feature_count=300,
                flags="merged_saturated",
                derived=True,
                reason="propagated_saturation",
            )
        )
    control_image, control_variant = PROPAGATION_CONTROL
    rows.append(
        row(
            control_image,
            "baseline",
            area_fraction=0.347912,
            feature_count=155,
        )
    )
    rows.append(
        row(
            control_image,
            control_variant,
            area_fraction=0.224212,
            feature_count=218,
        )
    )
    return rows


def unstable_row(image: str = "Dendritic/1.jpg", variant: str = "background_gaussian") -> dict[str, Any]:
    return {
        "image": image,
        "variant": variant,
        "area_fraction_relative_change": -0.35555,
        "feature_count_relative_change": 0.406452,
        "reasons": ["area_fraction", "feature_count"],
    }


class PropagationGateTests(unittest.TestCase):
    def test_derivation_fixture_and_control_all_pass(self) -> None:
        rows = valid_fixture_rows()
        derivation = check_known_saturated_derivation(rows)
        self.assertEqual(derivation["mismatches"], [])
        fixture = check_propagation_fixture(rows)
        self.assertTrue(fixture["passed"], fixture)
        self.assertEqual(len(fixture["flagged"]), len(PROPAGATION_FIXTURE))
        self.assertTrue(fixture["control"]["passed"])

        summary = build_propagation_summary(rows)
        self.assertTrue(summary["propagation_fix_validated"], summary)

    def test_known_saturated_mismatch_fails_loudly(self) -> None:
        rows = [row("Dendritic/11.jpg", "baseline", area_fraction=0.4, feature_count=100)]
        with self.assertRaisesRegex(RuntimeError, "Dendritic/11.jpg"):
            check_known_saturated_derivation(
                rows, ("Dendritic/11.jpg",), fail=True
            )

    def test_fixture_fails_when_one_variant_loses_inherited_flag(self) -> None:
        rows = valid_fixture_rows()
        broken = next(
            item
            for item in rows
            if (
                item["image"],
                item["variant"],
            ) == PROPAGATION_FIXTURE[0]
        )
        broken["quality_flags"] = ""
        broken["product_quality_flags"] = ""
        broken["saturation_reason"] = "none"

        fixture = check_propagation_fixture(rows)
        self.assertFalse(fixture["passed"])
        self.assertEqual(len(fixture["invalid"]), 1)
        summary = build_propagation_summary(rows)
        self.assertFalse(summary["propagation_fix_validated"])

    def test_control_stays_unflagged(self) -> None:
        rows = valid_fixture_rows()
        control_image, control_variant = PROPAGATION_CONTROL
        control = next(
            item
            for item in rows
            if (item["image"], item["variant"]) == (control_image, control_variant)
        )
        control["quality_flags"] = "merged_saturated"
        control["product_quality_flags"] = "merged_saturated"
        fixture = check_propagation_fixture(rows)
        self.assertFalse(fixture["passed"])
        self.assertFalse(fixture["control"]["passed"])

    def test_from_measurements_and_limited_runs_are_not_validated(self) -> None:
        rows = valid_fixture_rows()
        self.assertFalse(
            build_propagation_summary(rows, reuse=True)["propagation_fix_validated"]
        )
        self.assertFalse(
            build_propagation_summary(rows, limited=True)["propagation_fix_validated"]
        )

    def test_collect_unstable_variants_uses_frozen_tolerances(self) -> None:
        rows = [
            row("Dendritic/1.jpg", "baseline", area_fraction=0.4, feature_count=100),
            row("Dendritic/1.jpg", "exact_tolerance", area_fraction=0.44, feature_count=119),
            row("Dendritic/1.jpg", "over_tolerance", area_fraction=0.45, feature_count=121),
        ]
        unstable = collect_unstable_variants(rows)
        self.assertEqual([item["variant"] for item in unstable], ["over_tolerance"])
        self.assertIn("area_fraction", unstable[0]["reasons"])
        self.assertIn("feature_count", unstable[0]["reasons"])

    def test_missing_findings_section_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "FINDINGS.md"
            path.write_text("no table here\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, FINDINGS_SECTION):
                parse_findings_unstable_rows(path)


class FindingsGateTests(unittest.TestCase):
    def test_matching_findings_row_passes(self) -> None:
        target = unstable_row()
        summary = {"unstable_variants": [target]}
        table = render_findings_table([target])
        findings = (
            " # notes\n\n"
            + table
            + "\nUnrelated prose is not accepted as a substitute for a row.\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "FINDINGS.md"
            path.write_text(findings, encoding="utf-8")
            gate = check_findings_gate(summary, path)
            self.assertTrue(gate["passed"], gate)
            self.assertEqual(gate["unstable_variants"], 1)
            self.assertEqual(gate["findings_rows"], 1)

    def test_missing_findings_row_fails_closed(self) -> None:
        target = unstable_row()
        different = unstable_row(variant="threshold_+0.05")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "FINDINGS.md"
            path.write_text(render_findings_table([different]), encoding="utf-8")
            gate = check_findings_gate(
                {"unstable_variants": [target]}, path
            )
            self.assertFalse(gate["passed"])
            self.assertEqual(gate["unlinked"][0]["reason"], "missing FINDINGS row")

    def test_blank_reviewer_fails_closed(self) -> None:
        target = unstable_row()
        table = render_findings_table([target], reviewer="")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "FINDINGS.md"
            path.write_text(table, encoding="utf-8")
            unlinked = find_unlinked_unstable_variants(
                [target], parse_findings_unstable_rows(path)
            )
            self.assertEqual(unlinked[0]["reason"], "blank reviewer or note")

    def test_real_recorded_unstable_variants_are_linked(self) -> None:
        for summary_path in (CORE_ROOT / "summary.json", ANCHOR_ROOT / "summary.json"):
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            propagation = summary["propagation"]
            gate = check_findings_gate(propagation, ANCHOR_ROOT / "FINDINGS.md")
            self.assertGreater(len(propagation["unstable_variants"]), 0)
            self.assertTrue(gate["passed"], gate)
            self.assertEqual(
                gate["unstable_variants"], len(propagation["unstable_variants"])
            )


class HarnessCallSiteTests(unittest.TestCase):
    def test_two_pass_label_reaches_every_variant_in_both_harnesses(self) -> None:
        core = CORE_HARNESS.read_text(encoding="utf-8")
        anchor = ANCHOR_HARNESS.read_text(encoding="utf-8")
        self.assertIn("baseline_saturation=None", core)
        self.assertIn("baseline_saturation=derived", core)
        self.assertIn("REUSE_MEASUREMENTS", core)
        self.assertIn("baseline_saturation=None", anchor)
        self.assertIn("baseline_saturation=derived_label", anchor)
        self.assertIn("limited=args.limit is not None", anchor)
        self.assertIn("propagation_fix_validated", core)
        self.assertIn("propagation_fix_validated", anchor)
        self.assertIn("check_findings_gate", core)
        self.assertIn("check_findings_gate", anchor)

    def test_single_threshold_source_has_no_inline_duplicates(self) -> None:
        analysis = (ROOT / "dendrite" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("MERGED_AREA_FRACTION_THRESHOLD = 0.9", analysis)
        self.assertIn("MERGED_FEATURE_COUNT_THRESHOLD = 3", analysis)
        self.assertIn("def derive_baseline_saturation(", analysis)
        self.assertIn("derive_baseline_saturation(primary_result)", analysis)

        for relative in (
            "dendrite/calibration.py",
            "validation/core_fixes/rerun_core_checks.py",
            "validation/anchor_expansion/run_expanded_validation.py",
            "validation/propagation_gates.py",
        ):
            source = (ROOT / relative).read_text(encoding="utf-8")
            self.assertRegex(source, r"derive_baseline_saturation")
            self.assertNotRegex(source, r"(?<![\d.])0\.9(?!\d)")
            self.assertNotRegex(source, r"feature_count\s*(?:<=|≤)\s*3\b")

    def test_known_saturated_sets_are_shared(self) -> None:
        core = CORE_HARNESS.read_text(encoding="utf-8")
        anchor = ANCHOR_HARNESS.read_text(encoding="utf-8")
        self.assertIn("KNOWN_SATURATED_CORE", core)
        self.assertIn("KNOWN_SATURATED_ANCHOR", anchor)
        self.assertIn("Dendritic/12.2.jpg", ", ".join(KNOWN_SATURATED_ANCHOR))


if __name__ == "__main__":
    unittest.main()
