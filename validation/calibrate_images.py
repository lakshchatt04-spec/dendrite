"""Detect scale bars and derive microns-per-pixel for the local dataset."""

from __future__ import annotations

import csv
import re
import statistics
from pathlib import Path

import numpy as np
from PIL import Image

IMAGE_ROOT = Path("data/images")
METADATA_CSV = Path("data/metadata.csv")
CALIBRATION_CSV = Path("data/calibration.csv")

MIN_BAR_PX = 20
MIN_BAR_ROWS = 2

metadata_by_id = {}
with METADATA_CSV.open(encoding="utf-8", newline="") as handle:
    for row in csv.DictReader(handle):
        metadata_by_id[int(row["micrograph_id"])] = row


def longest_run(mask: np.ndarray) -> tuple[int, int] | None:
    padded = np.pad(mask.astype(bool), (1, 1), constant_values=False)
    changes = np.flatnonzero(padded[1:] != padded[:-1])
    if changes.size < 2:
        return None
    pairs = zip(changes[::2], changes[1::2])
    return max(pairs, key=lambda pair: pair[1] - pair[0], default=None)


def detect_bar(gray: np.ndarray) -> dict[str, object] | None:
    h, w = gray.shape
    clusters: list[dict[str, object]] = []

    for polarity, mask in (("white", gray >= 248), ("black", gray <= 8)):
        rows: list[tuple[int, int, int]] = []
        for y in range(h):
            run = longest_run(mask[y])
            if run is None:
                continue
            start, end = run
            length = end - start
            if length < MIN_BAR_PX or start == 0 or end == w:
                continue
            rows.append((y, start, end))

        if not rows:
            continue

        groups: list[list[tuple[int, int, int]]] = [[rows[0]]]
        for row in rows[1:]:
            current = groups[-1]
            if row[0] == current[-1][0] + 1 and abs(row[1] - current[-1][1]) <= 5 and abs(row[2] - current[-1][2]) <= 5:
                current.append(row)
            else:
                groups.append([row])

        for group in groups:
            if len(group) < MIN_BAR_ROWS:
                continue
            lengths = [end - start for _, start, end in group]
            length = int(round(statistics.median(lengths)))
            starts = [start for _, start, _ in group]
            ends = [end for _, _, end in group]
            y0, y1 = group[0][0], group[-1][0]
            y_frac = (y0 + y1) / (2 * h)
            edge_bonus = max(0.0, 0.3 - min(y_frac, 1 - y_frac))
            score = length * len(group) * (1 + 2 * edge_bonus)
            clusters.append(
                {
                    "polarity": polarity,
                    "bar_px": length,
                    "bar_x0": int(round(statistics.median(starts))),
                    "bar_x1": int(round(statistics.median(ends))),
                    "bar_y0": y0,
                    "bar_y1": y1,
                    "bar_height_px": len(group),
                    "bar_y_fraction": round(y_frac, 3),
                    "score": score,
                }
            )

    if not clusters:
        return None
    return max(clusters, key=lambda item: float(item["score"]))


def micrograph_id(path: Path) -> int:
    match = re.match(r"(\d+)", path.name)
    if not match:
        raise ValueError(f"No micrograph id in {path.name}")
    return int(match.group(1))


def main() -> None:
    rows: list[dict[str, object]] = []
    for label in ("Dendritic", "Non-Dendritic"):
        for path in sorted((IMAGE_ROOT / label).glob("*")):
            if path.suffix.lower() not in {".jpg", ".jpeg", ".gif", ".png"}:
                continue
            gray = np.asarray(Image.open(path).convert("L"), dtype=np.float32)
            bar = detect_bar(gray)
            mid = micrograph_id(path)
            meta = metadata_by_id[mid]
            scale_um = float(meta["scale_bar_um"])
            row: dict[str, object] = {
                "image": f"{label}/{path.name}",
                "label": "dendritic" if label == "Dendritic" else "non-dendritic",
                "micrograph_id": mid,
                "width_px": gray.shape[1],
                "height_px": gray.shape[0],
                "scale_bar_um": scale_um,
                "microscopy": meta["microscopy"],
                "alloy_system": meta["alloy_system"],
            }
            if bar:
                row.update(bar)
                row["um_per_px"] = scale_um / float(bar["bar_px"])
                y_fraction = float(bar["bar_y_fraction"])
                height = int(bar["bar_height_px"])
                confident = (
                    int(bar["bar_px"]) >= 80
                    and 2 <= height <= 20
                    and (y_fraction > 0.8 or y_fraction < 0.2)
                )
                row["confidence"] = "high" if confident else "low"
            else:
                row.update(
                    {
                        "polarity": "",
                        "bar_px": "",
                        "bar_x0": "",
                        "bar_x1": "",
                        "bar_y0": "",
                        "bar_y1": "",
                        "bar_height_px": "",
                        "bar_y_fraction": "",
                        "score": "",
                        "um_per_px": "",
                        "confidence": "none",
                    }
                )
            rows.append(row)

    fieldnames = list(rows[0])
    with CALIBRATION_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    detected = sum(bool(row["bar_px"]) for row in rows)
    print(f"calibrated {detected}/{len(rows)} images -> {CALIBRATION_CSV}")
    for label in ("dendritic", "non-dendritic"):
        subset = [row for row in rows if row["label"] == label]
        ok = sum(bool(row["bar_px"]) for row in subset)
        print(f"  {label}: {ok}/{len(subset)}")


if __name__ == "__main__":
    main()
