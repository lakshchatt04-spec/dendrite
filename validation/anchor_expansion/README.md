# Expanded Al–Cu and cross-alloy validation

This directory holds Agent D's independent validation run. It widens the
curated 14 dendritic + 14 non-dendritic comparison in `VALIDATION.md` without
overwriting the shared `validation/baseline.csv`, `validation/sensitivity.csv`
or `validation/summary.json`.

## Selection protocol

Inputs are the locally downloaded Mendeley dataset
(`10.17632/nyb6mycvfd.1`), `data/metadata.csv` and `data/calibration.csv`.
An image is eligible when:

- its alloy system is Al–Cu, Bi–Cd, Cu–Ni, Cu–Sn, Al–Si or Al–Si–Na;
- its detected scale bar has `confidence == high` and is at least 50 px long,
  matching the calibration criterion in `ACCEPTANCE.md`;
- for `Non-Dendritic/` files, the metadata description does not mention
  dendrites (folder labels alone are known to be noisy).

Groups:

| Group | Meaning |
|---|---|
| `curated_core` | The exact images used in the curated validation, kept intact for comparability. |
| `al_cu_expanded` | Additional Al–Cu fields, including replicated IDs and the SEM GIF series. |
| `cross_alloy_expanded` | Bi–Cd, Cu–Ni and Cu–Sn fields under the same preset. |

To stop heavily replicated micrograph IDs from dominating a median, at most
three images per `(group, folder, micrograph_id)` are selected. `manifest.csv`
records every candidate and the exclusion reason (`excluded_low_confidence`,
`excluded_short_bar`, `excluded_ambiguous_label`, `excluded_per_id_cap`).
Al–Si / Al–Si–Na have metadata entries but no images in the downloaded archive,
so they are documented as unavailable rather than silently omitted.

## Method

Each image is analysed at the documented preset (rolling-ball radius 30 px,
smoothing sigma 1, Otsu offset 0, minimum feature size 50 px). The scale bar is
replaced with nearby tissue intensity unless the `bar_visible` variant is
being measured. Polarity follows the microscopy method (bright for reflected
light, dark for SEM/TEM).

Variants:

- `curated_core` and `al_cu_expanded`: `bar_visible`, Otsu offset ±0.05,
  Gaussian background, rolling-ball radius 15 and 60 px.
- `cross_alloy_expanded`: `bar_visible` and Otsu offset ±0.05. The narrower
  neighbourhood keeps the cross-alloy run affordable; it cannot rule out
  background-method sensitivity on those alloys.

Validation-side saturation is computed independently as
`area fraction > 0.9 or feature_count <= 3`. Branch width, gap width and
spacing are excluded from summaries for saturated fields, matching the
reporting gate in the workstream contract. Raw values remain in
`measurements.csv` with the flag attached for auditing.

The harness passes `scale_bar_px`, `scale_bar_confidence` and `bar_masked` to
`analyze_image` **only if the installed analysis core accepts them**, and
records `product_quality_flags`, `product_calibration_uncertainty_pct` and
`product_quality_detail` **only if the installed result exposes them**. The
first run is therefore valid against the pre-flag API; re-run after Agent C's
analysis change lands to populate the product-side columns. No file outside
this directory (plus `validation/review/overlays/`) is written.

## Reproduce

```bash
python validation/anchor_expansion/run_expanded_validation.py --workers 4
python validation/review/make_review_package.py
```

`--limit N` runs only the first N selected images for a smoke test.

## Outputs

- `manifest.csv` — selection and exclusion audit.
- `measurements.csv` — one row per image and variant, including flags.
- `summary.json` — per-group and per-alloy medians/IQRs, saturation counts,
  sensitivity medians, and observed product flags.

## Limits

These are image-level labels with no pixel masks: no Dice/IoU, boundary error
or segmentation accuracy claim is made here. Descriptive differences between
alloys are not a classifier result, and folder labels are not ground truth.
Interpretation and any change to `VALIDATION.md` or `ACCEPTANCE.md` belong to
the document owner, not this harness.
