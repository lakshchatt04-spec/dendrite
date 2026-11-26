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
fields; Al–Cu IDs 1–5 now include `expert_point_count_dendritic`,
`expert_point_count_total`, `expert_area_fraction` and
`expert_area_fraction_error_pct`. `validation/review/contact_sheets/` has 10
sheets (alloys × folder label). The automation made no scientific call;
`anchor_error.json` stays `unmeasured` until a named reviewer fills
`annotation_filled.csv`. Full-resolution overlays are under the ignored
`validation/review/overlays/`.

## Evidence boundaries and dataset roles

- Gawert & Bähr supports general ~10% metallographic precision only. It does
  not transfer directly to Al–Cu area fraction; the direct Al–Cu point counts
  in `validation/review/annotation_filled.csv` are the sole basis for the 10%
  claim. The headline point-count median is a descriptive check, not a
  statistical acceptance test.
- The approved MDF/XCT `HandSeg` pixel-mask gate is unchanged, but optical
  overlap is unmeasured because XCT contrast differs from optical microscopy.
  Optical-mask acquisition is an external blocker in `TODOS.md`.
- 2D optical fields precede 3D/XCT-first work: the accepted quantity is a 2D
  area fraction with direct Al–Cu point counts, while 3D volumes need separate
  stereological and acquisition criteria.
- Fe–C–X images are negative controls in this archive, not an anchor. The
  labelled benchmark plus domain validation, not the classical algorithm alone,
  is the defensible moat; a recurring competitive-review cadence is deferred.
- Dice ≥0.85 / IoU ≥0.74 and ≤1 px boundary displacement remain provisional
  floors until real-mask measurement, and v1 remains measurement-only.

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

## Unstable-variant justifications

