# Agent D handoff — expanded Al–Cu and cross-alloy validation

**Status:** complete for #8; review package prepared for #7. No root document
(`VALIDATION.md`, `ACCEPTANCE.md`, `README.md`) was edited — consolidation is
for the document owner.

## Run

- 89 images, 479 analyses, 2026-11-25T01:30Z (UTC).
- Analysis core: commit `fa12cd69c0c529fc29bebbc8af3cba77c4011b40` (post-C
  threshold-stability fix), working tree clean at run time. Provenance is also
  recorded in `summary.json`.
- Product flag inputs (`scale_bar_px`, `scale_bar_confidence`, `bar_masked`)
  were accepted by the core; product flags and calibration uncertainty are in
  `measurements.csv`.
- Selected bars: 98–291 px, so calibration uncertainty is 0.34–1.02% — inside
  the ≤2% acceptance criterion. All selected images have high-confidence bars.

## Selection

`curated_core` 24 images (the original 14+14 set), `al_cu_expanded` 17,
`cross_alloy_expanded` 48. By alloy: Al–Cu 27 (11 dendritic, 16 controls),
Bi–Cd 24 (12/12), Cu–Ni 2 (2/0), Cu–Sn 36 (3/33). Al–Si / Al–Si–Na have
metadata but no images in the downloaded archive; recorded as unavailable.
Exclusions and reasons are in `manifest.csv`.

## Results (baseline medians, post-C)

| Alloy | Dendritic area fraction (n) | Control area fraction (n) | Saturated baselines |
|---|---:|---:|---:|
| Al–Cu | 0.362 (11) | 0.331 (16) | 2 |
| Bi–Cd | 0.571 (12) | 0.430 (12) | 1 |
| Cu–Ni | 0.869 (2) | n/a (0) | 1 |
| Cu–Sn | 0.947 (3) | 0.492 (33) | 3 |

1. **Expanded Al–Cu does not improve separation.** Median area fraction is
   nearly identical between dendritic fields and same-alloy controls
   (0.362 vs 0.331). This reinforces the measurement-only scope: the pipeline
   cannot be presented as a dendrite classifier.
2. **C's threshold fix transfers.** With Otsu offset ±0.05, median area-fraction
   change is now Al–Cu +7.7% / −7.0%, Bi–Cd +5.4% / −4.6%, Cu–Ni +3.1% / −3.1%,
   Cu–Sn +1.7% / −1.0%. The 10% median stability target is met for these
   variants on every alloy group; individual Al–Cu fields still reach +18.5%.
   Before the fix the same variants moved Al–Cu by +30.5% / −22.4%.
3. **Background method remains the unstable setting.** `background_gaussian`
   changes median area fraction by −40% (Al–Cu), −31% (Bi–Cd), −34% (Cu–Ni)
   and −28% (Cu–Sn), with a maximum of +104% in one Al–Cu field. Rolling-ball
   radius variants are in `summary.json` for the anchor groups.
4. **Saturation is common and now flagged.** Seven baseline runs carry
   `merged_saturated`: `Dendritic/5.1.jpg`, `Non-Dendritic/000659.gif`,
   `Non-Dendritic/9.4.jpg`, `Dendritic/11.jpg`, and all three Cu–Sn dendritic
   fields. Branch width, gap width and spacing are excluded from summaries for
   those fields (raw values remain in `measurements.csv` with the flag).
   `bar_visible` variants carry `bar_contamination` in all 89 images, as
   expected; no baseline run does.
5. **Cross-alloy positives are weak.** Cu–Ni has only two dendritic fields and
   no clean controls after cored-dendrite descriptions were excluded; all three
   Cu–Sn dendritic fields are saturated. Those groups cannot support a
   transfer claim, only a descriptive check under the same preset.

## Review package (#7 preparation)

`validation/review/annotation_template.csv` has 89 rows with blank expert
fields; `validation/review/contact_sheets/` has 10 sheets (alloys × folder
label). The automation made no scientific call. Full-resolution overlays are
under the ignored `validation/review/overlays/`.

## Suggested consolidation points (for the document owner)

- Add the expanded selection and counts to `VALIDATION.md` dataset/scope, with
  the Al–Si availability note.
- Replace the old ±13–16% threshold-stability statement with the post-C
  per-alloy medians above, while keeping the background-method failure and the
  per-image maxima.
- Add the seven saturated baseline fields to the quality-gating evidence and
  note that the API/report flags are now observed on real images.
- Keep the classifier and sign-off conclusions unchanged: no masks, noisy
  labels, and heavy dendritic/control overlap remain.
