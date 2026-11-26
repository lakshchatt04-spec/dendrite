# Scope and acceptance criteria

This document fixes the v1 scope and the provisional numerical tolerances used
to judge the measurement pipeline. It is intentionally separate from
[VALIDATION.md](VALIDATION.md), which records what was actually observed on
real micrographs. The target alloy and primary quantity are fixed below; the
tolerances remain **provisional** until pixel-labelled images are available for
a sign-off test.

## Scope decision: measurement-only v1

Dendrite v1 is a **measurement tool**. It segments a field and reports morphology
(area fraction, feature and branch morphology, spacing); it does **not** decide
whether the field contains dendrites. A dendrite/non-dendritic classifier is
deferred.

Reasons, from the real-image validation:

- The primary dataset has only image-level folder labels, no pixel masks, so
  segmentation accuracy cannot be measured on it.
- Non-dendritic controls frequently produced dendrite-like measurements:
  median area fraction 0.454 and 39.5 features, versus 0.566 and 36.5 for
  dendritic fields; one control reached area fraction 0.875.
- The exploratory rank comparison gave area-fraction AUC 0.709 (p = 0.063,
  n = 14 per group) and feature-count AUC 0.538. That is not a reliable
  classifier, and reporting it as one would overstate the evidence.
- Classification needs its own labelled dataset, its own error metric
  (false-positive/false-negative rates at a declared operating point), and its
  own acceptance criteria. It will be added only after pixel-level validation.

Consequence for users: a nonzero dendrite-area measurement means "the selected
regions look like dendrites under these settings", not "this is a dendritic
alloy". The report must keep that distinction visible.

## Target alloy and primary quantity

