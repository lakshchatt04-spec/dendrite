"""Prepare an expert-review package from the expanded validation outputs.

This script assembles material for human judgement: contact sheets with the
automated overlays and an annotation template. It also computes the
deterministic Al-Cu point-count summary from a filled review, but it does not
decide whether a field is dendritic, whether a mask is correct, or whether a
quality flag is scientifically right. Those calls belong to the domain expert
(#7).

Run after ``validation/anchor_expansion/run_expanded_validation.py``::

    python validation/review/make_review_package.py
"""

from __future__ import annotations

import csv
import json
import math
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw  # noqa: E402

EXPANSION_ROOT = ROOT / "validation" / "anchor_expansion"
REVIEW_ROOT = ROOT / "validation" / "review"
SHEET_ROOT = REVIEW_ROOT / "contact_sheets"
OVERLAY_ROOT = REVIEW_ROOT / "overlays"
MANIFEST = EXPANSION_ROOT / "manifest.csv"
MEASUREMENTS = EXPANSION_ROOT / "measurements.csv"

TILE_WIDTH = 240
TILE_HEIGHT = 180
CAPTION_HEIGHT = 46
COLUMNS = 4
PER_SHEET = 12

ANCHOR_IDS = ("1", "2", "3", "4", "5")
POINT_COUNT_FIELDS = (
    "expert_point_count_dendritic",
    "expert_point_count_total",
    "expert_area_fraction",
    "expert_area_fraction_error_pct",
)
ANNOTATION_FILLED = REVIEW_ROOT / "annotation_filled.csv"
ANCHOR_ERROR = REVIEW_ROOT / "anchor_error.json"


def natural_key(text: str) -> list[Any]:
    return [
        int(part) if part.isdigit() else part
        for part in re.split(r"(\d+)", text)
    ]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _as_bool(value: Any) -> bool:
    return str(value if value is not None else "").strip().lower() in {
        "true",
        "1",
        "yes",
    }


def _flag_set(value: Any) -> set[str]:
    return {
        part.strip().lower()
        for part in re.split(r"[|;,\s]+", str(value if value is not None else ""))
        if part.strip()
    }


def _integer(
    value: Any, label: str, image: str, errors: list[dict[str, str]]
) -> int | None:
    text = str(value if value is not None else "").strip()
    if not text:
        errors.append({"image": image, "reason": f"{label} is blank"})
        return None
    try:
        return int(text)
    except (TypeError, ValueError):
        errors.append({"image": image, "reason": f"{label} is not an integer"})
        return None


def _finite_float(
    value: Any, label: str, image: str, errors: list[dict[str, str]]
) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        errors.append({"image": image, "reason": f"{label} is not numeric"})
        return None
    if not math.isfinite(number):
        errors.append({"image": image, "reason": f"{label} is not finite"})
        return None
    return number


