"""Shared validation gates for saturation propagation and stability notes.

These helpers keep the threshold derivation in ``dendrite.analysis`` and give
both validation harnesses one implementation for:

* checking that known-saturated baselines derive the inherited label;
* proving the five previously unflagged variants now inherit
  ``merged_saturated`` while the non-saturated Gaussian control stays clean;
* listing real-image variants outside the frozen stability tolerances; and
* requiring a matching, machine-readable ``FINDINGS.md`` row for each one.

No threshold is re-derived here. ``--from-measurements`` runs are explicitly
marked as not validating the propagation fix because they reuse older rows.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

from dendrite.analysis import STABILITY_TOLERANCE, derive_baseline_saturation

KNOWN_SATURATED_CORE = (
    "Dendritic/11.jpg",
    "Dendritic/12.1.jpg",
    "Dendritic/13.jpg",
    "Dendritic/5.1.jpg",
)
KNOWN_SATURATED_ANCHOR = (
    "Dendritic/5.1.jpg",
    "Dendritic/11.jpg",
    "Dendritic/12.1.jpg",
    "Dendritic/12.2.jpg",
    "Dendritic/13.jpg",
    "Non-Dendritic/000659.gif",
    "Non-Dendritic/9.4.jpg",
)

PROPAGATION_FIXTURE = (
    ("Dendritic/5.1.jpg", "background_gaussian"),
    ("Dendritic/5.1.jpg", "background_radius_15"),
    ("Dendritic/11.jpg", "background_gaussian"),
    ("Dendritic/12.1.jpg", "background_gaussian"),
    ("Dendritic/13.jpg", "background_gaussian"),
)
PROPAGATION_CONTROL = ("Dendritic/1.1.jpg", "background_gaussian")

FINDINGS_SECTION = "## Unstable-variant justifications"
FINDINGS_COLUMNS = (
    "Image ID",
    "Variant",
    "Area delta",
    "Count delta",
    "Reviewer",
    "Note",
)


def as_bool(value: Any) -> bool:
    """Read a boolean from a Python value or a CSV cell without coercion."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


def row_has_flag(row: Mapping[str, Any], flag: str) -> bool:
    """Recognise flags stored as a list, space string or pipe-delimited string."""
    raw = row.get("quality_flags", row.get("product_quality_flags", ""))
    if isinstance(raw, (list, tuple, set)):
        return flag in {str(item) for item in raw}
    return flag in {part for part in re.split(r"[|\s]+", str(raw)) if part}


def relative_change(value: Any, reference: Any) -> float | None:
    """Return ``(value - reference) / reference`` or ``None`` if undefined."""
    if value is None or reference is None:
        return None
    try:
        current = float(value)
        baseline = float(reference)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(current) or not math.isfinite(baseline):
        return None
    if abs(baseline) < 1e-12:
        return None
    return (current - baseline) / baseline


def collect_unstable_variants(
    rows: Iterable[Mapping[str, Any]],
    *,
    area_key: str = "area_fraction",
    count_key: str = "feature_count",
) -> list[dict[str, Any]]:
    """List per-image variants outside the frozen stability tolerances."""
    materialised = [dict(row) for row in rows]
    by_key = {
        (row["image"], row["variant"]): row
        for row in materialised
        if "image" in row and "variant" in row
    }
    unstable: list[dict[str, Any]] = []
    for row in materialised:
        if row.get("variant") == "baseline":
            continue
        baseline = by_key.get((row.get("image"), "baseline"))
        if baseline is None:
            continue
        area_delta = relative_change(row.get(area_key), baseline.get(area_key))
        count_delta = relative_change(row.get(count_key), baseline.get(count_key))
        reasons: list[str] = []
        if area_delta is not None and abs(area_delta) > STABILITY_TOLERANCE["area_fraction"]:
            reasons.append("area_fraction")
        if count_delta is not None and abs(count_delta) > STABILITY_TOLERANCE["feature_count"]:
            reasons.append("feature_count")
        if reasons:
            unstable.append(
                {
                    "image": row["image"],
                    "variant": row["variant"],
                    "area_fraction_relative_change": area_delta,
                    "feature_count_relative_change": count_delta,
                    "reasons": reasons,
                }
            )
    unstable.sort(key=lambda item: (str(item["image"]), str(item["variant"])))
    return unstable


