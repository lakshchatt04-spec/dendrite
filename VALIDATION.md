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

An expanded run later covered 89 images / 479 analyses: 24 curated, 17
additional Al–Cu, and 48 cross-alloy images. By alloy this is Al–Cu 27 (11
dendritic, 16 controls), Bi–Cd 24 (12/12), Cu–Ni 2 (2/0) and Cu–Sn 36 (3/33).
Al–Si / Al–Si–Na appear in the metadata but have no images in the downloaded
archive, so the intended Al–Si transfer check remains unavailable. Exclusions
and reasons are in `validation/anchor_expansion/manifest.csv`.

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

Later reruns use the same dataset and add product-flag inputs:

```bash
python validation/core_fixes/rerun_core_checks.py
python validation/anchor_expansion/run_expanded_validation.py
python validation/review/make_review_package.py
```

Their outputs are `validation/core_fixes/` (28-image post-fix rerun),
`validation/anchor_expansion/` (89-image expanded run) and
`validation/review/` (contact sheets plus an 89-row annotation template). The
expanded harness records provenance, including the analysis commit it ran
against, in its `summary.json`.

## Mask sign-off process gate

`evaluate_masks.py` intentionally keeps its CLI exit-0 behaviour. Exit 0 is
**not** sign-off acceptance. The documented gate is the read-only
`mask_signoff_status(output_dir)` helper in that module: it parses
`summary.json` and `measurements.csv` and blocks when the summary is missing or
malformed, `pairs_evaluated < 8`, `pairs_evaluated != pairs_total`,
`pairs_within_tolerance != pairs_total`, any pair carries an `error`, any
required metric (`dice`, `iou`, `boundary_mean_px`,
`area_fraction_relative_error`) is blank, non-numeric or non-finite, or any row
lacks a true `within_tolerance` flag. No CLI exit behaviour is changed by this
gate.

The tolerance checks were added on 2026-12-04 after the eight-pair XCT run
exposed a false positive: the earlier presence-only gate reported `signed_off`
even though 0/8 pairs were within tolerance. The hardened gate reports
`blocked` on that artifact.

For a failed mask pair, acquire or correct that slice/mask pair, rerun
`evaluate_masks.py` once, recheck `mask_signoff_status`, then escalate to the
named human owner with the owner/date placeholders in `TODOS.md` if it still
fails. For a missing or zero expert point count, correct
`validation/review/annotation_filled.csv`, rerun `make_review_package.py` once,
recheck `validation/review/anchor_error.json`, and escalate the same way. The
headline point-count median is a **descriptive check**, not a statistical
acceptance test, and stays `unmeasured` until those counts exist.

## Results

Numbers below come from `validation/summary.json` (generated 2026-11-24T00:31Z)
and the two CSV tables. Relative changes are medians over the 14 dendritic
images unless stated otherwise. These are the **pre-fix** results; the post-fix
rerun and expanded run are reported separately below.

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

### Post-fix reruns and expanded validation

The 28-image rerun in `validation/core_fixes/` and the 89-image expanded run in
`validation/anchor_expansion/` were made after the quality-gate and
threshold-stability changes. Selected scale bars were 98–291 px, giving
0.34–1.02% calibration uncertainty; all selected images had high-confidence
bars.

Baseline medians in the expanded run:

| Alloy | Dendritic area fraction (n) | Control area fraction (n) | Saturated baselines |
|---|---:|---:|---:|
| Al–Cu | 0.362 (11) | 0.331 (16) | 2 |
| Bi–Cd | 0.571 (12) | 0.430 (12) | 1 |
| Cu–Ni | 0.869 (2) | n/a (0) | 1 |
| Cu–Sn | 0.947 (3) | 0.492 (33) | 3 |

Expanded Al–Cu does not improve dendritic/control separation (0.362 vs 0.331),
reinforcing the measurement-only scope. Cu–Ni has only two dendritic fields and
no clean controls, and all three Cu–Sn dendritic fields are saturated; those
groups support descriptive checks only, not a transfer claim.

Threshold stability improved. With Otsu offset ±0.05, the 28-image rerun moved
median area fraction by +5.4% / −4.6% (pre-fix +13.2% / −16.3%); the expanded
run gives Al–Cu +7.7% / −7.0%, Bi–Cd +5.4% / −4.6%, Cu–Ni +3.1% / −3.1% and
Cu–Sn +1.7% / −1.0%. Individual Al–Cu fields still reach +18.5%. The
10% median stability target is met for threshold variants, not for every image.