def check_anchor_point_counts(
    rows: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    """Check Al-Cu ID 1-5 point counts without assuming a reviewer signed off.

    Gated rows (``validation_saturated=true`` or a ``merged_saturated`` product
    flag) are excluded from the median. Every required ID must be represented,
    every reviewed row must name a reviewer/date, and every non-gated row must
    carry valid positive integer counts. Otherwise the criterion is unmeasured.
    """
    anchor_rows = [
        dict(row)
        for row in rows
        if str(row.get("alloy_system", "")).strip().lower() == "al-cu"
        and str(row.get("micrograph_id", "")).strip() in ANCHOR_IDS
    ]
    errors: list[dict[str, str]] = []
    measured: list[float] = []
    seen_ids: set[str] = set()
    excluded_saturated = 0
    excluded_gated_flags = 0
    excluded_total = 0

    for row in anchor_rows:
        image = str(row.get("image", "")).strip()
        micrograph_id = str(row.get("micrograph_id", "")).strip()
        seen_ids.add(micrograph_id)
        if not str(row.get("reviewer", "")).strip():
            errors.append({"image": image, "reason": "reviewer is blank"})
        if not str(row.get("reviewed_at", "")).strip():
            errors.append({"image": image, "reason": "reviewed_at is blank"})

        saturated = _as_bool(row.get("validation_saturated"))
        gated_flag = "merged_saturated" in _flag_set(row.get("product_quality_flags"))
        if saturated:
            excluded_saturated += 1
        if gated_flag:
            excluded_gated_flags += 1
        if saturated or gated_flag:
            excluded_total += 1
            continue

        dendritic = _integer(
            row.get("expert_point_count_dendritic"),
            "expert_point_count_dendritic",
            image,
            errors,
        )
        total = _integer(
            row.get("expert_point_count_total"),
            "expert_point_count_total",
            image,
            errors,
        )
        if dendritic is None or total is None:
            continue
        if total <= 0:
            errors.append({"image": image, "reason": "expert_point_count_total must be > 0"})
            continue
        if dendritic < 0:
            errors.append(
                {"image": image, "reason": "expert_point_count_dendritic must be >= 0"}
            )
            continue
        if dendritic > total:
            errors.append(
                {"image": image, "reason": "expert_point_count_dendritic exceeds total"}
            )
            continue
        if dendritic == 0:
            errors.append(
                {"image": image, "reason": "expert point count has zero dendritic area"}
            )
            continue

        automated = _finite_float(
            row.get("automated_area_fraction"),
            "automated_area_fraction",
            image,
            errors,
        )
        if automated is None:
            continue
        expert_fraction = dendritic / total
        error_pct = abs(automated - expert_fraction) / expert_fraction * 100.0
        row["expert_area_fraction"] = expert_fraction
        row["expert_area_fraction_error_pct"] = error_pct
        measured.append(error_pct)

    missing_ids = [anchor_id for anchor_id in ANCHOR_IDS if anchor_id not in seen_ids]
    status = "measured" if not errors and not missing_ids and measured else "unmeasured"
    median = statistics.median(measured) if status == "measured" else None
    return {
        "status": status,
        "median": median,
        "median_area_fraction_error_pct": median,
        "n_rows": len(anchor_rows),
        "measured_rows": len(measured),
        "required_ids": list(ANCHOR_IDS),
        "missing_ids": missing_ids,
        "rows": anchor_rows,
        "excluded": {
            "validation_saturated": excluded_saturated,
            "merged_saturated": excluded_gated_flags,
            "total": excluded_total,
        },
        "excluded_saturated": excluded_saturated,
        "excluded_gated_flags": excluded_gated_flags,
        "errors": errors,
        "interpretation": (
            "Descriptive point-count check, not a statistical acceptance test; "
            "a named domain reviewer remains an external sign-off blocker."
        ),
    }


def write_anchor_error(
    rows: Iterable[Mapping[str, Any]], path: Path = ANCHOR_ERROR
) -> dict[str, Any]:
    """Write the deterministic anchor point-count result to ``anchor_error.json``."""
    result = check_anchor_point_counts(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return result


def safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", text)


def overlay_path(image: str) -> Path:
    return OVERLAY_ROOT / (image.replace("/", "__") + ".png")


def build_annotation_template(
    manifest: list[dict[str, str]],
    baselines: dict[str, dict[str, str]],
) -> Path:
    fields = [
        "image",
        "group",
        "alloy_system",
        "micrograph_id",
        "expected_label",
        "microscopy",
        "scale_bar_px",
        "um_per_px",
        "overlay_path",
        "automated_area_fraction",
        "automated_feature_count",
        "validation_saturated",
        "product_quality_flags",
        "expert_is_dendritic",
        "expert_mask_boundary_ok",
        "expert_saturated_agreement",
        "expert_point_count_dendritic",
        "expert_point_count_total",
        "expert_area_fraction",
        "expert_area_fraction_error_pct",
        "expert_notes",
        "reviewer",
        "reviewed_at",
    ]
    target = REVIEW_ROOT / "annotation_template.csv"
    selected = [row for row in manifest if row["reason"] == "selected"]
    selected.sort(key=lambda row: (row["alloy_system"], natural_key(row["image"])))
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in selected:
            result = baselines.get(row["image"], {})
            writer.writerow(
                {
                    "image": row["image"],
                    "group": row["group"],
                    "alloy_system": row["alloy_system"],
                    "micrograph_id": row["micrograph_id"],
                    "expected_label": row["expected_label"],
                    "microscopy": row["microscopy"],
                    "scale_bar_px": row["bar_px"],
                    "um_per_px": row["um_per_px"],
                    "overlay_path": str(overlay_path(row["image"]).relative_to(ROOT)),
                    "automated_area_fraction": result.get("dendrite_area_fraction", ""),
                    "automated_feature_count": result.get("feature_count", ""),
                    "validation_saturated": result.get("validation_saturated", ""),
                    "product_quality_flags": result.get("product_quality_flags", ""),
                    "expert_is_dendritic": "",
                    "expert_mask_boundary_ok": "",
                    "expert_saturated_agreement": "",
                    "expert_point_count_dendritic": "",
                    "expert_point_count_total": "",
                    "expert_area_fraction": "",
                    "expert_area_fraction_error_pct": "",
                    "expert_notes": "",
                    "reviewer": "",
                    "reviewed_at": "",
                }
            )
    return target


def caption(row: dict[str, str], baseline: dict[str, str]) -> list[str]:
    area = baseline.get("dendrite_area_fraction", "")
    area_text = f"{float(area):.3f}" if area else "n/a"
    count = baseline.get("feature_count", "n/a")
    flags = baseline.get("product_quality_flags", "")
    saturated = "SAT" if baseline.get("validation_saturated") == "True" else ""
    marker = " ".join(part for part in (saturated, flags) if part)
    return [
        row["image"],
        f"area {area_text}  features {count}",
        marker or row["expected_label"],
    ]


def build_contact_sheets(
    manifest: list[dict[str, str]],
    baselines: dict[str, dict[str, str]],
) -> list[Path]:
    SHEET_ROOT.mkdir(parents=True, exist_ok=True)
    groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in manifest:
        if row["reason"] == "selected":
            groups[(row["alloy_system"], row["expected_label"])].append(row)

    written: list[Path] = []
    for (system, label), rows in sorted(groups.items()):
        rows.sort(key=lambda row: natural_key(row["image"]))
        for page, start in enumerate(range(0, len(rows), PER_SHEET), start=1):
            chunk = rows[start : start + PER_SHEET]
            rows_per_page = min(COLUMNS, len(chunk))
            canvas_width = TILE_WIDTH * rows_per_page
            canvas_height = (TILE_HEIGHT + CAPTION_HEIGHT) * min(
                math.ceil(len(chunk) / COLUMNS), 3
            )
            sheet = Image.new("RGB", (canvas_width, canvas_height), (32, 32, 32))
            draw = ImageDraw.Draw(sheet)
            for index, row in enumerate(chunk):
                x = (index % COLUMNS) * TILE_WIDTH
                y = (index // COLUMNS) * (TILE_HEIGHT + CAPTION_HEIGHT)
                path = overlay_path(row["image"])
                if path.exists():
                    with Image.open(path) as source:
                        thumb = source.convert("RGB")
                        thumb.thumbnail((TILE_WIDTH, TILE_HEIGHT))
                        sheet.paste(thumb, (x, y))
                else:
                    draw.rectangle(
                        (x, y, x + TILE_WIDTH, y + TILE_HEIGHT), fill=(72, 72, 72)
                    )
                    draw.text((x + 8, y + 8), "overlay missing", fill=(255, 255, 255))
                for line_number, line in enumerate(caption(row, baselines.get(row["image"], {}))):
                    draw.text(
                        (x + 4, y + TILE_HEIGHT + 2 + line_number * 13),
                        line[:38],
                        fill=(235, 235, 235),
                    )
            target = SHEET_ROOT / (
                f"{safe_name(system)}__{safe_name(label)}__{page}.png"
            )
            sheet.save(target)
            written.append(target)
    return written


def main() -> None:
    if not MANIFEST.exists() or not MEASUREMENTS.exists():
        raise SystemExit(
            "Run validation/anchor_expansion/run_expanded_validation.py first."
        )
    manifest = read_csv(MANIFEST)
    measurements = read_csv(MEASUREMENTS)
    baselines = {
        row["image"]: row for row in measurements if row["variant"] == "baseline"
    }

    template = build_annotation_template(manifest, baselines)
    sheets = build_contact_sheets(manifest, baselines)
    template_rows = sum(1 for _ in template.open(encoding="utf-8")) - 1
    print(f"wrote {template} ({template_rows} template rows)")
    for sheet in sheets:
        print(f"wrote {sheet}")

    # A stale "measured" artifact must not survive a missing or incomplete
    # filled review, so always rewrite it from the exact input available now.
    anchor_rows = read_csv(ANNOTATION_FILLED) if ANNOTATION_FILLED.exists() else []
    anchor_result = write_anchor_error(anchor_rows)
    median = anchor_result["median_area_fraction_error_pct"]
    print(
        f"wrote {ANCHOR_ERROR} ({anchor_result['status']}; "
        f"median_area_fraction_error_pct={median})"
    )


if __name__ == "__main__":
    main()
