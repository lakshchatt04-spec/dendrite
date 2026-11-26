"""Read-back checks for the accepted documentation obligations (D35/D46)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from dendrite.report import REPORT_NOTES

ROOT = Path(__file__).resolve().parents[1]
CAVEAT = "the selected regions look like dendrites under these settings"


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class DocumentationContractTests(unittest.TestCase):
    def assert_all(self, text: str, needles: tuple[str, ...]) -> None:
        haystack = normalized(text)
        for needle in needles:
            with self.subTest(needle=needle):
                self.assertIn(normalized(needle), haystack)

    def test_readme_quickstart_is_copy_pasteable_and_time_bounded(self) -> None:
        self.assert_all(
            read("README.md"),
            (
                "## Getting started (five steps)",
                "under 5 minutes",
                CAVEAT,
                "analyze_image(image, baseline_saturation=None)",
                "analyze_image(image, baseline_saturation=False)",
                "analyze_image(image, baseline_saturation=True)",
                "propagated_saturation",
                "unstable_feature_count",
                "include_uncertainty=false",
                "11 segmentations",
                "smoke timing budget is under 10 s",
                "fixed-v1-constants",
            ),
        )

    def test_api_contract_documents_quickstart_and_fixed_surface(self) -> None:
        self.assert_all(
            read("API.md"),
            (
                "## Getting started (five steps)",
                "TTHW target",
                CAVEAT,
                "analyze_image(image, baseline_saturation=None)",
                "analyze_image(image, baseline_saturation=False)",
                "analyze_image(image, baseline_saturation=True)",
                "Read the decision table below",
                "Python/SDK keyword",
                "not an HTTP form field",
                "400 invalid_settings",
                "BASELINE_SATURATION_INVALID",
                "API.md#baseline_saturation",
                "propagated_saturation",
                "unstable_feature_count",
                "## Fixed v1 constants",
                "feature_count <= 3",
                "20%",
                "11 runs",
                "Dice ≥ 0.85",
                "IoU ≥ 0.74",
            ),
        )

    def test_report_notes_carry_the_measurement_only_caveat(self) -> None:
        self.assert_all(
            REPORT_NOTES,
            ("Scope caveat", CAVEAT, "does not classify micrographs"),
        )

    def test_validation_documents_process_gate_and_caveats(self) -> None:
        self.assert_all(
            read("VALIDATION.md"),
            (
                "exit-0 behaviour",
                "Exit 0 is **not** sign-off acceptance",
                "mask_signoff_status(output_dir)",
                "pairs_evaluated < 8",
                "pairs_evaluated != pairs_total",
                "blank, non-numeric or non-finite",
                "acquire or correct",
                "rerun `evaluate_masks.py` once",
                "rerun `make_review_package.py` once",
                "optical-modality overlap remains **unmeasured**",
                "descriptive check**, not a statistical acceptance test",
                "Gawert & Bähr supports general ~10% metallographic precision",
                "Fe–C–X images in the archive are negative controls, not an anchor",
                "## Fixed v1 constants",
            ),
        )

    def test_todos_keeps_blockers_deferrals_and_resolved_gate(self) -> None:
        self.assert_all(
            read("TODOS.md"),
            (
                "## External sign-off blockers (blocking)",
                "Acquire optical-modality masks",
                "## Fixed v1 constants (not override points)",
                "Analysis-core CLI",
                "Community channel",
                "DX measurement instrumentation",
                "resolved at gate_rev=1",
                "keep `evaluate_masks.py` exit 0",
            ),
        )

    def test_findings_records_dataset_roles_and_gate_limits(self) -> None:
        self.assert_all(
            read("validation/anchor_expansion/FINDINGS.md"),
            (
                "## Evidence boundaries and dataset roles",
                "general ~10% metallographic precision only",
                "optical overlap is unmeasured",
                "2D optical fields precede 3D/XCT-first work",
                "Fe–C–X images are negative controls",
                "descriptive check, not a statistical acceptance test",
            ),
        )


if __name__ == "__main__":
    unittest.main()