Background method remains the unstable setting: `background_gaussian` moved
median area fraction by −35.7% in the 28-image rerun and by −40% (Al–Cu),
−31% (Bi–Cd), −34% (Cu–Ni) and −28% (Cu–Sn) in the expanded run, with a maximum
of +104% in one Al–Cu field. Minimum-feature-size changes still move feature
counts by +62% / −56%.

Those variants are deliberately outside the **validated preset**, which is the
setting set held constant in both post-fix runs and is now exposed as
`presets.validated` by `/api/defaults`: rolling-ball background with a 30 px
radius, smoothing σ=1 px, threshold offset 0, connectivity 2, and minimum
feature size 50 px. Polarity and calibration are per image, so they are not part
of the preset. Optionally, `include_uncertainty=true` reports the spread over
the wider exploratory neighbourhood for any single field; a wide spread is a
reason to inspect that field, not a sign-off failure of the validated preset.

Quality flags are now exercised on real images. In the pre-fix 28-image rerun,
28/28 `bar_visible` runs were flagged, 0 masked runs were falsely flagged, and
43/48 saturated runs were flagged; the five unflagged runs were labelled
saturated images whose variant settings fell below the area/count gate. The
accepted two-pass propagation fix forwards the derived baseline label to every
variant, so those five variants now inherit `merged_saturated` with
`quality_detail['propagated_saturation'] = true` and
`saturation_reason = 'propagated_saturation'`. The expanded run
produced `merged_saturated` on seven baseline fields:
`Dendritic/5.1.jpg`, `Non-Dendritic/000659.gif`, `Non-Dendritic/9.4.jpg`,
`Dendritic/11.jpg` and all three Cu–Sn dendritic fields. Branch width, gap
width and spacing are excluded from summaries for flagged fields; raw values
remain in `measurements.csv` with the flag.

`validation/review/` holds the preparation for expert review: 10 alloy/label
contact sheets and an 89-row annotation template. Al–Cu IDs 1–5 now include the
point-count fields, and `anchor_error.json` is regenerated from the filled
review when present; with no `annotation_filled.csv` its status is
`unmeasured`. No scientific judgement was made by the automation.

### Real XCT HandSeg mask measurement (2026-12-04)

Eight real slice/mask pairs were acquired from the MDF/Globus collection
`globuspublish#mdf-publications` (DOI `10.18126/cxf3-hrum`) at
`/mdf_open/3d_cnn_dendrites_v1.1/HandSeg_Test/c42_037-44/` over anonymous
HTTPS. Slices are `c42_ObjT1_z037.png` through `c42_ObjT1_z044.png`; labels are
the matching `_L` files, renamed `<stem>_HandSeg.png`. Raw files stay under the
ignored `data/mdf_xct/` directory. The evaluator command was:

```bash
python validation/mask_metrics/evaluate_masks.py \
  --slices data/mdf_xct/slices \
  --masks data/mdf_xct/HandSeg \
  --limit 8
```

The default run evaluated 8/8 pairs and **0/8 were within tolerance**:

| Metric | Median | Provisional floor |
|---|---:|---:|
| Dice | 0.100 | ≥ 0.85 |
| IoU | 0.053 | ≥ 0.74 |
| Boundary mean | 242.25 px | ≤ 1 px |
| Area-fraction relative error | 17.91 (1791%) | ≤ 0.10 |

The predicted area fraction was ~0.746 against a ~0.04 manual mask because the
default `fill_holes=true` fills enclosed matrix cells. A size-capped
`max_fill_hole_px` setting (default `0` = unbounded, so the frozen default path
is unchanged) and an `xct` preset now formalise the diagnostic variant: no
background subtraction plus `max_fill_hole_px=100`. It raises Dice to 0.894 and
IoU to 0.808 but still fails boundary (51.71 px) and area fraction (0.212, i.e.
21.2%). The remaining boundary error comes from 25–33 predicted components
against 12–15 manual components: the manual labels omit several dendrite arms,
while the `gt → pred` boundary distance is about 1 px. The `HandSeg_Train`
labels (checked 2026-12-06, six sampled pairs) use the same convention, so this
is not a test-split artifact.

This is recorded as a **documented failure** with the artifact in the ignored
`validation/mask_metrics/output/` directory. It does not sign off the pixel
gate, and the hardened `mask_signoff_status` returns `blocked` for both the
default and `xct` preset runs. The reviewer owner/date and the remaining
external evidence stay open in `TODOS.md`.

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
4. **Threshold and minimum-size changes alter topology.** Before the fix, a
   ±0.05 Otsu offset moved median area fraction by roughly +13%/−16% and
   feature count by −30%/+37%. After the fix, threshold area changes are within
   10% at the median, but minimum feature size still changes feature count by
   +62%/−56% and background method remains much less stable than threshold.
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
  or feature count is ≤3; the product now sets `merged_saturated` and nulls
  branch width, gap width and spacing in the API and report. Five labelled
  saturated runs initially fell below the gate under background variants; the
  two-pass propagation fix now inherits the label for those variants, which
  confirms the gate is necessary and the old per-variant-only derivation was
  not sufficient.