def check_known_saturated_derivation(
    baseline_rows: Iterable[Mapping[str, Any]],
    known_images: Iterable[str] = KNOWN_SATURATED_CORE,
    *,
    area_key: str = "dendrite_area_fraction",
    fail: bool = False,
) -> dict[str, Any]:
    """Verify that every known-saturated baseline derives ``True``.

    The derivation itself always comes from ``dendrite.analysis``; a recorded
    ``baseline_saturation_derived`` cell is checked for agreement when present.
    """
    by_image = {
        row["image"]: row
        for row in baseline_rows
        if row.get("variant") == "baseline" and "image" in row
    }
    expected = sorted(set(known_images))
    mismatches: list[dict[str, Any]] = []
    checked: list[dict[str, Any]] = []
    for image in expected:
        row = by_image.get(image)
        if row is None:
            mismatches.append({"image": image, "reason": "missing baseline row"})
            continue
        area_fraction = row.get(area_key, row.get("dendrite_area_fraction"))
        feature_count = row.get("feature_count")
        derived = derive_baseline_saturation(
            {
                "dendrite_area_fraction": area_fraction,
                "feature_count": feature_count,
            }
        )
        recorded = row.get("baseline_saturation_derived")
        entry = {
            "image": image,
            "derived": derived,
            "recorded": recorded if recorded is None else as_bool(recorded),
            "area_fraction": area_fraction,
            "feature_count": feature_count,
        }
        checked.append(entry)
        if not derived:
            entry["reason"] = "derive_baseline_saturation returned False"
            mismatches.append(entry)
        elif recorded is not None and not as_bool(recorded):
            entry["reason"] = "recorded baseline_saturation_derived is False"
            mismatches.append(entry)
    if fail and mismatches:
        detail = ", ".join(
            f"{item['image']} ({item['reason']})" for item in mismatches
        )
        raise RuntimeError(f"known-saturated baseline derivation mismatch: {detail}")
    return {
        "known_saturated_images": expected,
        "checked": len(expected),
        "rows": checked,
        "mismatches": mismatches,
    }


def check_propagation_fixture(
    rows: Iterable[Mapping[str, Any]],
    *,
    fixture: Iterable[tuple[str, str]] = PROPAGATION_FIXTURE,
    control: tuple[str, str] = PROPAGATION_CONTROL,
) -> dict[str, Any]:
    """Verify the five inherited flags and the clean Gaussian control."""
    by_key = {
        (row.get("image"), row.get("variant")): row
        for row in rows
    }
    expected = list(fixture)
    flagged: list[dict[str, str]] = []
    invalid: list[dict[str, Any]] = []
    for image, variant in expected:
        row = by_key.get((image, variant))
        if row is None:
            invalid.append({"image": image, "variant": variant, "reason": "missing row"})
            continue
        reason = str(row.get("saturation_reason", "none"))
        if not row_has_flag(row, "merged_saturated") or reason == "none":
            invalid.append(
                {
                    "image": image,
                    "variant": variant,
                    "reason": "merged_saturated/saturation_reason not inherited",
                    "saturation_reason": reason,
                }
            )
        else:
            flagged.append({"image": image, "variant": variant, "saturation_reason": reason})

    control_row = by_key.get(control)
    control_ok = (
        control_row is not None
        and not row_has_flag(control_row, "merged_saturated")
        and not as_bool(control_row.get("baseline_saturation_derived"))
    )
    control_result = {
        "image": control[0],
        "variant": control[1],
        "passed": control_ok,
    }
    if control_row is None:
        control_result["reason"] = "missing control row"
    elif not control_ok:
        control_result["reason"] = "control was flagged or derived saturated"
    passed = not invalid and control_ok and len(flagged) == len(expected)
    return {
        "expected_flagged": [
            {"image": image, "variant": variant} for image, variant in expected
        ],
        "flagged": flagged,
        "invalid": invalid,
        "control": control_result,
        "passed": passed,
    }


def build_propagation_summary(
    rows: Iterable[Mapping[str, Any]],
    *,
    known_images: Iterable[str] = KNOWN_SATURATED_CORE,
    reuse: bool = False,
    limited: bool = False,
    area_key: str = "area_fraction",
) -> dict[str, Any]:
    """Build the machine-readable propagation gate for a harness summary."""
    materialised = [dict(row) for row in rows]
    derivation = check_known_saturated_derivation(
        materialised, known_images, area_key=area_key
    )
    fixture = check_propagation_fixture(materialised)
    validated = bool(
        not reuse
        and not limited
        and not derivation["mismatches"]
        and fixture["passed"]
    )
    return {
        "propagation_fix_validated": validated,
        "from_measurements": bool(reuse),
        "limited_run": bool(limited),
        "known_saturated_derivation": derivation,
        "fixture": fixture,
        "unstable_variants": collect_unstable_variants(
            materialised, area_key=area_key
        ),
    }


