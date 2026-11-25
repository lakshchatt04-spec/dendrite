"""Prepare an expert-review package from the expanded validation outputs.

This script only assembles material for human judgement: contact sheets with
the automated overlays and an empty annotation template. It does not decide
whether a field is dendritic, whether a mask is correct, or whether a quality
flag is scientifically right. Those calls belong to the domain expert (#7).

Run after ``validation/anchor_expansion/run_expanded_validation.py``::

    python validation/review/make_review_package.py
"""

from __future__ import annotations

import csv
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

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


def natural_key(text: str) -> list[Any]:
    return [
        int(part) if part.isdigit() else part
        for part in re.split(r"(\d+)", text)
    ]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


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


if __name__ == "__main__":
    main()
