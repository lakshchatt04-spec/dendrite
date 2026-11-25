"""Local-only helper: extract dataset images and parse metadata to CSV."""

from __future__ import annotations

import csv
import re
import unicodedata
from pathlib import Path
from zipfile import ZipFile

ARCHIVE = Path("data/dendritic-non-dendritic.zip")
IMAGE_ROOT = Path("data/images")
METADATA_TXT = Path("data/metadata.txt")
METADATA_CSV = Path("data/metadata.csv")

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".gif", ".png", ".tif", ".tiff", ".bmp"}
MAX_ENTRY_BYTES = 50 * 1024 * 1024

MICROSCOPY_PATTERNS = [
    "Scanning electron microscopy (SEM)",
    "Transmission electron microscopy (TEM)",
    "Atomic force microscopy (AFM)",
    "Optical microscope, interferential contrast",
    "Optical microscope, reflected light",
    "Optical Microscopy, Nomarski differential interference contrast",
    "Field emission gun scanning electron microscopy (FEGSEM) in secondary electron imaging (SEI) mode",
    "Cross-polarised light microscopy",
    "Photography (no microscope)",
    "Reflected light microscopy",
]

SCALE_RE = re.compile(r"(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>nm|μm|um|µm|mm)$")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00a0", " ").replace("\u202f", " ")
    return re.sub(r"\s+", " ", text).strip()


def scale_to_um(value: float, unit: str) -> float:
    if unit == "nm":
        return value / 1000.0
    if unit in {"μm", "um", "µm"}:
        return value
    if unit == "mm":
        return value * 1000.0
    raise ValueError(f"Unknown scale unit: {unit!r}")


def parse_line(line: str, line_number: int) -> dict[str, object]:
    text = normalize(line)
    match = re.match(r"Micrograph\s+(?P<id>\d+)\s*:\s*(?P<body>.*)", text)
    if not match:
        raise ValueError(f"Line {line_number} is not a micrograph record: {text[:80]!r}")

    body = match.group("body")
    scale_match = SCALE_RE.search(body)
    if not scale_match:
        raise ValueError(f"Line {line_number} has no scale bar: {text[-80:]!r}")
    scale_um = scale_to_um(float(scale_match.group("value")), scale_match.group("unit"))
    body_without_scale = body[: scale_match.start()].strip()

    system_match = re.search(
        r"System:\s*(?P<system>.*?),\s*Composition:\s*(?P<composition>.*)",
        body_without_scale,
    )
    if system_match:
        system = system_match.group("system").strip(" ,")
        composition = system_match.group("composition").strip(" ,")
        description = body_without_scale[: system_match.start()].strip(" ,")
    else:
        system = ""
        composition = ""
        description = body_without_scale

    method = ""
    for candidate in MICROSCOPY_PATTERNS:
        if candidate in composition:
            method = candidate
            composition = composition.replace(candidate, " ").strip(" ,")
            break
    description = re.sub(r"\s+", " ", description).strip(" ,")
    composition = re.sub(r"\s+", " ", composition).strip(" ,")

    return {
        "line_number": line_number,
        "micrograph_id": int(match.group("id")),
        "description": description,
        "alloy_system": system,
        "composition": composition,
        "microscopy": method,
        "scale_bar_um": scale_um,
        "scale_bar_text": scale_match.group(0),
    }


def archive_target(filename: str) -> Path:
    """Resolve an archive entry, rejecting absolute paths and traversal."""
    root = IMAGE_ROOT.resolve()
    target = (root / filename).resolve()
    if not target.is_relative_to(root):
        raise ValueError(f"Unsafe archive entry: {filename!r}")
    return target


def main() -> None:
    IMAGE_ROOT.mkdir(parents=True, exist_ok=True)

    with ZipFile(ARCHIVE) as archive:
        for info in archive.infolist():
            suffix = Path(info.filename).suffix.lower()
            if info.is_dir() or suffix not in IMAGE_SUFFIXES:
                continue
            if info.file_size > MAX_ENTRY_BYTES:
                raise ValueError(f"Archive entry is too large: {info.filename!r}")
            target = archive_target(info.filename)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists() or target.stat().st_size != info.file_size:
                target.write_bytes(archive.read(info.filename))

    records = []
    for line_number, line in enumerate(
        METADATA_TXT.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if line.strip():
            records.append(parse_line(line, line_number))

    fieldnames = [
        "line_number",
        "micrograph_id",
        "description",
        "alloy_system",
        "composition",
        "microscopy",
        "scale_bar_um",
        "scale_bar_text",
    ]
    with METADATA_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(f"extracted images to {IMAGE_ROOT}")
    print(f"parsed {len(records)} metadata records to {METADATA_CSV}")


if __name__ == "__main__":
    main()
