# Pixel-mask sign-off harness (measured failure, 2026-12-04)

`evaluate_masks.py` computes the overlap and boundary metrics that cannot be
measured on the Mendeley dataset: the images there have folder labels only, with
no pixel masks. The labelled backup is
[10.18126/cxf3-hrum](https://doi.org/10.18126/cxf3-hrum) (James et al., 2022,
MDF/Globus); its manually edited `HandSeg` slices are the intended input.

**Status (2026-12-04):** eight real XCT `HandSeg` pairs were acquired and
evaluated. The default evaluator run produced **0/8 pairs within tolerance**:
median Dice 0.100, IoU 0.053, boundary mean 242.25 px and area-fraction relative
error 17.91 (1791%; the predicted area fraction was ~0.746 against a ~0.04
manual mask). This is a **documented failure**, not a pass. `mask_signoff_status`
reports `blocked`. Nothing is downloaded or committed by this script.

## Input layout

Any directory layout works via `--slices` / `--masks`. The defaults are:

```text
data/mdf_xct/slices/      raw XCT slices, e.g. 0001.tif
data/mdf_xct/HandSeg/     manual masks, e.g. 0001_HandSeg.tif
```

Files are paired by normalised stem: naming tokens such as `HandSeg`, `mask`,
`segnet`, `label` and `gt` are stripped from either end. `001.tif` pairs with
`001_HandSeg.tif`, and `HandSeg_002.tif` pairs with `002.tif`. Duplicate
normalised names are an error rather than a silent mismatch. Shape mismatches
between a slice and its mask are reported as a per-pair error in the summary.

## Dataset acquisition

The MDF collection is public and readable over anonymous HTTPS once the exact
collection path is used; the Globus web app login wall is not needed for the
object fetch.

- DOI: `10.18126/cxf3-hrum`
- Globus collection: `globuspublish#mdf-publications`
- Endpoint UUID: `82f1b5c6-6e9b-11e5-ba47-22000b92c6ec`
- HTTPS base: `https://data.materialsdatafacility.org`
- Object root used here:
  `/mdf_open/3d_cnn_dendrites_v1.1/HandSeg_Test/c42_037-44/`

The eight slices are `Im/c42_ObjT1_z037.png` through
`Im/c42_ObjT1_z044.png`. The matching manual labels are
`L/c42_ObjT1_z037_L.png` through `L/c42_ObjT1_z044_L.png`; they were saved under
`data/mdf_xct/HandSeg/` as `<stem>_HandSeg.png` so `find_pairs` pairs them
without additional tokens. The slices are 852×852 8-bit RGB with identical
channels; the masks are binary 0/255 at roughly 4% foreground. Dendrites are
darker than the matrix (foreground mean ~92, background mean ~128).

Raw dataset files stay under the ignored `data/` directory.

## Run

```bash
python validation/mask_metrics/evaluate_masks.py \
  --slices data/mdf_xct/slices \
  --masks data/mdf_xct/HandSeg \
  --limit 8
```

Useful flags:

- `--polarity dark` (default) — the published XCT examples show darker
  dendrites; set `bright` if the extracted slices have inverted contrast.
- `--preset {validated,xct}` — start from a named preset. `xct` uses
  `background_method="none"` and a capped `max_fill_hole_px=100`; the
  `validated` preset is the optical rolling-ball configuration.
- `--settings '{"background_method": "rolling_ball", "min_feature_size_px": 50}'`
  — overrides for `analyze_image`; these win over the preset and `--polarity`.
- `--limit N` — smoke run on the first N sorted pairs.
- `--output DIR` — where to write the generated files.

## Measured results (2026-12-04)

Default run (`--limit 8`, settings `{"polarity": "dark"}`), eight pairs:

| Metric | Median | Provisional floor | Within tolerance |
|---|---:|---:|---:|
| Dice | 0.100 | ≥ 0.85 | 0/8 |
| IoU | 0.053 | ≥ 0.74 | 0/8 |
| Boundary mean | 242.25 px | ≤ 1 px | 0/8 |
| Area-fraction relative error | 17.91 (1791%) | ≤ 0.10 | 0/8 |

The default `fill_holes=true` fills enclosed matrix cells and inflates the
predicted area fraction to ~0.746 while the manual masks are ~0.04, which drives
the Dice/IoU collapse and the very large boundary term.

A diagnostic variant (`fill_holes=false`, `background_method="none"`,
`polarity="dark"`) improves overlap but still fails the boundary and
area-fraction gates:

| Metric | Median | Provisional floor | Within tolerance |
|---|---:|---:|---:|
| Dice | 0.894 | ≥ 0.85 | 8/8 |
| IoU | 0.808 | ≥ 0.74 | 8/8 |
| Boundary mean | 51.63 px | ≤ 1 px | 0/8 |
| Area-fraction relative error | 0.211 (21.1%) | ≤ 0.10 | 0/8 |

In that variant the manual masks contain 12–15 components while the prediction
contains 25–33, because the manual labels omit several dendrite arms. The
`gt → pred` boundary distance is ~1 px, so most of the 51.63 px symmetric mean
comes from predicted arms that have no manual counterpart.

The `xct` preset formalises this variant (`background_method="none"`,
`fill_holes=true`, `max_fill_hole_px=100`). Its measured medians are Dice 0.894,
IoU 0.808, boundary 51.71 px and area-fraction relative error 0.212; it is still
0/8 within tolerance and sign-off stays **blocked**. Capping the fill keeps the
enclosed matrix cells open while still filling noise-scale holes.

The full breakdown — including the unbounded `fill_holes` geometry (one
~346,000-pixel "hole", 48.6% of the frame), the ~20 detached predicted
components per slice, and the 2026-12-06 check showing the **training labels use
the same convention** — is in [XCT_DIAGNOSIS.md](XCT_DIAGNOSIS.md).

## Outputs

- `measurements.csv` — one row per pair: mask sizes, pixel counts, area
  fractions, relative error, Dice, IoU, symmetric boundary displacement
  (mean/p95/max), quality flags, per-criterion checks and `within_tolerance`.
- `summary.json` — settings, tolerances, provenance (analysis commit and tree
  state), medians, number of pairs within tolerance and any per-pair errors.

The acceptance gates are Dice ≥ 0.85, IoU ≥ 0.74, boundary mean ≤ 1 px and
area-fraction relative error ≤ 10% ([ACCEPTANCE.md](../../ACCEPTANCE.md)).
Targets are Dice ≥ 0.95 and IoU ≥ 0.90. XCT contrast differs from the optical
Al–Cu anchor, so a pass here supports the segmentation pipeline but does not by
itself sign off the anchor set.

## Process gate

`evaluate_masks.py` always exits 0; that is not acceptance. The read-only
`mask_signoff_status(output_dir)` helper blocks sign-off unless all of the
following hold:

- at least eight pairs were evaluated (`pairs_evaluated >= 8`);
- `pairs_evaluated == pairs_total`;
- `pairs_within_tolerance == pairs_total`;
- no pair carries an `error`;
- every required metric is present, finite and numeric on every row;
- every row is flagged `within_tolerance`.

The gate was tightened on 2026-12-04 so a run that evaluates every pair but
leaves some pair outside the floors can no longer report `signed_off`. With the
eight-pair artifact above it returns `status: blocked`,
`pairs_within_tolerance: 0`, and one problem per out-of-tolerance pair.

Generated output lives in the ignored `validation/mask_metrics/output*/`
directory; the canonical default-run artifact is
`validation/mask_metrics/output/`.
