# XCT sign-off diagnosis

Date: 2026-12-06
Status: **diagnosis plus implemented preset fix**. The `fill_holes` default is
unchanged, so the frozen default path is bit-identical. A size-capped
`max_fill_hole_px` setting and an `xct` preset were added; sign-off remains
`blocked` because the measured run is still 0/8 within tolerance.

Related: [`README.md`](README.md), [`../../VALIDATION.md`](../../VALIDATION.md),
[`../../TODOS.md`](../../TODOS.md), [`../../ACCEPTANCE.md`](../../ACCEPTANCE.md).

## Why this exists

The eight XCT `HandSeg` pairs measured on 2026-12-04 fail every tolerance
(0/8 within tolerance). This note separates the failure into its causes so the
next decision is evidence-based instead of a blanket "segmentation is bad".

Inputs: `data/mdf_xct/slices/c42_ObjT1_z037.png` … `z044.png` and the matching
`_HandSeg.png` labels. All numbers below come from `analyze_image` plus the same
overlap/boundary functions used by `evaluate_masks.py`.

## Finding 1 — the default preset is wrong for XCT

Median over the eight pairs:

| Settings | Predicted area fraction | GT area fraction | Note |
|---|---:|---:|---|
| Default: `rolling_ball` + `fill_holes=true` | 0.745 | 0.040 | 18.8× the GT area |
| `rolling_ball` + `fill_holes=false` | 0.258 | 0.040 | still 6.5× |
| `background_method="none"` + `fill_holes=false` | 0.049 | 0.040 | closest |

Two independent effects:

1. **Unbounded `fill_holes` fills the matrix, not holes.** It adds a median of
   **48.6% of the image** as **one ~346,000-pixel component** (plus ~400 tiny
   speckle holes, together <1% of the image). The dendrite network encloses
   large matrix cells, and `scipy.ndimage.binary_fill_holes` fills all of them.
2. **`rolling_ball` inflates the area ~5.3×** relative to no background
   subtraction (`0.258` vs `0.049`). The grey-opening correction zero-inflates
   the image, so Otsu thresholds near zero and picks up background noise.

Both are properties of the validated optical-oriented preset, not of the
labels. On this XCT data the default run is effectively segmenting the matrix.

## Finding 2 — the prediction matches the annotated structure

With `background_method="none"` and `fill_holes=false`, median over the eight
pairs:

| Metric | Value |
|---|---:|
| Dice | 0.894 |
| IoU | 0.808 |
| Predicted area fraction | 0.0486 |
| GT area fraction | 0.0396 |
| `gt → pred` boundary mean | **0.89 px** |
| `pred → gt` boundary mean | **79.6 px** |
| Predicted pixels outside GT | 6,463 |
| Predicted pixels >5 px from GT | 3,703 |
| Predicted components | 31.5 |
| Detached components (no GT overlap) | **20.5** (~3,689 px) |
| Attached components (overlap GT) | 12.0 |

Every annotated GT boundary pixel has a predicted boundary within ~1 px, and the
~12 attached components line up with the GT's 12–15 components. The symmetric
boundary error is driven almost entirely by **~20 detached predicted structures
per slice** (~3,700 px, ~10% of the predicted area) that the manual label does
not include.

The paper reports 0.58 px boundary error for a 3D U-Net on this dataset, but that
network was trained to reproduce the labelling convention and suppress exactly
these extra structures. A classical Otsu pipeline does not learn that
convention.

## What this implies

- Fixing the preset is necessary but **not sufficient**. Even with
  `fill_holes=false` and no background subtraction, the detached structures keep
  the symmetric boundary and area gates failing.
- A perfect segmenter cannot pass a symmetric boundary metric against a GT that
  omits structures it detects. The sign-off question is therefore either
  "are the extra structures real dendrites the labels omit?" or "must the
  segmenter learn to suppress them?" — a domain judgement, not an automation
  decision.
- If the detached structures were excluded, the median area error would fall to
  roughly 10%, i.e. near the floor. That is an observation, not a proposed
  exclusion: silently dropping them would be manufacturing a pass.

## Decisions

- **D-A — size-capped hole filling (applied).** Added `max_fill_hole_px`
  (default `0` = unbounded, preserving the frozen default). A positive cap only
  fills holes at most that many pixels, so the 346k-pixel matrix cell
  (47.7% of the frame) stays open. `fill_holes` and the optical defaults are
  unchanged.
- **D-B — XCT background handling (applied as a preset).** Added `XCT_PRESET`
  with `background_method="none"` and `max_fill_hole_px=100`. The default
  rolling-ball path is untouched; `evaluate_masks.py --preset xct` selects it.
  Measured: Dice 0.894, IoU 0.808, boundary 51.71 px, area error 0.212, 0/8
  within tolerance. This fixes the 5.3× area inflation but does not pass the
  gates.
- **D-C — boundary/area contract for incomplete labels (open).** Either
  (i) acquire complete labels, or (ii) define the boundary/area metric on the
  annotated support and record the labelling convention. (ii) is a contract
  change and must be explicit, not a quiet metric swap.

## What is still needed

1. A decision direction on D-C; D-A/D-B are implemented and do not lift the
   `blocked` gate on their own.
2. A logged-in Globus session to enumerate `HandSeg_Train/`, or the folder
   names, so the training labels can be checked for completeness. Anonymous
   HTTPS can fetch known objects but cannot list the collection.
3. A named domain reviewer to judge whether the ~20 detached structures are
   real dendrites omitted by the labels.

## Reproduction

```bash
python validation/mask_metrics/evaluate_masks.py \
  --slices data/mdf_xct/slices --masks data/mdf_xct/HandSeg --limit 8
```

XCT preset run (still a diagnostic — 0/8 within tolerance):

```bash
python validation/mask_metrics/evaluate_masks.py \
  --slices data/mdf_xct/slices --masks data/mdf_xct/HandSeg --limit 8 \
  --preset xct --output /tmp/xct_preset
```

Equivalent explicit settings:

```bash
python validation/mask_metrics/evaluate_masks.py \
  --slices data/mdf_xct/slices --masks data/mdf_xct/HandSeg --limit 8 \
  --settings '{"polarity": "dark", "fill_holes": true, "max_fill_hole_px": 100, "background_method": "none"}' \
  --output /tmp/xct_diagnostic
```
