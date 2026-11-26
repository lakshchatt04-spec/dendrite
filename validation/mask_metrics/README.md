# Pixel-mask sign-off harness (ready, awaiting labelled data)

`evaluate_masks.py` computes the overlap and boundary metrics that cannot be
measured on the Mendeley dataset: the images there have folder labels only, with
no pixel masks. The labelled backup is
[10.18126/cxf3-hrum](https://doi.org/10.18126/cxf3-hrum) (James et al., 2022,
MDF/Globus); its manually edited `HandSeg` slices are the intended input.

**Status:** the harness and its synthetic tests are in place, but the MDF/XCT
access step is not complete, so no real-image number has been produced. Nothing
is downloaded or committed by this script.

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
- `--settings '{"background_method": "rolling_ball", "min_feature_size_px": 50}'`
  — overrides for `analyze_image`; these win over `--polarity`.
- `--limit N` — smoke run on the first N sorted pairs.
- `--output DIR` — where to write the generated files.

## Outputs

- `measurements.csv` — one row per pair: mask sizes, pixel counts, area
  fractions, relative error, Dice, IoU, symmetric boundary displacement
  (mean/p95/max), quality flags and per-criterion pass checks.
- `summary.json` — settings, tolerances, provenance (analysis commit and tree
  state), medians, number of pairs within tolerance and any per-pair errors.

The acceptance gates are Dice ≥ 0.85, IoU ≥ 0.74, boundary mean ≤ 1 px and
area-fraction relative error ≤ 10% ([ACCEPTANCE.md](../../ACCEPTANCE.md)).
Targets are Dice ≥ 0.95 and IoU ≥ 0.90. XCT contrast differs from the optical
Al–Cu anchor, so a pass here supports the segmentation pipeline but does not by
itself sign off the anchor set.

Generated output lives in the ignored `validation/mask_metrics/output/`
directory; raw dataset files stay under the ignored `data/` directory.