def parse_findings_unstable_rows(source: str | Path) -> list[dict[str, str]]:
    """Parse the machine-readable unstable-variant table from FINDINGS.md."""
    if isinstance(source, Path) or (isinstance(source, str) and "\n" not in source):
        text = Path(source).read_text(encoding="utf-8")
    else:
        text = source
    lines = text.splitlines()
    try:
        start = next(
            index
            for index, line in enumerate(lines)
            if line.strip() == FINDINGS_SECTION
        )
    except StopIteration as exc:
        raise ValueError(f"missing FINDINGS section: {FINDINGS_SECTION}") from exc

    table: list[str] = []
    for line in lines[start + 1 :]:
        stripped = line.strip()
        if stripped.startswith("|"):
            table.append(stripped)
        elif table:
            break

    if len(table) < 2:
        raise ValueError(f"empty FINDINGS table: {FINDINGS_SECTION}")
    header = [cell.strip() for cell in table[0].strip("|").split("|")]
    missing = [column for column in FINDINGS_COLUMNS if column not in header]
    if missing:
        raise ValueError(f"FINDINGS table missing columns: {', '.join(missing)}")
    indexes = {column: header.index(column) for column in FINDINGS_COLUMNS}

    rows: list[dict[str, str]] = []
    for line in table[1:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if all(set(cell) <= {"-", ":"} for cell in cells):
            continue
        if len(cells) != len(header):
            continue
        rows.append({column: cells[indexes[column]] for column in FINDINGS_COLUMNS})
    return rows


def find_unlinked_unstable_variants(
    unstable_rows: Iterable[Mapping[str, Any]],
    findings_rows: Iterable[Mapping[str, str]],
) -> list[dict[str, Any]]:
    """Return unstable variants without a complete, matching FINDINGS row."""
    by_key: dict[tuple[str, str], Mapping[str, str]] = {}
    for row in findings_rows:
        key = (str(row.get("Image ID", "")).strip(), str(row.get("Variant", "")).strip())
        by_key[key] = row

    unlinked: list[dict[str, Any]] = []
    for row in unstable_rows:
        key = (str(row["image"]), str(row["variant"]))
        finding = by_key.get(key)
        if finding is None:
            unlinked.append({"image": key[0], "variant": key[1], "reason": "missing FINDINGS row"})
            continue
        if not str(finding.get("Reviewer", "")).strip() or not str(finding.get("Note", "")).strip():
            unlinked.append(
                {"image": key[0], "variant": key[1], "reason": "blank reviewer or note"}
            )
            continue
        delta_failures: list[str] = []
        for summary_key, findings_key in (
            ("area_fraction_relative_change", "Area delta"),
            ("feature_count_relative_change", "Count delta"),
        ):
            expected = row.get(summary_key)
            if expected is None:
                continue
            try:
                actual = float(str(finding.get(findings_key, "")).strip())
            except ValueError:
                delta_failures.append(findings_key)
                continue
            if not math.isclose(float(expected), actual, abs_tol=0.01, rel_tol=0.05):
                delta_failures.append(findings_key)
        if delta_failures:
            unlinked.append(
                {
                    "image": key[0],
                    "variant": key[1],
                    "reason": "delta mismatch: " + ", ".join(delta_failures),
                }
            )
    return unlinked


def render_findings_table(
    unstable_rows: Iterable[Mapping[str, Any]],
    *,
    reviewer: str = "pending-domain-reviewer",
    note: str = (
        "Blocked on a named domain reviewer; sensitivity diagnostic only, "
        "not measurement-accuracy evidence."
    ),
) -> str:
    """Render the stable machine-readable FINDINGS table body."""

    def delta(value: Any) -> str:
        if value is None:
            return "n/a"
        return f"{float(value):.6f}"

    lines = [
        FINDINGS_SECTION,
        "",
        "| " + " | ".join(FINDINGS_COLUMNS) + " |",
        "|" + "|".join("---" for _ in FINDINGS_COLUMNS) + "|",
    ]
    for row in unstable_rows:
        cells = (
            str(row["image"]),
            str(row["variant"]),
            delta(row.get("area_fraction_relative_change")),
            delta(row.get("feature_count_relative_change")),
            reviewer,
            note,
        )
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def check_findings_gate(
    summary: Mapping[str, Any], findings_path: str | Path
) -> dict[str, Any]:
    """Check that every recorded unstable variant is linked in FINDINGS.md."""
    unstable = list(summary.get("unstable_variants", []))
    findings = parse_findings_unstable_rows(findings_path)
    unlinked = find_unlinked_unstable_variants(unstable, findings)
    return {
        "unstable_variants": len(unstable),
        "findings_rows": len(findings),
        "unlinked": unlinked,
        "passed": not unlinked,
    }