| Image ID | Variant | Area delta | Count delta | Reviewer | Note |
|---|---|---|---|---|---|
| Dendritic/1.1.jpg | background_gaussian | -0.355550 | 0.406452 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.1.jpg | background_none | 0.462128 | -0.032258 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.1.jpg | background_radius_15 | -0.196199 | 0.064516 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.1.jpg | background_radius_60 | 0.503231 | 0.058065 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.1.jpg | min_feature_20 | 0.032767 | 0.580645 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.1.jpg | min_feature_200 | -0.119455 | -0.638710 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.1.jpg | smoothing_2 | 0.288924 | -0.419355 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.2.jpg | background_gaussian | -0.395538 | 2.933333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.2.jpg | threshold_+0.05 | -0.077187 | 0.283333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.2.jpg | threshold_-0.05 | 0.185049 | -0.383333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.3.jpg | background_gaussian | -0.507234 | 0.393519 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.3.jpg | background_radius_15 | -0.105038 | 0.162037 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.3.jpg | bar_visible | -0.363267 | 0.064815 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.3.jpg | threshold_+0.05 | -0.102869 | 0.055556 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/1.3.jpg | threshold_-0.05 | 0.125038 | -0.060185 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/10.jpg | background_gaussian | -0.436349 | 3.161290 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/10.jpg | background_radius_15 | -0.074680 | 0.290323 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/10.jpg | min_feature_20 | 0.005576 | 1.161290 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/10.jpg | min_feature_200 | -0.007703 | -0.516129 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/10.jpg | smoothing_0 | 0.134242 | -0.322581 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/10.jpg | smoothing_2 | -0.102644 | 0.032258 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/11.jpg | background_gaussian | -0.236797 | 88.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/11.jpg | background_radius_15 | -0.047468 | 9.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/11.jpg | min_feature_20 | 0.000254 | 4.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/11.jpg | smoothing_2 | -0.022309 | 11.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/11.jpg | threshold_+0.05 | -0.011995 | 5.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/12.1.jpg | background_gaussian | -0.431257 | 14.384615 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/12.1.jpg | background_none | 0.020784 | -0.230769 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/12.1.jpg | min_feature_20 | 0.000884 | 0.846154 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/12.1.jpg | min_feature_200 | -0.002765 | -0.769231 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/12.1.jpg | threshold_-0.05 | 0.023460 | -0.538462 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/12.2.jpg | threshold_-0.05 | 0.016742 | -0.333333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/13.jpg | background_gaussian | -0.130138 | 10.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/13.jpg | background_radius_15 | -0.026212 | 0.500000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/13.jpg | smoothing_0 | 0.002891 | -0.500000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/13.jpg | threshold_+0.05 | -0.003019 | 0.500000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/13.jpg | threshold_-0.05 | 0.001047 | -0.500000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/2.1.jpg | background_gaussian | -0.509773 | 0.967033 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/2.1.jpg | background_none | 0.100858 | -0.285714 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/2.1.jpg | min_feature_20 | 0.030968 | 0.653846 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/2.1.jpg | min_feature_200 | -0.097146 | -0.620879 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/2.1.jpg | smoothing_2 | -0.125465 | 0.032967 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/2.1.jpg | threshold_-0.05 | 0.147263 | -0.258242 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/2.2.jpg | background_gaussian | -0.307850 | 0.762712 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/2.3.jpg | background_gaussian | -0.416502 | 1.342105 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/2.3.jpg | background_radius_15 | -0.093570 | 0.289474 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/2.3.jpg | threshold_+0.05 | -0.056437 | 0.407895 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/20.1.gif | background_gaussian | -0.209208 | -0.179487 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/20.1.gif | min_feature_20 | 0.120154 | 0.923077 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/20.1.gif | min_feature_200 | -0.286772 | -0.711538 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/20.1.gif | smoothing_0 | 0.639751 | -0.448718 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/20.1.gif | smoothing_2 | 0.036911 | -0.596154 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/20.1.gif | threshold_-0.05 | 0.110283 | -0.032051 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/3.jpg | background_gaussian | -0.357616 | 1.651515 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/3.jpg | min_feature_20 | 0.007160 | 0.272727 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/3.jpg | min_feature_200 | -0.047248 | -0.500000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/3.jpg | threshold_+0.05 | -0.069505 | 0.227273 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.1.jpg | background_gaussian | -0.419896 | -0.120000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.1.jpg | background_none | 0.712916 | -0.640000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.1.jpg | background_radius_15 | -0.428586 | 0.640000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.1.jpg | background_radius_60 | 0.552202 | -0.360000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.1.jpg | min_feature_20 | 0.003125 | 0.360000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.1.jpg | min_feature_200 | -0.005239 | -0.240000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.1.jpg | smoothing_2 | -0.001866 | -0.280000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.2.jpg | background_gaussian | 1.043343 | 1.857143 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.2.jpg | background_radius_15 | -0.662446 | -0.428571 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.2.jpg | background_radius_60 | 5.372496 | 0.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.2.jpg | bar_visible | -0.328179 | -0.285714 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/4.2.jpg | threshold_-0.05 | 0.098923 | 0.428571 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.1.jpg | background_gaussian | -0.625329 | 99.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.1.jpg | background_none | 0.018960 | -0.666667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.1.jpg | background_radius_15 | -0.138728 | 5.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.1.jpg | background_radius_60 | 0.013272 | -0.333333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.1.jpg | min_feature_20 | 0.000594 | 1.333333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.1.jpg | min_feature_200 | -0.000520 | -0.666667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.1.jpg | smoothing_2 | -0.028268 | 1.666667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.1.jpg | threshold_+0.05 | -0.008428 | -0.333333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.2.jpg | background_gaussian | -0.117752 | 1.485714 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.2.jpg | background_radius_15 | -0.734386 | 1.085714 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/5.2.jpg | background_radius_60 | 1.370667 | -0.942857 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/6.1.jpg | background_gaussian | -0.270927 | 0.620155 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/6.1.jpg | min_feature_20 | 0.021951 | 0.689922 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/6.1.jpg | min_feature_200 | -0.057424 | -0.596899 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/6.1.jpg | smoothing_0 | 0.081730 | 0.356589 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/6.1.jpg | smoothing_2 | 0.035379 | -0.441860 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/7.1.jpg | background_gaussian | -0.232000 | 0.305556 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/7.1.jpg | min_feature_20 | 0.010664 | 0.222222 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/7.1.jpg | min_feature_200 | -0.041198 | -0.256944 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/7.1.jpg | smoothing_0 | 0.197483 | -0.152778 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/8.1.jpg | background_gaussian | -0.346845 | 0.850000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/8.1.jpg | background_none | 0.079816 | -0.700000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/8.1.jpg | background_radius_15 | -0.407284 | 1.250000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/8.1.jpg | min_feature_200 | -0.006245 | -0.400000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/8.2.jpg | threshold_+0.05 | -0.103656 | 0.170213 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/8.3.jpg | threshold_+0.05 | -0.129678 | 0.304348 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/8.4.jpg | threshold_+0.05 | -0.205795 | 0.156627 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/9.1.jpg | background_gaussian | -0.452806 | 1.309524 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/9.1.jpg | background_radius_15 | -0.174419 | 0.571429 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/9.1.jpg | min_feature_20 | 0.002480 | 0.357143 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/9.1.jpg | min_feature_200 | -0.013441 | -0.619048 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/9.1.jpg | smoothing_2 | 0.005018 | -0.238095 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Dendritic/9.2.jpg | threshold_-0.05 | 0.208092 | -0.354167 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000212.jpg | background_gaussian | -0.408527 | 1.526316 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000212.jpg | background_none | 1.314961 | -0.964912 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000212.jpg | background_radius_15 | -0.565912 | 1.578947 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000212.jpg | background_radius_60 | 1.308214 | -0.964912 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000212.jpg | min_feature_20 | 0.004444 | 0.403509 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000212.jpg | min_feature_200 | -0.014550 | -0.491228 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000212.jpg | smoothing_2 | 0.056121 | -0.263158 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000212.jpg | threshold_-0.05 | 0.122417 | -0.070175 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000241.jpg | background_gaussian | -0.546738 | 19.583333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000241.jpg | background_radius_15 | -0.400123 | 7.250000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000241.jpg | min_feature_20 | 0.000655 | 0.750000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000241.jpg | min_feature_200 | -0.002158 | -0.666667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000241.jpg | smoothing_0 | 0.013565 | 0.416667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000241.jpg | threshold_+0.05 | -0.009565 | 0.250000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000487.jpg | threshold_+0.05 | -0.061274 | 0.533333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000488.jpg | threshold_+0.05 | -0.014865 | -0.285714 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000488.jpg | threshold_-0.05 | 0.050853 | -0.428571 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000489.jpg | threshold_+0.05 | -0.108186 | -0.173469 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000489.jpg | threshold_-0.05 | 0.152190 | 0.163265 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000491.jpg | threshold_+0.05 | -0.088122 | 0.261905 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000491.jpg | threshold_-0.05 | 0.295535 | -0.484127 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000492.jpg | threshold_-0.05 | 0.074864 | -0.273585 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000497.jpg | threshold_+0.05 | -0.124854 | 0.144928 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000498.jpg | threshold_+0.05 | -0.115541 | 0.023810 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000499.jpg | threshold_-0.05 | 0.004196 | -0.600000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000505.jpg | threshold_+0.05 | -0.257141 | 0.176471 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000506.jpg | threshold_-0.05 | 0.079203 | 0.300000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000507.jpg | threshold_+0.05 | -0.064588 | 0.270833 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000508.jpg | threshold_-0.05 | 0.044473 | -0.268293 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000528.jpg | threshold_-0.05 | 0.099882 | -0.238095 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000529.jpg | bar_visible | -0.154285 | 0.431818 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000529.jpg | threshold_+0.05 | -0.200257 | 0.681818 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000532.jpg | threshold_-0.05 | 0.105513 | -0.147727 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000533.jpg | threshold_+0.05 | -0.096719 | 0.394737 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000533.jpg | threshold_-0.05 | 0.039430 | 0.263158 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000534.jpg | threshold_-0.05 | 0.102259 | -0.047337 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000535.jpg | threshold_-0.05 | 0.162311 | -0.122995 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000537.jpg | threshold_-0.05 | 0.127497 | -0.123377 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000657.gif | background_gaussian | -0.250313 | 1.666667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000657.gif | background_radius_15 | 0.730826 | -0.416667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000657.gif | background_radius_60 | 0.188745 | -0.250000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000657.gif | bar_visible | 0.149185 | -0.083333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000657.gif | threshold_+0.05 | -0.138654 | 0.166667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000657.gif | threshold_-0.05 | 0.179858 | -0.083333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000659.gif | background_gaussian | 0.269391 | 8.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000659.gif | background_radius_15 | 2.321226 | 8.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000660.gif | background_gaussian | -0.820301 | 1.600000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000660.gif | background_radius_15 | -0.623502 | 1.600000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000660.gif | background_radius_60 | -0.917488 | -0.800000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000660.gif | threshold_+0.05 | -0.023442 | -0.400000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000661.gif | background_gaussian | 0.202576 | 0.466667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000661.gif | background_radius_15 | 0.136467 | 0.133333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000661.gif | threshold_+0.05 | -0.107022 | 0.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000661.gif | threshold_-0.05 | 0.101784 | 0.200000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000668.gif | background_gaussian | -0.363335 | -0.077922 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000668.gif | background_radius_15 | -0.093139 | -0.805195 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000668.gif | background_radius_60 | 0.870371 | 0.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000668.gif | threshold_+0.05 | -0.126706 | 0.064935 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000669.gif | background_gaussian | -0.296575 | 1.400000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000669.gif | background_radius_60 | 0.807609 | 1.400000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000669.gif | threshold_+0.05 | -0.065859 | 0.933333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000669.gif | threshold_-0.05 | 0.118839 | -0.133333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000842.jpg | background_gaussian | -0.411513 | 1.492063 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000842.jpg | background_radius_15 | 0.155558 | 0.460317 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000842.jpg | background_radius_60 | 0.205908 | -0.222222 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000842.jpg | bar_visible | -0.119904 | -0.063492 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/000842.jpg | threshold_-0.05 | 0.110139 | 0.190476 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.1.jpg | background_gaussian | -0.973050 | -0.981203 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.1.jpg | background_none | 0.437271 | -0.789474 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.1.jpg | background_radius_60 | -0.941824 | -0.969925 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.1.jpg | bar_visible | -0.947142 | -0.981203 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.1.jpg | min_feature_20 | 0.033992 | 0.402256 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.1.jpg | min_feature_200 | -0.191670 | -0.654135 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.1.jpg | smoothing_0 | 0.083967 | -0.330827 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.1.jpg | smoothing_2 | -0.968005 | -0.984962 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.1.jpg | threshold_-0.05 | 0.103651 | -0.142857 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.2.jpg | background_gaussian | -0.262664 | 0.344828 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/1.2.jpg | bar_visible | 0.021062 | -0.413793 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/12.jpg | background_gaussian | -0.449931 | -0.173077 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/12.jpg | background_none | 2.689771 | -0.980769 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/12.jpg | background_radius_15 | -0.623173 | 0.173077 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/12.jpg | background_radius_60 | -0.079968 | -0.480769 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/12.jpg | bar_visible | -0.839207 | -0.634615 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/12.jpg | min_feature_20 | 0.011731 | 0.461538 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/12.jpg | min_feature_200 | -0.038533 | -0.500000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/13.1.jpg | background_gaussian | -0.538541 | 0.609756 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/13.1.jpg | background_none | 3.375648 | -0.829268 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/13.1.jpg | background_radius_15 | -0.485117 | 0.292683 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/13.1.jpg | background_radius_60 | 0.742180 | -0.268293 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/13.1.jpg | min_feature_20 | 0.007234 | 0.292683 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/13.1.jpg | min_feature_200 | -0.020023 | -0.317073 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/13.1.jpg | smoothing_2 | 0.098433 | -0.268293 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/13.2.jpg | bar_visible | -0.354196 | -0.095238 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/13.2.jpg | threshold_+0.05 | -0.145933 | -0.095238 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/13.2.jpg | threshold_-0.05 | 0.101936 | 0.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/2.jpg | background_gaussian | -0.714032 | 4.026316 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/2.jpg | background_none | -0.050517 | 0.315789 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/2.jpg | background_radius_15 | -0.028826 | 0.368421 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/2.jpg | min_feature_20 | 0.003472 | 0.394737 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/2.jpg | min_feature_200 | -0.019989 | -0.605263 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/2.jpg | smoothing_0 | 0.001467 | 0.552632 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/2.jpg | smoothing_2 | 0.042823 | -0.210526 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/2.jpg | threshold_+0.05 | -0.028413 | 0.342105 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/20.1.jpg | background_gaussian | -0.465718 | 2.014286 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/20.1.jpg | background_none | 0.716025 | -0.771429 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/20.1.jpg | background_radius_15 | -0.113768 | 0.185714 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/20.1.jpg | background_radius_60 | 0.209514 | -0.385714 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/20.1.jpg | min_feature_20 | 0.014653 | 0.857143 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/20.1.jpg | min_feature_200 | -0.029468 | -0.600000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/20.1.jpg | smoothing_2 | -0.027820 | -0.357143 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/3.jpg | background_gaussian | -0.245674 | 2.080000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/3.jpg | background_none | 0.691449 | -0.760000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/3.jpg | background_radius_15 | -0.763739 | 3.040000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/3.jpg | background_radius_60 | 0.691918 | -0.840000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/3.jpg | min_feature_20 | 0.003791 | 0.720000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/3.jpg | min_feature_200 | -0.010619 | -0.600000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/3.jpg | smoothing_2 | -0.014516 | -0.280000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/4.jpg | background_gaussian | 1.043343 | 1.857143 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/4.jpg | background_none | 5.084191 | -0.142857 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/4.jpg | background_radius_15 | -0.662446 | -0.428571 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/4.jpg | background_radius_60 | 5.372496 | 0.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/4.jpg | bar_visible | -0.328179 | -0.285714 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/4.jpg | min_feature_20 | 0.004079 | 0.285714 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/4.jpg | min_feature_200 | -0.018202 | -0.571429 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/4.jpg | smoothing_0 | -0.049553 | 0.428571 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/4.jpg | smoothing_2 | 0.051805 | -0.285714 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/4.jpg | threshold_-0.05 | 0.098923 | 0.428571 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.1.jpg | background_gaussian | -0.967421 | -0.750000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.1.jpg | background_none | 1.392277 | -0.916667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.1.jpg | background_radius_15 | -0.889371 | 0.916667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.1.jpg | background_radius_60 | 1.307091 | -0.875000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.1.jpg | min_feature_20 | 0.002263 | 0.333333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.1.jpg | min_feature_200 | -0.012939 | -0.500000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.2.jpg | background_gaussian | 0.081307 | 0.250000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.2.jpg | background_radius_60 | 5.483061 | 5.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.2.jpg | bar_visible | 1.052212 | 0.250000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.3.jpg | background_gaussian | -0.305987 | -0.117284 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.3.jpg | bar_visible | -0.100337 | -0.083333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.4.jpg | background_gaussian | -0.599860 | 1.782609 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.4.jpg | background_radius_15 | -0.147715 | 0.304348 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.4.jpg | bar_visible | -0.068186 | 0.202899 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.4.jpg | threshold_+0.05 | -0.054367 | 0.289855 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/5.4.jpg | threshold_-0.05 | 0.114406 | -0.144928 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.1.jpg | background_gaussian | -0.702856 | 1.810811 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.1.jpg | background_none | 0.363481 | -0.378378 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.1.jpg | background_radius_15 | -0.241994 | 0.594595 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.1.jpg | background_radius_60 | 0.603932 | -0.783784 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.1.jpg | bar_visible | -0.950285 | -0.918919 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.1.jpg | min_feature_20 | 0.013655 | 0.729730 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.1.jpg | min_feature_200 | -0.039430 | -0.675676 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.1.jpg | smoothing_2 | -0.018204 | -0.256757 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.1.jpg | threshold_-0.05 | 0.299446 | -0.243243 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.2.jpg | bar_visible | -0.928470 | -0.951456 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/6.2.jpg | threshold_+0.05 | -0.112529 | -0.038835 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/7.1.jpg | bar_visible | 1.086974 | 0.250000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/7.1.jpg | smoothing_0 | 0.056112 | 0.250000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/7.1.jpg | smoothing_2 | 0.209619 | 0.000000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/7.2.jpg | bar_visible | -0.163267 | 0.053254 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/7.2.jpg | threshold_-0.05 | 0.104635 | -0.165680 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.1.jpg | background_gaussian | -0.671796 | 1.771084 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.1.jpg | background_none | 0.154818 | -0.180723 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.1.jpg | background_radius_15 | -0.134854 | 0.578313 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.1.jpg | background_radius_60 | 0.134236 | -0.048193 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.1.jpg | bar_visible | -0.146829 | 0.409639 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.1.jpg | min_feature_20 | 0.021223 | 1.132530 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.1.jpg | min_feature_200 | -0.034662 | -0.590361 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.1.jpg | smoothing_0 | -0.052876 | 0.325301 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.1.jpg | threshold_+0.05 | -0.099816 | 0.240964 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.2.jpg | bar_visible | -0.364639 | -0.052632 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.2.jpg | threshold_+0.05 | -0.142587 | -0.032895 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.3.jpg | bar_visible | -0.903212 | -0.853659 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.3.jpg | threshold_+0.05 | -0.109146 | 0.024390 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.3.jpg | threshold_-0.05 | 0.101622 | 0.243902 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.4.jpg | bar_visible | -0.050831 | 0.500000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.4.jpg | threshold_+0.05 | -0.061302 | 0.650000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/8.4.jpg | threshold_-0.05 | 0.023144 | -0.300000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.1.jpg | background_gaussian | -0.842798 | 4.083333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.1.jpg | background_none | 0.038081 | -0.833333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.1.jpg | background_radius_15 | -0.022274 | -0.333333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.1.jpg | background_radius_60 | 0.046083 | -0.500000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.1.jpg | bar_visible | -0.002711 | -0.416667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.1.jpg | min_feature_20 | 0.001726 | 0.583333 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.1.jpg | min_feature_200 | -0.008438 | -0.750000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.1.jpg | smoothing_0 | -0.139288 | 0.916667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.1.jpg | smoothing_2 | 0.029612 | -0.416667 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.1.jpg | threshold_-0.05 | 0.010423 | -0.250000 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
| Non-Dendritic/9.4.jpg | threshold_+0.05 | -0.013536 | 0.222222 | pending-domain-reviewer | Blocked on a named domain reviewer; sensitivity diagnostic only, not measurement-accuracy evidence. |