- **Avoid `background_gaussian` for reporting.** It remains the least stable
  setting after the threshold fix; use the rolling-ball preset listed above.
- **Prefer `nearest_core_spacing` or `density_pdas_px`** when `voronoi_core_spacing`
  is unavailable; Voronoi spacing failed or was absent in 3/28 fields.

## What this does not prove

- No pixel-level ground truth: segmentation accuracy, Dice, IoU, and
  area-fraction error are unmeasured on this dataset.
- The labelled MDF/XCT backup (`10.18126/cxf3-hrum`) was acquired on
  2026-12-04 and measured: 8/8 pairs evaluated, 0/8 within tolerance, so the
  pixel-error gate is a **documented failure**, not a pass. The approved XCT
  `HandSeg` gate is unchanged, but XCT contrast differs from optical imaging:
  optical-modality overlap remains **unmeasured**, and optical-mask acquisition
  is an external blocker in `TODOS.md`.
- The headline Al–Cu point-count median is a descriptive check, not a
  statistical acceptance test. Dice ≥0.85 / IoU ≥0.74 and ≤1 px boundary
  displacement remain provisional floors until the real-mask sign-off run
  exists.
- Gawert & Bähr supports general ~10% metallographic precision; it does not
  transfer directly to Al–Cu area fraction. The direct Al–Cu point counts in
  `validation/review/annotation_filled.csv` are the sole basis for the 10%
  area-fraction claim.
- Folder labels contain noise, and the curated sample is small and biased
  toward recognisable dendritic alloys. Expanded cross-alloy groups are
  descriptive only: Cu–Ni lacks clean controls and Cu–Sn positives are
  saturated. Al–Si images are absent from the downloaded archive.
- Parameter sensitivity was measured one setting at a time; interactions
  between settings were not explored.
- Parameter-neighbourhood median/IQR is now available per image through the
  opt-in `include_uncertainty=true` API field and the `uncertainty.json` /
  `uncertainty.csv` report artifacts. It remains a sensitivity diagnostic, not
  a calibrated measurement-error estimate.
- The rolling-ball radius, minimum feature size, and gap peak radius are
  pixel-based, so their physical meaning changes with image calibration.
- `matrix_gap_width` uses distance-transform peaks and can include large
  uniform regions unrelated to inter-arm gaps.
- A nonzero dendrite-area measurement on a non-dendritic control is a real
  failure mode: this version quantifies morphology but does not classify
  micrographs.
- 2D optical fields precede 3D/XCT-first work because the acceptance quantity
  is a 2D area fraction with direct Al–Cu point counts; 3D volumes need their
  own stereological and acquisition criteria. Fe–C–X images in the archive are
  negative controls, not an anchor.
- The defensible moat is the labelled benchmark plus domain validation, not a
  claim that this classical pipeline is uniquely accurate. A recurring
  competitive-review cadence is deferred to `TODOS.md`.

## Fixed v1 constants

The threshold values are intentionally fixed and are not per-image overrides:
`dendrite_area_fraction > 0.9` or `feature_count <= 3` for saturation, 20%
feature-count instability, 11 neighbourhood runs, and the provisional Dice
≥0.85 / IoU ≥0.74 / ≤1 px floors. Per-image justifications for Gaussian
background and extreme minimum-feature-size variants belong in
`validation/anchor_expansion/FINDINGS.md`. Parameterized overrides, provenance
recording and a direct analysis-core CLI are deferred to `TODOS.md`.

## Acceptance criteria

v1 is judged as a **measurement tool**, not a classifier. The provisional
tolerances (10% relative error for area fraction and spacing, Dice ≥0.85 /
IoU ≥0.74 when masks exist, ≤1 px boundary displacement, calibration uncertainty
≤2%, and mandatory quality flags for saturated fields) and their literature
sources are in [ACCEPTANCE.md](ACCEPTANCE.md). On the evidence above, the
pixel-error and stability checks cannot yet be signed off: the eight real XCT
mask pairs fail every tolerance, parameter sensitivity exceeds the 10%
stability target for several settings, and 4/14 dendritic fields are
merged/saturated. Sign-off also requires the process gate above to pass with at
least eight evaluated labelled pairs and complete per-pair metrics;
`evaluate_masks.py` exit 0 alone is never enough.