The anchor for acceptance is **hypoeutectic Al–Cu (Al 75 / Cu 25 wt%),
reflected-light optical micrographs** from the primary dataset
([10.17632/nyb6mycvfd.1](https://doi.org/10.17632/nyb6mycvfd.1), micrograph IDs
1 and 3; ID 2 is SEM of the same composition and serves as the modality check).

Why this anchor:

- It is the best-replicated system in the curated set: IDs 1–5 provide matched
  dendritic/non-dendritic pairs at the same compositions, in both optical and
  SEM imaging. Calibration spans 15–80 µm bars (0.055–0.29 µm/px) for IDs 1–4.
- Al–Cu is a classical dendrite-arm-spacing system, and the ~10% expert-scatter
  result from Gawert & Bähr (Al–Si optical micrographs) transfers as the same
  measurement task on the same imaging modality.
- It avoids the two misleading shortcuts in this archive: Fe–C–X is numerous
  (319 images) but mostly non-dendritic steel/cast-iron morphologies, and Al–Si
  has only two images here, too few to validate against.

The **primary reported quantity is `dendrite_area_fraction`** (µm² and px² are
reported alongside it). It is the most direct output of segmentation, the
quantity the 10% metallography tolerance is defined for, and it does not depend
on skeleton or core-detection choices.

`nearest_core_spacing` and `density_pdas` are **secondary** morphology outputs.
They are PDAS-like estimates, not secondary dendrite arm spacing (SDAS); v1 must
not label them SDAS until an SDAS measurement is implemented and validated.
Branch width, matrix gap width, and feature count remain diagnostic and are
subject to the quality gates below.

Other datasets have defined roles, not equal weight:

| Material / set | Role |
|---|---|
| Al–Cu optical and SEM (IDs 1–5) | Primary measurement anchor and modality check. |
| Al–Zn XCT `HandSeg` ([10.18126/cxf3-hrum](https://doi.org/10.18126/cxf3-hrum)) | Pixel-mask sign-off for Dice/IoU, boundary error, and area-fraction error only; contrast differs from optical imaging. |
| Al–Si | Intended transfer check for the 10% spacing tolerance, but Al–Si / Al–Si–Na metadata has no images in the downloaded archive; requires separate data acquisition. |
| Bi–Cd, Cu–Sn, Cu–Ni | Cross-alloy robustness of the same settings. |
| Fe–C–X | Negative controls, not an anchor. |

One Al–Cu field is a known stress case: ID 5 has a 400 µm bar (1.45 µm/px),
area fraction 0.977 and only 3 features. It must be flagged as merged/saturated
and withheld from headline summaries, not averaged into the anchor statistic.

## Literature evidence for tolerances

| Source | Reported figure | Relevance |
|---|---|---|
| [ASM Handbook, *Quantitative Metallography*](https://dl.asminternational.org/handbooks/book/chapter/2122699/Quantitative-Metallography) | Point counting/area-fraction work: "Usually, a 10% relative accuracy is adequate" | Basis for a 10% relative-error tolerance on area fraction. |
| ASTM E562 practice, summarized by [Vander Voort](https://www.buehler.com/assets/solutions/technotes/vol1_issue5.pdf) | Relative accuracy depends on number of fields and phase fraction; ASTM E562 assesses it from the standard deviation of field measurements | Report uncertainty from repeated fields, not a single number. |
| ASTM E112 as quoted by [Evans et al., 2024](https://doi.org/10.1007/s13632-024-01124-8) | ~700 counted grains gives about 10% relative accuracy; "relative accuracy of 10% or lower is considered acceptable precision for most purposes" | Basis for a 10% relative tolerance on spacing/count-like quantities. |
| [Gawert & Bähr, 2021](https://doi.org/10.3390/ma14112827) (Al–Si SDAS) | Manual SDAS distributions had σ ≈ 2–3 px, roughly 10% of the mean; automated deviations were of the same order as manual scatter, with only one sub-image slightly outside the manual ±1σ band | A spacing tolerance tighter than manual repeatability is not meaningful; ~10% is a defensible target. |
| [Ning et al., 2025](https://doi.org/10.3390/ma18215007) (core–shell TEM) | Dice 0.967, IoU 0.946, shell-thickness deviation within 5% | A specialized deep model's result: useful as a **stretch** target for thickness, not a v1 classical-pipeline baseline. |
| [Biswas et al., 2023](https://doi.org/10.1038/s41598-023-32318-9) (MetalDAM) | mean IoU 0.677 on a public metallography benchmark | Published context: ~0.67 IoU is a real benchmark result, so an overlap floor around Dice 0.85 / IoU 0.74 is already demanding. |
| [James et al., 2022](https://arxiv.org/abs/2205.01167) (dendrite XCT, 3D U-Net) | pixel-wise accuracy 99.84%, boundary displacement error 0.58 px | Pixel accuracy is inflated by class imbalance; prefer overlap plus boundary displacement in pixels. 0.58 px is a learned-3D reference, not a v1 requirement. |

Pixel accuracy is deliberately **not** an acceptance metric: with a small
foreground fraction it can be high while boundaries are wrong. Overlap (Dice,
IoU) plus a distance-based boundary error and the derived physical measurement
error are the metrics that matter.

## Provisional acceptance criteria for v1

These are targets for a sign-off run on a labelled set, not claims that v1
already meets them. "Current status" reflects three runs: the original
28-image / 336-analysis baseline in [VALIDATION.md](VALIDATION.md), the
post-fix 28-image / 336-analysis rerun in `validation/core_fixes/`, and the
expanded 89-image / 479-analysis run in `validation/anchor_expansion/`.

| Check | Provisional tolerance | Evidence / rationale | Current status |
|---|---|---|---|
| Scale calibration | High-confidence detected bar; bar ≥50 px, so ±1 px edge reading gives ≤2% relative calibration error. Missing or low-confidence bar → withhold all physical units. | 100/L % edge uncertainty; measured bars in the curated set were ≥97 px (≤1%). | Calibration inputs, uncertainty and physical-unit gating are now in `dendrite/calibration.py`, the API and the report. Expanded run: 98–291 px bars → 0.34–1.02% uncertainty, all high-confidence. **Pass on available images.** |
| Dendrite area fraction | ≤10% relative error against expert mask or point count; ≤10% relative change across the tested parameter neighbourhood. | ASM Handbook / ASTM E112 10% relative accuracy. | Pixel error still unmeasured (no masks). Threshold ±0.05 now +5.4% / −4.6% median on the 28-image rerun (Al–Cu +7.7% / −7.0% in the expanded run): **threshold stability passes**. Gaussian background still −35.7% median, with individual Al–Cu fields up to +18.5%. |
| Feature count | Diagnostic only. Flag when it changes >20% across the tested neighbourhood; never treat it as a dendrite detector. | Gawert & Bähr manual scatter; observed ±30–62% sensitivity. | Threshold now −12.7% / +10.0% in the 28-image rerun, but Gaussian background is +114% median (3→300 features in one field) and min-size changes are +62% / −56%. The opt-in uncertainty report lists `unstable_variants` for >20% changes, but no flag is attached to the primary result: **partial**. |
| Branch width / matrix gap / spacing | ≤10% relative error versus manual reference; ≤5% is a stretch target for a single well-defined thickness quantity. Suppress these metrics on merged fields. | Gawert & Bähr (~10% human scatter); Ning et al. (≤5% thickness, specialized model). | Error still unmeasured. Merged fields are now gated: 43/48 saturated runs flagged in the 28-image rerun and 7 saturated baselines in the expanded run; gated metrics are nulled in the API/report. Five labelled saturated runs fell below the gate under background variants and remain unflagged. |
| Segmentation overlap (only with pixel masks) | Dice ≥0.85 and IoU ≥0.74 minimum; Dice ≥0.95 / IoU ≥0.90 target; boundary displacement ≤1 px target. | Biswas et al. (IoU 0.677 benchmark), Ning et al. (0.967/0.946), James et al. (0.58 px boundary error). | Unchanged: unmeasured on real images; synthetic tests cover exact masks only. MDF/XCT `HandSeg` set still required. |
| Quality gating | Withhold branch width and spacing when area fraction >0.9 or feature count ≤3; flag a visible scale bar that was not masked; flag low-confidence calibration. | Observed saturation and scale-bar bias (up to +7.7% area, +22% width). | **Implemented** in `analysis.py`, API and report. In the 28-image rerun, 28/28 `bar_visible` runs were flagged, 0 masked runs falsely flagged, and 43/48 saturated runs flagged. Expanded run produces real-image flags on 7 baselines. |
| Per-image uncertainty | Report median and IQR over the declared parameter neighbourhood alongside the chosen preset; state calibration and preset in every report. | ASTM E562 uncertainty from field-to-field variation; observed parameter sensitivity. | **Implemented** as an opt-in (`include_uncertainty=true`) API field and report artifacts (`uncertainty.json`, `uncertainty.csv`). Emits 11-run median/IQR/range, relative-change tolerances, flag stability and unstable variants per image, alongside calibration uncertainty, settings and thresholds. It is a sensitivity diagnostic, not a measurement-error or confidence-interval estimate. |

### What is explicitly out of scope for sign-off

- Dendrite vs non-dendrite classification accuracy, AUC, precision/recall: no
  classifier is shipped in v1.
- Volume-fraction claims from a single 2D section unless the stereological
  assumption is stated; reports use area fraction.
- Fixed pixel radii as universal physical constants. The rolling-ball radius,
  minimum feature size, and gap peak radius need physical-unit equivalents or a
  per-image justification.
- Depth-resolved or 3D spacing metrics: v1 operates on 2D fields.

## Sign-off conditions

The acceptance table can be signed off only when:

1. A small MDF/XCT `HandSeg` slice/mask subset (DOI
   [10.18126/cxf3-hrum](https://doi.org/10.18126/cxf3-hrum)) is available for
   Dice/IoU, boundary error, and area-fraction error.
2. The 10% area-fraction tolerance is evaluated on the declared anchor set
   (Al–Cu, IDs 1–5), with merged fields such as ID 5 gated rather than averaged
   into the headline statistic, and spacing kept as a secondary result.
3. Quality flags and opt-in per-image parameter-neighbourhood uncertainty are
   emitted by the API and report (done).
4. The merged/saturated mode is gated rather than fixed. Threshold stability now
   passes and the validated preset is exposed by `/api/defaults`; Gaussian
   background and extreme minimum-feature sizes remain outside that preset and
   still need a fix or a per-image justification before the full neighbourhood
   stability check can be signed off.
