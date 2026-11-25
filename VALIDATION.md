# Real-image validation

This document records what has actually been checked on real micrographs, what
the results support, and where the analysis core is not yet defensible. The
synthetic-image unit tests in `tests/` remain the source of truth for exact
mask-based correctness; this document is about calibration, stability, and
failure boundaries on real data. Numerical tolerances and the measurement-only
scope decision are recorded separately in [ACCEPTANCE.md](ACCEPTANCE.md).

## Dataset and scope

Primary dataset: [Dendritic/ Non-Dendritic Micrographs](https://doi.org/10.17632/nyb6mycvfd.1)
(Banerjee, 2021), CC BY 4.0. Raw images are downloaded locally and are not
committed. The archive contains 133 dendritic and 442 non-dendritic images plus
a metadata document. There are **no pixel-level masks**: labels are image-level
folder labels only. Therefore Dice/IoU and area-fraction error against ground
truth are **not** reported here.

The curated subset focuses on alloy systems with recognisable dendritic arrays
(Al–Cu, Bi–Cd, Cu–Ni, Cu–Sn; micrograph IDs 1–13 plus one SEM example) and on
non-dendritic control fields from the same source. Two non-dendritic images
whose metadata explicitly describes cored dendrites (`Non-Dendritic/10.1.jpg`
and `Non-Dendritic/11.jpg`) were excluded as ambiguous controls. The final
subset is 14 dendritic and 14 non-dendritic images.

## Method

1. Parse `Metadata.docx` into `data/metadata.csv`: micrograph ID, description,
   alloy system, composition, microscopy method, and physical scale-bar length.
2. Detect the overlaid scale bar in each image from long, near-uniform bright
   or dark runs; convert the documented physical length to µm/pixel using the
   measured bar length in pixels.
3. Replace the detected bar with nearby tissue intensity before analysis so it
   is not mistaken for a dendrite. A `bar_visible` variant is kept to quantify
   that bias.
4. Use `polarity="bright"` for reflected-light/optical images and
   `polarity="dark"` for SEM/TEM images in this dataset, based on a pilot check.
5. Run the baseline settings plus variants for background method/radius,
   smoothing, Otsu offset, and minimum feature size.
6. Compare dendritic and non-dendritic fields descriptively and record failure
   modes from the metric tables and generated overlays.

The scale-bar detector classified 523/575 images as high-confidence, 37 as
low-confidence, and found no bar in 15. All curated validation images use
high-confidence bars. For a bar of length `L` pixels, a ±1 px edge-reading
uncertainty implies roughly `100/L` percent relative calibration uncertainty,
about 0.4% for a 275 px bar and 1% for a 97 px bar.

## Reproduce

```bash
python validation/extract_dataset.py
python validation/calibrate_images.py
python validation/validate_dataset.py
python -m unittest discover -s tests -v
```

Generated tables: `validation/baseline.csv`, `validation/sensitivity.csv`,
`validation/summary.json`. Overlays are written to the ignored
`validation/overlays/` directory.

## Results

Numbers below come from `validation/summary.json` (generated 2026-11-24T00:31Z)
and the two CSV tables. Relative changes are medians over the 14 dendritic
images unless stated otherwise.

### Baseline measurements

| Metric | Dendritic median (IQR) | Non-dendritic median (IQR) |
|---|---|---|
| Dendrite area fraction | 0.566 (0.411–0.904) | 0.454 (0.293–0.538) |
| Feature count | 36.5 (14.8–141) | 39.5 (15–66.8) |
| Median branch width | 3.12 µm (0.83–10.92) | 1.82 µm (0.66–5.15) |
| Median matrix gap width | 2.09 µm (1.20–6.17) | 4.74 µm (0.82–9.98) |
| Density PDAS | 27.2 µm (5.90–154.6) | 39.2 µm (13.4–74.8) |

Representative baseline rows:

| Image | Label | Calibration | Area | Features | Width | PDAS |
|---|---|---:|---:|---:|---:|---:|
| `Dendritic/1.1.jpg` | dendritic | 0.1455 µm/px | 0.348 | 155 | 0.62 µm | 5.84 µm |
| `Dendritic/2.1.jpg` | dendritic | 0.1091 µm/px | 0.474 | 182 | 0.44 µm | 4.04 µm |
| `Dendritic/5.1.jpg` | dendritic | 1.449 µm/px | 0.977 | 3 | 7.34 µm | 418 µm |
| `Dendritic/10.jpg` | dendritic | 1.455 µm/px | 0.775 | 31 | 11.8 µm | 131 µm |
| `Dendritic/11.jpg` | dendritic | 0.2749 µm/px | 0.963 | 1 | 23.6 µm | 179 µm |
| `Dendritic/20.1.gif` | dendritic | 0.1031 µm/px | 0.366 | 156 | 0.45 µm | 2.65 µm |
| `Non-Dendritic/1.1.jpg` | non-dendritic | 0.1455 µm/px | 0.411 | 266 | 0.41 µm | 4.46 µm |
| `Non-Dendritic/5.1.jpg` | non-dendritic | 1.455 µm/px | 0.414 | 24 | 9.89 µm | 148 µm |
| `Non-Dendritic/000212.jpg` | non-dendritic | 0.6873 µm/px | 0.403 | 57 | 4.12 µm | 59.7 µm |

The distributions overlap heavily. An exploratory rank comparison gives an
AUC of 0.709 for area fraction (p = 0.063), 0.538 for feature count, 0.620 for
branch width, 0.457 for matrix gap, and 0.505 for PDAS (n = 14 per group).
These settings are **not** a reliable dendritic/non-dendritic classifier.

Voronoi spacing was available in 25/28 images and nearest-core spacing in
27/28, so `density_pdas_px` remains the most consistently available spacing
measure.

### Parameter sensitivity

| Variant | Median Δ area | Median Δ feature count | Interpretation |
|---|---:|---:|---|
| `bar_visible` | −0.3% | 0% | Small on average, but up to +7.7% area in one image |
| `background_none` | +1.1% | −3.3% | Unstable; branch width changed by up to +2748% |
| `background_gaussian` | −35.7% | +114% | Unstable; up to 3 → 300 features |
| `background_radius_px=15` | −4.0% | +18.4% | Moderate |
| `background_radius_px=60` | +0.6% | −5.5% | Moderate; branch width up to +1034% in a merged field |
| `smoothing_sigma_px=0` | +1.4% | 0% | Moderate |
| `smoothing_sigma_px=2` | −1.5% | −8.8% | Moderate |
| `threshold_offset=-0.05` | +13.2% | −30.0% | Material shift |
| `threshold_offset=+0.05` | −16.3% | +37.2% | Material shift |
| `min_feature_size_px=20` | +0.4% | +61.7% | Strong effect on topology |
| `min_feature_size_px=200` | −1.1% | −55.7% | Strong effect on topology |

Background method is the least transferable setting: on `Dendritic/5.1.jpg`,
`background_gaussian` changed 3 features to 300 and area fraction from 0.977 to
0.366, while `background_none` produced a 209 µm median branch width. The
rolling-ball radius is safer over the tested 15–60 px range, though individual
fields still moved substantially when dendrite clusters were already merged.

### Negative controls

Non-dendritic fields often produced dendrite-like masks: median area fraction
0.454 and 39.5 features, compared with 0.566 and 36.5 for dendritic fields.
`Non-Dendritic/000241.jpg` even reached area fraction 0.875 with 12 features.
This is a negative-control failure for classification use: a nonzero area
fraction and branch-width distribution do not by themselves imply dendrites.
The pipeline currently measures morphology within a field; it does not decide
whether the field contains dendrites.

## Failure modes observed

1. **Scale bars bias area fraction.** Leaving the bar in place changed area
   fraction by up to 7.7% and branch widths by up to 22% in the curated set.
   Bar masking is required for comparable measurements.
2. **Merged/saturated dendrite fields.** Four dendritic images had area
   fraction above 0.9: `Dendritic/5.1.jpg` (0.977, 3 features), `11.jpg`
   (0.963, 1 feature), `12.1.jpg` (0.947, 13 features), and `13.jpg` (0.988,
   2 features). Branch width and spacing from these fields are not trustworthy.
3. **Background method dominates topology.** Gaussian background estimation
   over-segmented; no background correction collapsed whole fields into large
   blobs with implausible branch widths.
4. **Threshold and minimum-size changes alter topology.** A ±0.05 Otsu offset
   moved median area fraction by roughly +13%/−16% and feature count by
   −30%/+37%; changing minimum feature size from 50 to 20 or 200 px changed
   feature count by +62%/−56%.
5. **Pixel-based parameters are not scale-invariant.** The curated calibration
   ranges from 0.0357 to 1.455 µm/px. A 30 px rolling-ball radius or 50 px
   minimum feature size therefore represents very different physical scales
   across images.
6. **Dataset label noise.** Eight non-dendritic files have metadata describing
   dendritic or cored-dendrite microstructures; the two used in early selection
   were removed from the curated controls.

## Validated operating range and presets

Use these as measured boundaries, not as universal scientific constants:

- **Calibration is mandatory.** Set `um_per_px` from the image's scale bar.
  Never report physical units with the default `1.0`.
- **Mask overlaid scale bars** before segmentation, or exclude the bar region
  from area measurements.
- **Reflected light / optical:** `polarity="bright"`, `background_method="rolling_ball"`,
  `background_radius_px=30`, `smoothing_sigma_px=1`, `threshold_offset=0`,
  `min_feature_size_px=50`.
- **SEM / TEM in this dataset:** same settings with `polarity="dark"`.
- **Tested parameter neighbourhood:** rolling-ball radius 15–60 px, smoothing
  sigma 0–2 px, Otsu offset −0.05 to +0.05, minimum feature size 20–200 px.
  Report which variant was used whenever results are compared.
- **Do not use fabricated morphology metrics** when area fraction exceeds 0.9
  or feature count is ≤3; flag the field as merged/saturated instead.
- **Prefer `nearest_core_spacing` or `density_pdas_px`** when `voronoi_core_spacing`
  is unavailable; Voronoi spacing failed or was absent in 3/28 fields.

## What this does not prove

- No pixel-level ground truth: segmentation accuracy, Dice, IoU, and
  area-fraction error are unmeasured on this dataset.
- The labelled MDF/XCT backup (`10.18126/cxf3-hrum`) is still required for
  mask-based accuracy checks.
- Folder labels contain noise, and the curated sample is small and biased
  toward recognisable dendritic alloys.
- Parameter sensitivity was measured one setting at a time; interactions
  between settings were not explored.
- The rolling-ball radius, minimum feature size, and gap peak radius are
  pixel-based, so their physical meaning changes with image calibration.
- `matrix_gap_width` uses distance-transform peaks and can include large
  uniform regions unrelated to inter-arm gaps.
- A nonzero dendrite-area measurement on a non-dendritic control is a real
  failure mode: this version quantifies morphology but does not classify
  micrographs.

## Acceptance criteria

v1 is judged as a **measurement tool**, not a classifier. The provisional
tolerances (10% relative error for area fraction and spacing, Dice ≥0.85 /
IoU ≥0.74 when masks exist, ≤1 px boundary displacement, calibration uncertainty
≤2%, and mandatory quality flags for saturated fields) and their literature
sources are in [ACCEPTANCE.md](ACCEPTANCE.md). On the evidence above, the
pixel-error and stability checks cannot yet be signed off: there are no pixel
masks, parameter sensitivity exceeds the 10% stability target for several
settings, and 4/14 dendritic fields are merged/saturated.
