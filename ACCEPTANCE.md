<!-- /autoplan restore point: "C:\\Users\\laksh\\OneDrive\\Documents\\Default Project\\dendrite\\.gstack\\tmp\\autoplan\\main-autoplan-restore-20261126-155554.md" -->
## Implementation plan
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

The anchor for acceptance is **Al–Cu micrographs** from the primary dataset
([10.17632/nyb6mycvfd.1](https://doi.org/10.17632/nyb6mycvfd.1)): optical IDs
1 (Al 75 / Cu 25, hypoeutectic) and 3 (Al 67 / Cu 33, eutectic) are the
measurement anchor, SEM ID 2 (Al 75 / Cu 25) is the modality check, and IDs 1–5
provide the full anchor set spanning hypoeutectic, eutectic and hypereutectic
compositions (ID 5 is Al 64 / Cu 36, hypereutectic).

Why this anchor:

- It is the best-replicated system in the curated set: IDs 1–5 provide matched
  dendritic/non-dendritic pairs across those compositions, in both optical and
  SEM imaging. Calibration spans 15–80 µm bars (0.055–0.29 µm/px) for IDs 1–4,
  with a 400 µm bar for ID 5 that is gated as merged/saturated.
- Al–Cu is a classical dendrite-arm-spacing system. Gawert & Bähr (Al–Si
  optical micrographs) provides general support for ~10% metallographic
  precision, not proof of transfer to Al–Cu area fraction; the direct Al–Cu
  point counts in `annotation_filled.csv` remain the acceptance basis for the
  10% claim.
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
| Feature count | Diagnostic only. Flag when it changes >20% across the tested neighbourhood; never treat it as a dendrite detector. | Gawert & Bähr manual scatter; observed ±30–62% sensitivity. | Threshold now −12.7% / +10.0% in the 28-image rerun, but Gaussian background is +114% median (3→300 features in one field) and min-size changes are +62% / −56%. The opt-in uncertainty report lists `unstable_variants` for >20% changes; an accepted fix adds an unstable-feature-count reason in `quality_detail` without adding a fourth top-level flag. |
| Branch width / matrix gap / spacing | ≤10% relative error versus manual reference; ≤5% is a stretch target for a single well-defined thickness quantity. Suppress these metrics on merged fields. | Gawert & Bähr (~10% human scatter); Ning et al. (≤5% thickness, specialized model). | Error still unmeasured. Merged fields are now gated: 43/48 saturated runs flagged in the 28-image rerun and 7 saturated baselines in the expanded run; gated metrics are nulled in the API/report. Five labelled saturated runs fell below the gate under background variants and are the accepted propagated-saturation fix target. |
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
   Dice/IoU, boundary error, and area-fraction error. Accepted as complete only
   when `validation/mask_metrics/output/summary.json` reports
   `pairs_evaluated >= 8` with `pairs_total == pairs_evaluated`, and every row
   of `validation/mask_metrics/output/measurements.csv` has non-null numeric
   `dice`, `iou`, `boundary_mean_px` and `area_fraction_relative_error`; any
   pair error or null/non-numeric required metric fails acquisition and leaves
   sign-off blocked. This is a documented acceptance check; `evaluate_masks.py`
   exit behaviour is unchanged.
2. The 10% area-fraction tolerance is evaluated on the declared anchor set
   (Al–Cu IDs 1–5, spanning hypoeutectic/eutectic/hypereutectic compositions),
   using `validation/review/annotation_filled.csv` point counts: per row
   `expert_area_fraction = expert_point_count_dendritic /
   expert_point_count_total` and `expert_area_fraction_error_pct =
   abs(automated_area_fraction - expert_area_fraction) / expert_area_fraction
   * 100`; the headline error is the median over non-gated rows only. Rows with
   `validation_saturated=true` or `product_quality_flags` containing
   `merged_saturated` (including ID 5) are gated rather than averaged, and a
   missing or zero expert point count leaves this criterion unmeasured.
3. Quality flags and opt-in per-image parameter-neighbourhood uncertainty are
   emitted by the API and report; the accepted remaining gate fixes add
   `quality_detail['unstable_feature_count']` when `neighbourhood_stability`
   finds a relative feature-count change above 20%, and inherit saturation via
   `quality_detail['propagated_saturation']` on every variant of a labelled
   saturated baseline.
4. The merged/saturated mode is gated rather than fixed. Threshold stability now
   passes and the validated preset is exposed by `/api/defaults`; Gaussian
   background and extreme minimum-feature sizes remain outside that preset and
   still need a fix or a per-image justification before the full neighbourhood
   stability check can be signed off.

<!-- autoplan-accepted:ceo -->
- Freeze segmentation and measurement math in `dendrite/analysis.py`; quality-flag and gating edits in that module remain in scope, verified by synthetic flag tests and the existing API/report gate tests.
- Enforce mask sign-off as a documented process gate: `validation/mask_metrics/output/summary.json` must report `pairs_evaluated >= 8` and `pairs_total == pairs_evaluated`, and every row of `measurements.csv` must carry non-null numeric `dice`, `iou`, `boundary_mean_px` and `area_fraction_relative_error`; any pair `error` or null/non-numeric required metric fails acquisition. `evaluate_masks.py` exit behaviour is unchanged.
- Use an explicit `baseline_saturation: bool | None` keyword on `analyze_image`, default `None`; `None` means no inherited label, `False` means the caller labelled the baseline non-saturated while existing per-variant thresholds still apply, and `True` means every variant inherits saturation. Derive it from the validated baseline result (`area_fraction > 0.9 or feature_count <= 3`) in a two-pass, baseline-first run: first compute the baseline with `None`, then re-run every variant including baseline with the derived value in `neighbourhood_stability`, `validation/core_fixes/rerun_core_checks.py` and `validation/anchor_expansion/run_expanded_validation.py`. Pass it explicitly, not via `**overrides`; `--from-measurements` summaries are excluded from validating this fix.
- All variants of a labelled saturated baseline, including Gaussian, inherit `merged_saturated=true`; `quality_detail['propagated_saturation'] = True` and `quality_detail['saturation_reason'] = 'propagated_saturation'` record the inheritance inside the existing detail dict, while a separate labelled non-saturated control stays unflagged. With no calibration, keep `quality_flags=None` and physical units withheld while retaining both detail fields; synthetic tests cover saturated flagged, control unflagged and no-calibration cases. The three top-level quality flags are unchanged.
- `neighbourhood_stability` computes `unstable_feature_count` from the existing 20% feature-count tolerance; when the maximum absolute relative change exceeds 0.20 it sets `quality_detail['unstable_feature_count'] = True` and `quality_detail['unstable_feature_count_max_abs_relative_change']` on the baseline primary result before API/report gating. The field is absent when the opt-in stability call is not made.
- Extend `validation/review/make_review_package.py` so the Al–Cu ID 1–5 rows of `annotation_template.csv` include `expert_point_count_dendritic`, `expert_point_count_total`, `expert_area_fraction` and `expert_area_fraction_error_pct`, with `expert_area_fraction = dendritic/total` and error `abs(automated_area_fraction - expert_area_fraction)/expert_area_fraction*100`; copy the filled review into `validation/review/annotation_filled.csv` and take the headline error as the median over non-gated rows, excluding `validation_saturated=true` or `product_quality_flags` containing `merged_saturated`. Missing or zero expert counts leave the criterion unmeasured; reviewer naming remains an external blocker.
- Create `TODOS.md` with the conditional Approach B follow-up if neighbourhood instability is the only open criterion after sign-off.
- Record Gaussian-background and extreme-min-feature-size justifications in `validation/anchor_expansion/FINDINGS.md` with image ID, variant, measured area/count delta and reviewer note; no acceptance without that record.
- Keep real-mask Dice/IoU/boundary and Al-Cu area-fraction tolerance results as pass-or-documented-failure; do not assume a pass without labelled data, and leave the unnamed domain reviewer and `annotation_filled.csv` as explicit sign-off blockers.
- Keep the v1 name `dendrite_area_fraction` and the measurement-only scope. Make the exact caveat "the selected regions look like dendrites under these settings" visible in API/report documentation; do not add a classifier, rename the metric or claim dendrite specificity in v1.
- Treat opt-in uncertainty, `unstable_feature_count` and propagated saturation as sensitivity/gating diagnostics only, never as measurement-accuracy proof; masks and expert point counts remain the critical path for accuracy.
- State that Gawert & Bähr supports general ~10% metallographic precision and does not transfer directly to Al-Cu area fraction; the direct Al-Cu point counts in `annotation_filled.csv` are the sole basis for the 10% area-fraction claim.
- Label the headline point-count median as a descriptive check rather than a statistical acceptance test, and label Dice/IoU thresholds as provisional until real-mask measurement.
- Keep the approved XCT `HandSeg` mask gate unchanged, but record that optical-modality overlap remains unmeasured and add optical-mask acquisition to `TODOS.md`.
- Record in `validation/anchor_expansion/FINDINGS.md` that Gawert & Bähr is general support only, why 2D fields precede 3D/XCT-first work, and why Fe-C-X images are negative controls rather than an anchor.
- Name the labelled benchmark and domain validation as the defensible moat in docs; defer a recurring competitive-review cadence to `TODOS.md`.
- Extend `TODOS.md` beyond D4's Approach B with deferred entries for the labelled benchmark, optical masks, user-visible preset failure envelope, blocker owner/date placeholders and research/beta fallback, classifier trigger after pixel validation, learned-segmentation pilot, guided point-count product, and competitive-review cadence.
- Validate `baseline_saturation` before segmentation: only `None`, `True` or `False` are accepted; any other value raises `TypeError` with the allowed values, without coercion, a fourth top-level flag or a new API error class. Verify with a synthetic unit test in `tests/test_analysis.py`.
<!-- /autoplan-accepted:ceo -->

<!-- autoplan-accepted:dx -->
- Add a five-step getting-started path in `README.md` and `API.md`, with copy-paste Python and curl examples for `analyze_image(..., baseline_saturation=None/True/False)` and for reading `quality_detail['propagated_saturation']` and `quality_detail['unstable_feature_count']`; keep the local synthetic sample as the zero-data hello world.
- State a TTHW target of under 5 minutes from clean local setup to first measurement with the synthetic sample; explicitly exclude external mask/reviewer acquisition and real-image sign-off from that target. Verify by reading back the README/API sections and running the documented synthetic command.
- Name the exact surface of `baseline_saturation`: an SDK/Python keyword used by `neighbourhood_stability` and both validation harnesses, not an HTTP form field; document a `None`/`True`/`False` decision table in `API.md`, with `False` meaning the caller labelled the baseline non-saturated while per-variant thresholds still apply.
- Add one internal `derive_baseline_saturation(result)` helper in `dendrite/analysis.py`, returning `bool` from exactly `area_fraction > 0.9 or feature_count <= 3`, and use it from `neighbourhood_stability`, `validation/core_fixes/rerun_core_checks.py` and `validation/anchor_expansion/run_expanded_validation.py`; no measurement-math change and no duplicate derivations. Verify with a synthetic unit test and a call-site readback.
- Extend the D34 `TypeError` contract so the message carries the operation, the actual invalid value, the allowed values `None`/`True`/`False`, a safe first-line fix, and the stable code `BASELINE_SATURATION_INVALID` with an `API.md` doc anchor; no coercion, no fourth top-level flag and no new API error class. Update `tests/test_analysis.py` to assert all five fields.
- Document in `VALIDATION.md` that `evaluate_masks.py` exit 0 is not sign-off acceptance: the documented gate reads `summary.json` and `measurements.csv`, and any pair `error`, null/non-numeric required metric, or `pairs_evaluated != pairs_total` blocks sign-off even when the CLI returns 0. Do not change `evaluate_masks.py` exit behaviour; keep the CAP4 conflict as a final-gate taste decision.
- Add explicit acquisition and bounded-retry recovery text for failed mask pairs and missing/zero expert point counts: acquire or correct the required artifact, rerun the evaluator or review package once, then escalate to the human owner with owner/date placeholders in `TODOS.md`. No new harness exit behaviour is authorized by this requirement.
- Document in `API.md` and `TODOS.md` that thresholds `0.9`, `feature_count <= 3`, 20% instability, the 11-run neighbourhood and Dice/IoU floors are intentionally fixed in v1; per-image justifications remain in `validation/anchor_expansion/FINDINGS.md`, while parameterized threshold overrides and an analysis-core CLI are deferred to `TODOS.md`.
- Extend `TODOS.md` with DX debt entries for an analysis-core CLI, parameterized overrides with provenance, harness agent-ready fix/recovery/trace text that does not change exit status unless separately approved, upgrade/migration notes, a community channel, and DX measurement instrumentation; preserve the existing CEO deferrals and external blockers.
- Keep all DX documentation edits in `README.md`, `API.md`, `VALIDATION.md`, `TODOS.md` and `validation/anchor_expansion/FINDINGS.md`, plus tests named above; do not edit `web/` UI files, which remain owned by another agent.
<!-- /autoplan-accepted:dx -->

<!-- autoplan-accepted:eng -->
- D38 (ENG-1): Give `neighbourhood_stability` an explicit handle on the primary `AnalysisResult` (parameter or returned baseline detail). When the opt-in call runs, merge `quality_detail['unstable_feature_count']` and `quality_detail['unstable_feature_count_max_abs_relative_change']` onto that primary result before `quality_view` and before API/report artifacts are built; keep both keys absent without opt-in and prevent cross-request leakage. Test in `tests/test_analysis.py` and `tests/test_server.py`, asserting the keys in the JSON payload, `quality.json` and `summary.csv` with `include_uncertainty=true`, and absent otherwise.
- D39 (ENG-2): In `dendrite/analysis.py`, populate `quality_detail['suppressed_fields']` for inherited saturation; in `dendrite/calibration.py`, treat `propagated_saturation is True` or `saturation_reason` as a suppression input independent of the top-level flag. With `baseline_saturation=True` and no calibration, keep `quality_flags=None`, withhold physical units, and null morphology/density fields in both API and report. Pin precedence as direct-threshold > inherited > none and test the three states.
- D40 (ENG-3): Both `validation/core_fixes/rerun_core_checks.py` and `validation/anchor_expansion/run_expanded_validation.py` must compute a first-pass baseline, call the shared derivation helper, and pass the derived label explicitly to every variant including baseline. Record `baseline_saturation_derived` and `saturation_reason` per image; assert every known-saturated baseline derives `True` and fail loudly on mismatch; mark `--from-measurements` summaries `propagation_fix_validated: false`. Add a fixture/harness self-check proving the five previously unflagged variants now carry `merged_saturated` while a non-saturated Gaussian control stays unflagged.
- D41 (ENG-4): Validate `baseline_saturation` by identity (`None`, `True`, `False`) before `load_image`; `0`, `1`, `"true"`, `np.bool_(True)` and all other values raise `TypeError` with no coercion. Strip the keyword from settings and every `overrides` recording. The single message must carry operation, bounded value repr (~120 chars), allowed values, safe first-line fix and stable code `BASELINE_SATURATION_INVALID` with an `API.md` anchor; no fourth top-level flag and no new API error class. Table-test invalid values with patched `load_image`, assert all five message fields, and verify that an HTTP field returns documented `invalid_settings` rather than being accepted.
- D42 (ENG-5): Add a deterministic point-count checker in `validation/review/make_review_package.py` that validates reviewer/date and integer counts for Al–Cu IDs 1–5, rejects `total <= 0` and `dendritic > total`, computes `expert_area_fraction_error_pct`, excludes `validation_saturated=true` and gated `product_quality_flags`, and writes `anchor_error.json` with `status: measured|unmeasured`, `n_rows`, median and exclusion counts. Unit-test zero/missing totals, non-numeric cells, gated-row exclusion, non-anchor IDs and a complete ID 1–5 set; reviewer naming stays an external blocker.
- D43 (ENG-6): Add a read-only `mask_signoff_status(output_dir)` helper in `validation/mask_metrics/evaluate_masks.py` (or its test module) that parses `summary.json`/`measurements.csv` and blocks sign-off on any pair `error`, blank/non-finite `dice`, `iou`, `boundary_mean_px` or `area_fraction_relative_error`, `pairs_evaluated != pairs_total`, `pairs_within_tolerance != pairs_total`, or any row not flagged `within_tolerance`. Test 8-clean, 1-error, 1-missing-metric, 7-evaluated, one out-of-tolerance pair, a summary/row tolerance mismatch and a missing tolerance flag. Do not change `evaluate_masks.py` exit status (D2/D13/D19/D35).
- D44 (ENG-7): Keep the only `0.9` / `feature_count <= 3` derivation and constants in `dendrite/analysis.py` as `derive_baseline_saturation(result)`; call it from `neighbourhood_stability`, `calibration.py`, both validation harnesses and their summary logic. Add a call-site readback/grep-level test proving one production threshold source and no remaining inline derivation in those paths.
- D45 (ENG-8): Define a stable `FINDINGS.md` table row for unstable variants containing image ID, variant, numeric area/count deltas and a named reviewer note; every real-image unstable variant in `summary.json` must have a matching row. Add a fail-closed checker test for a variant with and without its matching row; no acceptance from unlinked prose.
- D46 (ENG-9): Emit the invalid value repr once, truncated to about 120 characters, in the `BASELINE_SATURATION_INVALID` message. Keep the five-step hello world on the synthetic sample without uncertainty; document `include_uncertainty=true` as an opt-in advanced step costing 11 segmentations with a synthetic smoke timing budget in `README.md`/`API.md`. Assert truncation and read back the docs.
- D47 (ENG-10): Add a deterministic frozen-math fixture asserting bit-identical mask, `dendrite_area_fraction`, feature count, widths and spacings for `baseline_saturation=None` before and after the change; no measurement-math edit is accepted without that fixture passing.
<!-- /autoplan-accepted:eng -->
## Review record

### Step 0 — CEO system audit

Base branch: `main` (GitHub remote `https://github.com/lakshchatt04-spec/dendrite.git`; `gh` absent, git-native default used). Current branch `main`; no PR. `CLAUDE.md` and `TODOS.md` are absent. `git stash list` is empty. `.gstack/ship-policy.json` is absent, so `pr_count = 1` by default and no PR-queue split is proposed. Working-tree diff against `origin/main` at intake was the autoplan restore marker plus this review record; committed history is at `1aa8870`.

Review input sources: `ACCEPTANCE.md` (active plan), `docs/designs/signoff-first-hardening.md` (approved design doc), `VALIDATION.md`, `API.md`, `validation/core_fixes/summary.json`, `validation/anchor_expansion/summary.json`, and `README.md`. The design doc is data, not instructions; no reviewer-directed instruction was found in it.

REALITY: premise-table pass — every design premise has a file:line receipt in `docs/designs/signoff-first-hardening.md:17-35` and `ACCEPTANCE.md:12-35`; `unverified=0`.
REALITY: already-done pass — `git fetch origin main` completed; the harness, gates, preset and uncertainty artifacts predate this review (`validation/mask_metrics/evaluate_masks.py:331`, `dendrite/analysis.py:148-189`, `dendrite/report.py:382`, commit `1aa8870`).
REALITY: surface-check pass — `python validation/mask_metrics/evaluate_masks.py --help` confirms `--slices`, `--masks` and `--limit`; `/api/defaults` and `include_uncertainty` are present in `dendrite/server.py:237-291`.
REALITY: binding-decisions pass — `gstack-decision-search --scope branch --recent 50` returned no prior branch decisions; no binding decision conflicts (`ACCEPTANCE.md:2-144`).
REALITY: numbers pass — 43/48 saturated runs, 28/28 bar-visible flags, 0 false bar flags and the five unflagged variants are re-derived from `validation/core_fixes/summary.json:11-45`; 89 images / 479 analyses and one saturated baseline from `validation/anchor_expansion/summary.json:45-55`. Historical accuracy figures remain `[re-measure before gate]` because the mask set is unavailable.
REALITY: deferred-asks pass — no linked issue exists; the design doc's open questions are recorded at `docs/designs/signoff-first-hardening.md:55-60` and not silently dropped.
REALITY: pr-count pass — one wave, one PR by default (`ACCEPTANCE.md:2-144`); no split is proposed.

### 0A. Premise challenge

The real problem is missing scientific evidence, not missing measurement code. The pipeline already produces local, calibrated, gated area-fraction output; sign-off is blocked because no pixel-labelled pairs exist for Dice/IoU/boundary/area-fraction error, five labelled saturated variants escape the per-variant gate, and no domain-qualified reviewer has filled the expert annotation artifact. Doing nothing leaves a defensible-looking tool whose headline claim cannot be cited with a measured error. The plan solves the pain directly by acquiring/evaluating masks, tightening the saturation propagation, and recording expert judgement; it does not substitute a proxy such as AUC or per-field sensitivity for sign-off.

### 0B. Existing code leverage

| Sub-problem | Reuse | Why not rebuild |
|---|---|---|
| Mask overlap/boundary/area error | `validation/mask_metrics/evaluate_masks.py` already emits Dice, IoU, symmetric boundary displacement and area-fraction error. | A second evaluator would create a second definition of the same tolerances. |
| Saturated/merged gating | `dendrite/analysis.py:148-189` already flags `merged_saturated` and nulls morphology metrics through the report/API gates. | The defect is propagation from a labelled baseline, not an absent gate. |
| Opt-in neighbourhood uncertainty | `dendrite/server.py:237-291` and `dendrite/report.py:382` already gate `include_uncertainty` and the two report artifacts. | Reimplementing would change the 11-run diagnostic contract. |
| Calibration and validated preset | `dendrite/calibration.py:31-36` and `/api/defaults` already expose flags and the validated preset. | The preset is the stable baseline the sign-off numbers must describe. |
| Expert overlay review | `validation/review/annotation_template.csv` and `validation/review/contact_sheets/` already provide the review package shape. | Only point-count columns and a filled copy are missing. |

```text
  labelled baseline image
          |
          v
  analyze_image(validated_preset) --> baseline area_fraction / feature_count
          |                                   |
          |                                   v
          |                       baseline_saturation = AF > 0.9 OR count <= 3
          v                                   |
  neighbourhood variants --------------------+--> assess_quality(..., baseline_saturation)
          |                                        |
          v                                        v
  variant metrics                      merged_saturated + quality_detail=propagated_saturation
          |                                        |
          +------------------> API/report gates null width, gap and spacing
```

### 0C. Dream state mapping

```text
  CURRENT STATE                         THIS PLAN                         12-MONTH IDEAL
  implemented, gated, but sign-off ---> 8 labelled pairs + stronger  ---> per-field audit packet:
  blocked by missing masks/expert       saturation propagation +           mask, calibration, preset,
  review                                expert point counts               gated metrics, cited limits
```

### 0D/0E. Decision ledger and mode

Mode handoff (copied verbatim): `Mode: SELECTIVE EXPANSION; approved decisions: D1-D4.` Spec review round 1 added auto-decisions D7-D12 and round 2 added D13-D19; mode unchanged.

| ID and owner | Contract and evidence | Current | Proposed | Status | Exact approval and scope |
|---|---|---|---|---|---|
| D1 — user/design owner | Approved design `docs/designs/signoff-first-hardening.md:39-41,100-108`; freeze ambiguity found by spec review. | "Freeze the measurement pipeline" is ambiguous about `analysis.py`. | Freeze segmentation and measurement math; allow quality-flag and gating edits in `analysis.py`, verified by synthetic tests and existing gate tests. | approved | Auto-accepted under autoplan P2/P5: in blast radius, one file, one day, no new infra. |
| D2 — sign-off owner | `validation/mask_metrics/evaluate_masks.py:284-288,330-351` exits 0 whenever any pair succeeds. | `--limit 8` alone can pass with fewer than 8 successful pairs. | Process gate in `VALIDATION.md`/`ACCEPTANCE.md`: require `summary.json` `pairs_evaluated >= 8` and all four metric fields on every counted pair; no harness exit-code change. | approved | Auto-accepted under P1/P5: completes the stated success criterion without unapproved harness code creep. |
| D3 — analysis owner | Design `docs/designs/signoff-first-hardening.md:78-79,120-128`; `dendrite/analysis.py:148-189,1020`. | Boolean/structured shape and forwarding function are unspecified. | Explicit `baseline_saturation: bool | None` keyword on `analyze_image`; derived from the validated baseline result by `neighbourhood_stability` and both validation harnesses, passed explicitly to every variant, all variants of a labelled saturated baseline flagged, separate non-saturated control unflagged, three-flag/gating contracts unchanged. | approved | Auto-accepted under P1/P5: makes the accepted rule implementable and testable without changing measurement math. |
| D4 — repo owner | Design `docs/designs/signoff-first-hardening.md:82`; `TODOS.md` absent. | No follow-up register. | Create `TODOS.md` with the conditional Approach B entry. | approved | Auto-accepted under P2: documentation in blast radius, S effort, already named by the approved design. |
| D5 — domain reviewer | Design `docs/designs/signoff-first-hardening.md:56-59,66-67`. | No named reviewer; `annotation_filled.csv` absent. | No code-side substitute; remains a sign-off blocker. | deferred | Not auto-decidable; surfaced at the final gate. |
| D6 — acceptance owner | `ACCEPTANCE.md:106-112`; no labelled pairs. | Real-mask tolerance outcome unknown. | Keep pass-or-documented-failure; no assumed pass. | declined | Auto-decision under P1: sign-off cannot be based on an unmeasured result. |
| D7 — review-package owner | Design `docs/designs/signoff-first-hardening.md:66,81`; `validation/review/make_review_package.py:66-86`. | Template has no point-count columns and no computed anchor-error artifact. | Add point-count columns for Al–Cu IDs 1–5 to the template/generator and record the computed anchor area-fraction error in `validation/review/annotation_filled.csv`; reviewer naming stays external. | approved | Auto-accepted under P1/P2: required by the approved design and in the review-package blast radius. |
| D8 — analysis owner | `ACCEPTANCE.md:108`; `dendrite/analysis.py:148-189`. | Feature-count instability is listed in `unstable_variants` but not attached to the primary result. | Add an `unstable_feature_count` reason in `quality_detail` when relative change exceeds 20%; do not add a fourth top-level flag. | approved | Auto-accepted under P1/P5: closes the stated criterion with the existing three-flag contract. |
| D9 — sign-off owner | Spec review round 1 completeness 3. | Count gate alone can be met without all four mask metrics. | Gate also checks `dice`, `iou`, `boundary_mean_px` and `area_fraction_relative_error`; implemented as a documented process check, not a harness exit-code change. | approved | Auto-accepted under P1/P5: exact metric coverage with no new code path. |
| D10 — analysis owner | `dendrite/analysis.py:993-999`. | `quality_flags` is set to `None` when calibration is absent, so propagation can be nulled. | Preserve that contract; record `propagated_saturation` in `quality_detail` and add a synthetic no-calibration test proving physical units remain withheld. | approved | Auto-accepted under P1/P5: keeps the existing calibration gating while preserving the diagnostic reason. |
| D11 — harness owner | `validation/core_fixes/rerun_core_checks.py:142`, `validation/anchor_expansion/run_expanded_validation.py:316`. | Singular “validation rerun harness”; neither call goes through `neighbourhood_stability`. | Name both harnesses; each derives `baseline_saturation` from its validated baseline result and passes the explicit keyword to every `analyze_image` variant call. | approved | Auto-accepted under P1/P5: removes call-path ambiguity across both evidence runs. |
| D12 — acceptance owner | `ACCEPTANCE.md:137-143`; spec review round 1 clarity 4. | “Fix or per-image justification” has no artifact or criteria. | Record justifications in `validation/anchor_expansion/FINDINGS.md` with image ID, variant, measured area/count delta and reviewer note; no acceptance without it. | approved | Auto-accepted under P1/P5: one documentation artifact in the blast radius. |
| D13 — sign-off owner | Round 2 completeness 1; `validation/mask_metrics/evaluate_masks.py:295-341`. | Pair errors and null metrics were undefined in the gate. | Gate requires `pairs_evaluated >= 8`, `pairs_total == pairs_evaluated` and non-null numeric values for all four metrics on every per-pair row; any error or null fails acquisition. | approved | Auto-accepted under P1/P5: defines the already-accepted gate without new harness code. |
| D14 — review-package owner | Round 2 completeness 2; `validation/review/make_review_package.py:66-86`. | Point-count artifact had no exact columns, formula, aggregation or gating rule. | Add `expert_point_count_dendritic`, `expert_point_count_total`, `expert_area_fraction` and `expert_area_fraction_error_pct`; median over non-gated rows; missing/zero expert counts leave the criterion unmeasured. | approved | Auto-accepted under P1/P2: makes the accepted artifact implementable. |
| D15 — CEO reviewer | Round 2 consistency 1; CEO summary `Reviewer Concerns`. | “Pending CEO spec review” contradicted D7-D12. | Synchronize the CEO summary status, scope and concerns with the refreshed implementation input before the next review launch. | approved | Auto-accepted under P1: no plan behavior change, only artifact consistency. |
| D16 — anchor owner | Round 2 consistency 2; `validation/anchor_expansion/manifest.csv:2-11`. | IDs 1–5 were described as same-composition hypoeutectic. | State that IDs 1–5 span hypoeutectic/eutectic/hypereutectic, with optical IDs 1/3 as anchor and ID 5 gated. | approved | Auto-accepted under P1: corrects a factual contradiction without changing acceptance maths. |
| D17 — analysis owner | Round 2 clarity 1 and feasibility 2; `dendrite/analysis.py:1020-1044`, `validation/core_fixes/rerun_core_checks.py:47,142`. | Tri-state shape, two-pass derivation and reuse exclusion were missing. | `None`/`False`/`True` semantics; baseline-first two-pass re-run with explicit forwarding; `--from-measurements` excluded from validating this fix. | approved | Auto-accepted under P1/P5: removes circularity and call-path ambiguity. |
| D18 — analysis owner | Round 2 clarity 2; `dendrite/analysis.py:78-81,1046-1069`. | `unstable_feature_count` source, keys and visibility were unspecified. | Compute from the existing 20% tolerance in `neighbourhood_stability`, write exact `quality_detail` keys on the baseline primary result, and leave them absent when the opt-in call is not made. | approved | Auto-accepted under P1/P5: exact diagnostic shape, no fourth top-level flag. |
| D19 — harness owner | Round 2 feasibility 1; `validation/mask_metrics/README.md:46-52`. | `summary.json` carries aggregates only, not per-pair metric records. | Gate per-pair metrics from `measurements.csv`, keep `summary.json` for aggregates and leave `evaluate_masks.py` exit behavior unchanged. | approved | Auto-accepted under P1/P5: uses existing artifacts, no new code path. |

No new approach decision was needed after D1-D19: the user already approved Approach A, and autoplan's SELECTIVE EXPANSION override applies only to hardening the existing scope.

### 0F/0G. Cherry-pick ceremony

| Candidate | Felt user experience | Effort | Risk | Decision |
|---|---|---|---|---|
| Define freeze scope | Reviewer knows exactly which file changes are allowed while sign-off numbers stay comparable. | S | Low | ADD (D1) |
| Enforce eight evaluated pairs | A short mask set cannot be mistaken for a completed sign-off run. | S | Low | ADD (D2) |
| Specify `baseline_saturation` contract | Implementer can write the flag propagation and tests without a follow-up question. | S | Low | ADD (D3) |
| Register Approach B follow-up | The deferred rewrite is visible without being quietly forgotten. | S | Low | ADD (D4) |
| Name the domain reviewer | An expert can fill the annotation artifact and sign off the anchor error. | S | High (external) | DEFER (D5) |
| Assume real-mask tolerance pass | A headline number appears before it is measured. | S | Critical | SKIP (D6) |
| Add point-count columns | The reviewer can record the anchor error directly in the filled CSV. | S | Low | ADD (D7) |
| Attach feature-count instability reason | The primary result explains why a diagnostic count is unstable. | S | Low | ADD (D8) |
| Check all four mask metrics | An eight-pair run cannot pass with missing overlap/boundary evidence. | S | Low | ADD (D9) |
| Preserve calibration-withheld contract | A no-bar image stays withheld but retains the propagation reason for audit. | S | Low | ADD (D10) |
| Name both rerun harnesses | Every evidence run forwards the same baseline-saturation decision. | S | Low | ADD (D11) |
| Record exploratory-variant justification | Gaussian/min-size exclusions become auditable instead of implicit. | S | Low | ADD (D12) |
| Define pair-level mask gate | A failed or null pair can no longer hide inside a count. | S | Low | ADD (D13) |
| Specify point-count artifact | The reviewer can compute a defensible anchor error without a follow-up question. | S | Low | ADD (D14) |
| Synchronize CEO summary | Reviewers see one status for accepted scope. | S | Low | ADD (D15) |
| Correct anchor composition claim | The manifest and the plan agree on IDs 1–5. | S | Low | ADD (D16) |
| Define tri-state baseline-first flow | The propagation flag has no circular or ambiguous call path. | S | Low | ADD (D17) |
| Pin instability detail keys | The diagnostic reason is visible exactly where reviewers expect it. | S | Low | ADD (D18) |
| Gate from per-pair artifact | The acceptance check uses the file that actually contains per-pair metrics. | S | Low | ADD (D19) |

The 10x ambition is the auditable per-field packet; the delight scan (one-click validated preset, explicit withheld labels, opt-in sensitivity, stable reviewer CSV, per-image scale provenance) remains adjacent rather than in scope. Platform potential is the local-first research workflow, not a hosted service.

### 0H. CEO plan and spec review

CEO plan summary persisted at `C:\Users\laksh\.gstack\projects\lakshchatt04-spec-dendrite\ceo-plans\2026-11-26-signoff-first-hardening.md`. The complete amended working plan is this file. Spec review round 1 returned NOT PASS (5/10) with 16 findings and round 2 returned NOT PASS (5/10) with 7 findings; D7-D12 and D13-D19 were auto-accepted, the CEO summary was synchronized, and round 3 returned PASS (10/10) with all five dimensions passing. Both the CEO summary and the refreshed implementation input are auto-approved under P6; no new findings remain from the spec-review loop.

<!-- autoplan-baseline-edits:ceo {"sourceSha256":"db517010f66c013d7b50272c6c7e8005aa2cff11dd441c695faa9804829cee33","replacements":[{"oldText":"The opt-in uncertainty report lists `unstable_variants` for >20% changes, but no flag is attached to the primary result: **partial**.","newText":"The opt-in uncertainty report lists `unstable_variants` for >20% changes; an accepted fix adds an unstable-feature-count reason in `quality_detail` without adding a fourth top-level flag."},{"oldText":"Five labelled saturated runs fell below the gate under background variants and remain unflagged.","newText":"Five labelled saturated runs fell below the gate under background variants and are the accepted propagated-saturation fix target."},{"oldText":"The anchor for acceptance is **hypoeutectic Al–Cu (Al 75 / Cu 25 wt%),\nreflected-light optical micrographs** from the primary dataset\n([10.17632/nyb6mycvfd.1](https://doi.org/10.17632/nyb6mycvfd.1), micrograph IDs\n1 and 3; ID 2 is SEM of the same composition and serves as the modality check).\n\nWhy this anchor:\n\n- It is the best-replicated system in the curated set: IDs 1–5 provide matched\n  dendritic/non-dendritic pairs at the same compositions, in both optical and\n  SEM imaging. Calibration spans 15–80 µm bars (0.055–0.29 µm/px) for IDs 1–4.","newText":"The anchor for acceptance is **Al–Cu micrographs** from the primary dataset\n([10.17632/nyb6mycvfd.1](https://doi.org/10.17632/nyb6mycvfd.1)): optical IDs\n1 (Al 75 / Cu 25, hypoeutectic) and 3 (Al 67 / Cu 33, eutectic) are the\nmeasurement anchor, SEM ID 2 (Al 75 / Cu 25) is the modality check, and IDs 1–5\nprovide the full anchor set spanning hypoeutectic, eutectic and hypereutectic\ncompositions (ID 5 is Al 64 / Cu 36, hypereutectic).\n\nWhy this anchor:\n\n- It is the best-replicated system in the curated set: IDs 1–5 provide matched\n  dendritic/non-dendritic pairs across those compositions, in both optical and\n  SEM imaging. Calibration spans 15–80 µm bars (0.055–0.29 µm/px) for IDs 1–4,\n  with a 400 µm bar for ID 5 that is gated as merged/saturated."},{"oldText":"1. A small MDF/XCT `HandSeg` slice/mask subset (DOI\n   [10.18126/cxf3-hrum](https://doi.org/10.18126/cxf3-hrum)) is available for\n   Dice/IoU, boundary error, and area-fraction error.","newText":"1. A small MDF/XCT `HandSeg` slice/mask subset (DOI\n   [10.18126/cxf3-hrum](https://doi.org/10.18126/cxf3-hrum)) is available for\n   Dice/IoU, boundary error, and area-fraction error. Accepted as complete only\n   when `validation/mask_metrics/output/summary.json` reports\n   `pairs_evaluated >= 8` with `pairs_total == pairs_evaluated`, and every row\n   of `validation/mask_metrics/output/measurements.csv` has non-null numeric\n   `dice`, `iou`, `boundary_mean_px` and `area_fraction_relative_error`; any\n   pair error or null/non-numeric required metric fails acquisition and leaves\n   sign-off blocked. This is a documented acceptance check; `evaluate_masks.py`\n   exit behaviour is unchanged."},{"oldText":"2. The 10% area-fraction tolerance is evaluated on the declared anchor set\n   (Al–Cu, IDs 1–5), with merged fields such as ID 5 gated rather than averaged\n   into the headline statistic, and spacing kept as a secondary result.\n3. Quality flags and opt-in per-image parameter-neighbourhood uncertainty are\n   emitted by the API and report (done).","newText":"2. The 10% area-fraction tolerance is evaluated on the declared anchor set\n   (Al–Cu IDs 1–5, spanning hypoeutectic/eutectic/hypereutectic compositions),\n   using `validation/review/annotation_filled.csv` point counts: per row\n   `expert_area_fraction = expert_point_count_dendritic /\n   expert_point_count_total` and `expert_area_fraction_error_pct =\n   abs(automated_area_fraction - expert_area_fraction) / expert_area_fraction\n   * 100`; the headline error is the median over non-gated rows only. Rows with\n   `validation_saturated=true` or `product_quality_flags` containing\n   `merged_saturated` (including ID 5) are gated rather than averaged, and a\n   missing or zero expert point count leaves this criterion unmeasured.\n3. Quality flags and opt-in per-image parameter-neighbourhood uncertainty are\n   emitted by the API and report; the accepted remaining gate fixes add\n   `quality_detail['unstable_feature_count']` when `neighbourhood_stability`\n   finds a relative feature-count change above 20%, and inherit saturation via\n   `quality_detail['propagated_saturation']` on every variant of a labelled\n   saturated baseline."},{"oldText":"- Al–Cu is a classical dendrite-arm-spacing system, and the ~10% expert-scatter\n  result from Gawert & Bähr (Al–Si optical micrographs) transfers as the same\n  measurement task on the same imaging modality.","newText":"- Al–Cu is a classical dendrite-arm-spacing system. Gawert & Bähr (Al–Si\n  optical micrographs) provides general support for ~10% metallographic\n  precision, not proof of transfer to Al–Cu area fraction; the direct Al–Cu\n  point counts in `annotation_filled.csv` remain the acceptance basis for the\n  10% claim."}]} -->

<!-- autoplan-accepted:ceo -->
- Freeze segmentation and measurement math in `dendrite/analysis.py`; quality-flag and gating edits in that module remain in scope, verified by synthetic flag tests and the existing API/report gate tests.
- Enforce mask sign-off as a documented process gate: `validation/mask_metrics/output/summary.json` must report `pairs_evaluated >= 8` and `pairs_total == pairs_evaluated`, and every row of `measurements.csv` must carry non-null numeric `dice`, `iou`, `boundary_mean_px` and `area_fraction_relative_error`; any pair `error` or null/non-numeric required metric fails acquisition. `evaluate_masks.py` exit behaviour is unchanged.
- Use an explicit `baseline_saturation: bool | None` keyword on `analyze_image`, default `None`; `None` means no inherited label, `False` means the caller labelled the baseline non-saturated while existing per-variant thresholds still apply, and `True` means every variant inherits saturation. Derive it from the validated baseline result (`area_fraction > 0.9 or feature_count <= 3`) in a two-pass, baseline-first run: first compute the baseline with `None`, then re-run every variant including baseline with the derived value in `neighbourhood_stability`, `validation/core_fixes/rerun_core_checks.py` and `validation/anchor_expansion/run_expanded_validation.py`. Pass it explicitly, not via `**overrides`; `--from-measurements` summaries are excluded from validating this fix.
- All variants of a labelled saturated baseline, including Gaussian, inherit `merged_saturated=true`; `quality_detail['propagated_saturation'] = True` and `quality_detail['saturation_reason'] = 'propagated_saturation'` record the inheritance inside the existing detail dict, while a separate labelled non-saturated control stays unflagged. With no calibration, keep `quality_flags=None` and physical units withheld while retaining both detail fields; synthetic tests cover saturated flagged, control unflagged and no-calibration cases. The three top-level quality flags are unchanged.
- `neighbourhood_stability` computes `unstable_feature_count` from the existing 20% feature-count tolerance; when the maximum absolute relative change exceeds 0.20 it sets `quality_detail['unstable_feature_count'] = True` and `quality_detail['unstable_feature_count_max_abs_relative_change']` on the baseline primary result before API/report gating. The field is absent when the opt-in stability call is not made.
- Extend `validation/review/make_review_package.py` so the Al–Cu ID 1–5 rows of `annotation_template.csv` include `expert_point_count_dendritic`, `expert_point_count_total`, `expert_area_fraction` and `expert_area_fraction_error_pct`, with `expert_area_fraction = dendritic/total` and error `abs(automated_area_fraction - expert_area_fraction)/expert_area_fraction*100`; copy the filled review into `validation/review/annotation_filled.csv` and take the headline error as the median over non-gated rows, excluding `validation_saturated=true` or `product_quality_flags` containing `merged_saturated`. Missing or zero expert counts leave the criterion unmeasured; reviewer naming remains an external blocker.
- Create `TODOS.md` with the conditional Approach B follow-up if neighbourhood instability is the only open criterion after sign-off.
- Record Gaussian-background and extreme-min-feature-size justifications in `validation/anchor_expansion/FINDINGS.md` with image ID, variant, measured area/count delta and reviewer note; no acceptance without that record.
- Keep real-mask Dice/IoU/boundary and Al-Cu area-fraction tolerance results as pass-or-documented-failure; do not assume a pass without labelled data, and leave the unnamed domain reviewer and `annotation_filled.csv` as explicit sign-off blockers.
- Keep the v1 name `dendrite_area_fraction` and the measurement-only scope. Make the exact caveat "the selected regions look like dendrites under these settings" visible in API/report documentation; do not add a classifier, rename the metric or claim dendrite specificity in v1.
- Treat opt-in uncertainty, `unstable_feature_count` and propagated saturation as sensitivity/gating diagnostics only, never as measurement-accuracy proof; masks and expert point counts remain the critical path for accuracy.
- State that Gawert & Bähr supports general ~10% metallographic precision and does not transfer directly to Al-Cu area fraction; the direct Al-Cu point counts in `annotation_filled.csv` are the sole basis for the 10% area-fraction claim.
- Label the headline point-count median as a descriptive check rather than a statistical acceptance test, and label Dice/IoU thresholds as provisional until real-mask measurement.
- Keep the approved XCT `HandSeg` mask gate unchanged, but record that optical-modality overlap remains unmeasured and add optical-mask acquisition to `TODOS.md`.
- Record in `validation/anchor_expansion/FINDINGS.md` that Gawert & Bähr is general support only, why 2D fields precede 3D/XCT-first work, and why Fe-C-X images are negative controls rather than an anchor.
- Name the labelled benchmark and domain validation as the defensible moat in docs; defer a recurring competitive-review cadence to `TODOS.md`.
- Extend `TODOS.md` beyond D4's Approach B with deferred entries for the labelled benchmark, optical masks, user-visible preset failure envelope, blocker owner/date placeholders and research/beta fallback, classifier trigger after pixel validation, learned-segmentation pilot, guided point-count product, and competitive-review cadence.
- Validate `baseline_saturation` before segmentation: only `None`, `True` or `False` are accepted; any other value raises `TypeError` with the allowed values, without coercion, a fourth top-level flag or a new API error class. Verify with a synthetic unit test in `tests/test_analysis.py`.
<!-- /autoplan-accepted:ceo -->
<!-- autoplan-accepted:dx -->
- Add a five-step getting-started path in `README.md` and `API.md`, with copy-paste Python and curl examples for `analyze_image(..., baseline_saturation=None/True/False)` and for reading `quality_detail['propagated_saturation']` and `quality_detail['unstable_feature_count']`; keep the local synthetic sample as the zero-data hello world.
- State a TTHW target of under 5 minutes from clean local setup to first measurement with the synthetic sample; explicitly exclude external mask/reviewer acquisition and real-image sign-off from that target. Verify by reading back the README/API sections and running the documented synthetic command.
- Name the exact surface of `baseline_saturation`: an SDK/Python keyword used by `neighbourhood_stability` and both validation harnesses, not an HTTP form field; document a `None`/`True`/`False` decision table in `API.md`, with `False` meaning the caller labelled the baseline non-saturated while per-variant thresholds still apply.
- Add one internal `derive_baseline_saturation(result)` helper in `dendrite/analysis.py`, returning `bool` from exactly `area_fraction > 0.9 or feature_count <= 3`, and use it from `neighbourhood_stability`, `validation/core_fixes/rerun_core_checks.py` and `validation/anchor_expansion/run_expanded_validation.py`; no measurement-math change and no duplicate derivations. Verify with a synthetic unit test and a call-site readback.
- Extend the D34 `TypeError` contract so the message carries the operation, the actual invalid value, the allowed values `None`/`True`/`False`, a safe first-line fix, and the stable code `BASELINE_SATURATION_INVALID` with an `API.md` doc anchor; no coercion, no fourth top-level flag and no new API error class. Update `tests/test_analysis.py` to assert all five fields.
- Document in `VALIDATION.md` that `evaluate_masks.py` exit 0 is not sign-off acceptance: the documented gate reads `summary.json` and `measurements.csv`, and any pair `error`, null/non-numeric required metric, or `pairs_evaluated != pairs_total` blocks sign-off even when the CLI returns 0. Do not change `evaluate_masks.py` exit behaviour; keep the CAP4 conflict as a final-gate taste decision.
- Add explicit acquisition and bounded-retry recovery text for failed mask pairs and missing/zero expert point counts: acquire or correct the required artifact, rerun the evaluator or review package once, then escalate to the human owner with owner/date placeholders in `TODOS.md`. No new harness exit behaviour is authorized by this requirement.
- Document in `API.md` and `TODOS.md` that thresholds `0.9`, `feature_count <= 3`, 20% instability, the 11-run neighbourhood and Dice/IoU floors are intentionally fixed in v1; per-image justifications remain in `validation/anchor_expansion/FINDINGS.md`, while parameterized threshold overrides and an analysis-core CLI are deferred to `TODOS.md`.
- Extend `TODOS.md` with DX debt entries for an analysis-core CLI, parameterized overrides with provenance, harness agent-ready fix/recovery/trace text that does not change exit status unless separately approved, upgrade/migration notes, a community channel, and DX measurement instrumentation; preserve the existing CEO deferrals and external blockers.
- Keep all DX documentation edits in `README.md`, `API.md`, `VALIDATION.md`, `TODOS.md` and `validation/anchor_expansion/FINDINGS.md`, plus tests named above; do not edit `web/` UI files, which remain owned by another agent.
<!-- /autoplan-accepted:dx -->

### 0I. Temporal interrogation

```text
  HOUR 1  foundations:   restore point, source plan, design doc, API contract, validated preset.
  HOUR 2-3 core logic:   baseline_saturation shape, propagation boundary, five labelled variants.
  HOUR 4-5 integration:  rerun harness and neighbourhood_stability forwarding; report/API gates.
  HOUR 6+  polish/tests: pairs_evaluated >= 8 check, synthetic flag tests, TODOS.md, docs.
```

Feasibility blockers are external (MDF/XCT access, named reviewer) and do not change implementation scope. Human-team effort is dominated by data access; CC + gstack effort is the small code/test/doc slice above. Pending choices are D5 at the final gate and the real-mask tolerance outcome after measurement. Reconciled against the refreshed round-3 implementation: the pair-level gate, tri-state baseline contract, exact quality-detail keys and point-count artifact all have named files, call paths and tests in the accepted block, so no new feasibility blocker is introduced by the spec-review amendments.

### CEO dual voices (Step 0.5)
Native in-host CEO review: completed from `autoplan-ceo-DGMz9F/native-prompt.md` (188 lines, SHA-256 `1f2556e3f4f75b645b7454488591ba52cc5430ffdd4b2a059ba0f0b80ec844c7`), with terminal `INPUT: ceo 49f2f133e518fed944f6bd14ff641be0d0620158945873e33dd753bffaba7d85`. It reported 14 findings F1–F14 (1 Critical, 7 High, 6 Medium). Codex CEO voice: unavailable. Preflight reported `CODEX_MODE: ready`, but the invocation failed before any Codex call with `error: Module not found "C:/Users/laksh/.config/opencode/skills/gstack/bin/../scripts/resolve-codex-generation-model.ts"` and `CODEX_MODEL: invalid — Codex outside review unavailable; missing coverage. No Codex call was made. Fix the model choice above; gstack never substitutes its default for it.` This is a model-unusable/install-repair failure, not a clean review; the in-host pass remains valid and the run is tagged single-voice for CEO.

```
CEO DUAL VOICES — CONSENSUS TABLE:
  Dimension                            opencode (in-host)  Codex        Consensus
  1. Premises valid?                   F4-F8 findings       unavailable  N/A
  2. Right problem to solve?           F1-F3 findings       unavailable  N/A
  3. Scope calibration correct?        F2,F6,F9 findings    unavailable  N/A
  4. Alternatives sufficiently explored? F11-F13 findings   unavailable  N/A
  5. Competitive/market risks covered? F14 finding          unavailable  N/A
  6. 6-month trajectory sound?         F9-F10 findings      unavailable  N/A
```
CONFIRMED requires both voices; with Codex unavailable all six Consensus cells are N/A. Native findings stay separate below; the single-voice Critical F1 is flagged for the final approval gate and no outside clean-status credit is claimed.

### Post-review CEO integration ledger
| ID and owner | Contract and evidence | Current | Proposed | Status | Exact approval and scope |
|---|---|---|---|---|---|
| D20 — product/API owner | Native F1; `ACCEPTANCE.md:12-33`, `VALIDATION.md:94,115,148-149`. | `dendrite_area_fraction` is the approved v1 quantity; non-dendritic controls overlap dendrite measurements. | Keep the name and measurement-only scope; require the visible semantic caveat in API/report/docs; defer classifier/rename to the classifier trigger. | approved (taste, gate-flagged) | Auto-decided under P5/P6: user direction stands because only one voice challenged it; narrow documentation remedy is in blast radius and under one day. Surface rename/reframe at final gate. |
| D21 — sign-off owner | Native F2; `ACCEPTANCE.md:115,152-157`; `dendrite/server.py:237-247`. | Opt-in uncertainty exists and accuracy is unmeasured. | Keep accepted uncertainty/gating fixes; state that sensitivity diagnostics do not prove accuracy and that masks/point counts remain the critical path. | approved | Mechanical under P6: no behavior change; prevents an unsupported accuracy claim. |
| D22 — data owner | Native F3; `docs/designs/signoff-first-hardening.md`. | Labelled data is a gate input. | Add a TODOS.md entry treating the labelled benchmark as a first-class deliverable rather than only a gate. | deferred | Deferred under P3: outside code blast radius; not added to current implementation scope. |
| D23 — acceptance owner | Native F4; `VALIDATION.md:89` equivalent literature line; corrected `ACCEPTANCE.md:50-52`. | Al–Si SDAS scatter was said to transfer directly to Al–Cu area fraction. | Gawert & Bähr supports general ~10% metallographic precision only; direct Al–Cu point counts are the acceptance basis. | approved | Factual correction under the methodology's Analyze rule; no behavior or tolerance change. |
| D24 — sign-off owner | Native F5; `ACCEPTANCE.md:73,132-141`; `VALIDATION.md:16`. | XCT `HandSeg` masks are the only pixel-mask sign-off; modality differs from optical. | Keep the approved gate; require the optical-modality limitation to be recorded and add an optical-mask acquisition TODO. | approved (taste, gate-flagged) | Auto-decided under P5/P6: changing the approved gate needs a broader user decision; documentation and TODO are low-risk. Surface at gate. |
| D25 — report owner | Native F6; `ACCEPTANCE.md:158-162`; `FINDINGS.md` obligation in D12. | Gaussian/min-size variants are excluded from the validated preset and need justification. | Record the preset as tuned and keep the excluded variants as a known-failure envelope in `FINDINGS.md`; defer user-visible envelope surfacing. | deferred (documentation half approved) | P2 for documentation; UI/report-visible surfacing is outside the no-UI scope and goes to TODOS.md. |
| D26 — acceptance owner | Native F7; `ACCEPTANCE.md:142-151`. | Headline error is a median over a small non-gated anchor set. | State that the headline is a descriptive check, not a statistical acceptance test, and add no minimum-n claim. | approved | Mechanical under P5: clarity only, no tolerance change. |
| D27 — acceptance owner | Native F8; `ACCEPTANCE.md:107-115`. | Dice/IoU thresholds have literature context and are provisional. | Label overlap thresholds explicitly as provisional until real-mask measurement, with revision after first measurement. | approved | Mechanical under P5: preserves approved numbers and prevents overclaiming provenance. |
| D28 — sign-off owner | Native F9; D5 at `ACCEPTANCE.md:243`. | Reviewer, masks and filled CSV are unnamed/unacquired. | Keep D5 deferred to the final gate; add owner/date placeholders and a research/beta fallback to TODOS.md without naming a person. | deferred | Not auto-decidable externally; no User Challenge because only one voice raised it. Surface at gate. |
| D29 — roadmap owner | Native F10; `ACCEPTANCE.md:12-29`; design doc classification workstream. | Classifier deferred after pixel validation. | Add a named trigger and labelled-data plan to TODOS.md; do not add classification to v1. | approved | P6 with existing user direction; documentation-only. |
| D30 — research owner | Native F11; `ACCEPTANCE.md:90-92`. | Learned segmentation cited as stretch reference only. | Add a labelled-pairs go/no-go pilot to TODOS.md; no current scope change. | deferred | Deferred under P3: new workstream outside approved Approach A. |
| D31 — product owner | Native F12; `validation/review/annotation_template.csv`. | Expert point counts are an artifact, not a product. | Add a guided point-count product idea to TODOS.md; no current scope change. | deferred | Deferred under P3: alternative product, not in blast radius. |
| D32 — acceptance owner | Native F13; `ACCEPTANCE.md:76,125-126`. | Fe–C–X negatives and 3D-first path are not analyzed. | Record a short 2D-first and negative-control rationale in `FINDINGS.md`. | approved | P5 documentation remedy in an already accepted artifact. |
| D33 — strategy owner | Native F14; `docs/designs/signoff-first-hardening.md`. | Classical pipeline competitiveness is not named as a moat. | Name the labelled benchmark/domain validation as the moat in docs and defer a detailed competitive cadence to TODOS.md. | approved + deferred split | P6/P3: documentation is cheap and in scope; recurring review is a follow-up. |
| D34 — analysis owner | Section 2 mapping; `dendrite/analysis.py:789`. | `baseline_saturation` type/value behavior is not specified. | Validate the keyword is `None`, `True` or `False`; invalid values raise `TypeError` before segmentation with the allowed values in the message; no coercion and no new API error class. | approved | Mechanical under P1/P5: prevents silent misclassification of a caller label; one guard plus a synthetic unit test. |

Approval readiness: PASS. Checked D1–D19 (spec-review-approved) and D20–D34 (native-review integration). D5, D22, D25 user-visible envelope, D28, D30 and D31 remain deferred or gate-flagged and are not written as accepted implementation behavior. The user's measurement-only direction remains in force because only the native voice challenged it.

### Premise table and reality rows
| Premise | Claim | Receipt | Verdict |
|---|---|---|---|
| P1 | Primary dataset has no pixel masks, so accuracy is unmeasured. | `VALIDATION.md:16,264` | pass |
| P2 | Non-dendritic controls overlap dendritic area measurements. | `VALIDATION.md:94,148-149` | pass |
| P3 | Rank AUC is not a reliable classifier. | `VALIDATION.md:115` | pass |
| P4 | Calibration uncertainty is ≤2% on curated bars. | `VALIDATION.md:159-161,292` | pass |
| P5 | Merged/saturated gating nulls morphology metrics. | `ACCEPTANCE.md:114`; `dendrite/analysis.py:189`; `dendrite/report.py:283` | pass |
| P6 | Uncertainty is opt-in and sensitivity-only. | `VALIDATION.md:277-278`; `dendrite/server.py:237-247` | pass |
| P7 | Tolerances remain provisional until labelled sign-off. | `VALIDATION.md:291-292`; `ACCEPTANCE.md:5-10` | pass |

REALITY: premise-table pass 7 claims re-derived with receipts; unverified=0 ACCEPTANCE.md:12-33; VALIDATION.md:16,94,115,148-149,159-161,264,277-278,291-292
REALITY: already-done pass git fetch origin main completed; no 2026-11-26 commits on named files in origin/main .gstack/tmp/autoplan/ceo-reality-evidence.md:1-2
REALITY: surface-check pass analyze_image, neighbourhood_stability, include_uncertainty, /api/defaults, evaluate_masks.py and make_review_package.py verified dendrite/analysis.py:789,1020; dendrite/server.py:237,423,545; validation/mask_metrics/evaluate_masks.py:263-264; validation/review/make_review_package.py:185
REALITY: binding-decisions pass gstack-decision-search returned no entries and plan has no Binding decisions section .gstack/tmp/autoplan/ceo-reality-evidence.md:3-4
REALITY: numbers pass area/AUC/bar/tolerance numbers re-derived from raw validation tables VALIDATION.md:94,115,148-149,159-161,291-292
REALITY: deferred-asks pass no linked issue; D5 and real-mask outcome recorded as blockers ACCEPTANCE.md:243,289,302
REALITY: pr-count pass default one PR per wave; .gstack/ship-policy.json absent .gstack/tmp/autoplan/ceo-reality-evidence.md:5

`PLAN_REALITY: phase=ceo rows=7/7 missing=none unverified=0 verdict=complete`

### Review Sections 1–10

**Section 1: Architecture Review.** The architecture remains a local-first static UI, Python stdlib HTTP server, and NumPy/SciPy/Pillow/Matplotlib analysis core; this review does not add a service, queue or network dependency. The accepted cherry-picks fit existing boundaries: `analyze_image` gains one keyword, `neighbourhood_stability` performs a baseline-first two-pass rerun, and the harnesses forward the derived label explicitly. The native reviewer's semantic finding does not change component boundaries; it requires the existing report hedge to become an explicit, testable documentation/API contract rather than a new classifier component. Coupling stays low because saturation is passed as data, not inferred globally, and the three top-level flags remain unchanged. At 10x image volume the first pressure point is the opt-in 11-run neighbourhood diagnostic, which remains opt-in and therefore does not affect the default path. At 100x the mask/reviewer artifacts become the bottleneck, not the segmentation code. A single point of failure remains the labelled-data acquisition path; this is already recorded as an external blocker rather than hidden in code. The architecture is reversible: reverting the small keyword/gating diff restores the prior state, while the undone data acquisition is the costly part.

**Section 2: Error & Rescue Map.** The new paths are the three-state saturation keyword, the two-pass rerun, the propagated-saturation detail keys, the mask pair gate, and the expert point-count artifact. No catch-all rescue is proposed; invalid caller values must raise `TypeError`, missing calibration must keep the existing withheld-units path, and mask/expert-count failures must fail the sign-off gate rather than silently pass. One gap was found: the accepted `baseline_saturation` contract did not say what happens on a wrong type, so D34 adds a pre-segmentation guard and a synthetic unit test. Generic logging is not sufficient for the process gates: the mask harness already writes per-pair `error` and `summary.json` aggregates, and the review CSV must leave `expert_area_fraction_error_pct` empty when counts are missing or zero. Every rescued path either degrades with a visible withheld/blocked status or re-raises with context. The user sees explicit gating or failure, never a guessed morphology value.

**Section 3: Security & Threat Model.** This plan introduces no new endpoint, credential, remote data store or network call; the only HTTP surface is the existing local server and `/api/defaults` remains unchanged. New caller-controlled inputs are the `baseline_saturation` keyword and CSV fields for expert counts; both are local, but they must be type-checked and zero-checked to avoid silent coercion or divide-by-zero. Input validation is concrete for the keyword through D34 and for expert counts through the accepted missing/zero rule. There is no new authorization boundary, secret, SQL, template injection or prompt-injection surface, and no PII/payment data is handled. The highest-likelihood issue is a malformed annotation CSV producing a false accuracy claim; the accepted gate blocks that by leaving the criterion unmeasured. Auditability is provided by the CSV, `summary.json`, `FINDINGS.md` and `ACCEPTANCE.md` records rather than a new logging system.

**Section 4: Data Flow & Interaction Edge Cases.** The happy path is baseline compute → derive saturation → baseline-first rerun → gated result → report artifacts; nil, empty, wrong-type and error shadows are all addressable within the accepted contracts. A nil baseline result cannot produce a derived label, so no propagation occurs; an empty mask set fails the pair gate; a wrong-type saturation label is rejected by D34; a pair-level exception is written to the harness error list and fails acquisition. No async mutable state is introduced, so there is no new cross-await ordering invariant to exercise. The only UI-adjacent interaction is the report's caveat text, which is documentation/API output rather than a `web/` change. Duplicate submissions and stale jobs are out of scope because no background job or new user interaction is added. The edge cases that matter to sign-off—missing calibration, saturated baseline, missing expert count, failed mask pair—are all handled as withheld, blocked or unmeasured states.

**Section 5: Code Quality Review.** The changes fit existing patterns: one optional keyword on a function that already builds a settings dict, one derived label in harnesses that already loop over variants, and one extra detail key inside the existing `quality_detail` dict. No new abstraction is justified; a fourth top-level quality flag would duplicate the existing three-flag contract and is explicitly rejected by D8/D18. Naming is explicit (`baseline_saturation`, `propagated_saturation`, `unstable_feature_count`) and describes caller intent rather than implementation mechanism. Error handling is concentrated at the boundary (D34) and at the two process gates instead of scattered through measurement math. The only complexity risk is the two-pass rerun, but it is bounded to the opt-in stability path and the two named harnesses. There is no duplicated evaluator or reporter introduced.

**Section 6: Test Review.** The test diagram covers the tri-state keyword, saturated-baseline propagation, non-saturated control, no-calibration withholding, feature-count instability, invalid keyword type, mask pair gate and expert point-count artifact. Unit tests belong in `tests/test_analysis.py`; integration/system checks belong in the two rerun harnesses and the mask/review artifacts. Existing synthetic tests cover exact masks and the current flag/gate paths; accepted additions cover saturated flagged, control unflagged, no calibration withheld, unstable feature-count detail, and now invalid keyword type from D34. The 2am confidence test is the combination of a labelled saturated baseline whose Gaussian variant is flagged plus a no-calibration result that still withholds physical units. A hostile QA test would pass `baseline_saturation="true"` or a zero expert count and check that neither silently converts into a pass. The 2D/local pipeline has no LLM prompts, so no eval suite is triggered. Flakiness risk is low because all new tests are synthetic and deterministic; the real-mask and expert-count checks are manual process gates, not automated tests.

**Section 7: Performance Review.** There are no new queries, caches, connections or background jobs. The only material cost is the existing opt-in 11-run neighbourhood diagnostic, which is intentionally untouched for default requests. Two-pass rerun adds one baseline computation to that opt-in path and the two validation harnesses; this is bounded and acceptable for a sign-off script. The accepted point-count columns are CSV fields, not a new computation over images. Memory is bounded by existing image arrays and per-run result dictionaries. No new p99 path is introduced for the default API. A performance regression would require making neighbourhood uncertainty non-opt-in, which remains rejected.

**Section 8: Observability & Debuggability Review.** Debugability is provided by `quality_detail`, `summary.json`, `measurements.csv`, the review CSV and `FINDINGS.md`; no new telemetry system is needed. Two gaps remain visible: the preset's excluded-variant failure envelope must be recorded in `FINDINGS.md`, and the external blockers need owner/date placeholders in `TODOS.md`. Metrics that show the feature is working are pair counts, all-four-metric completeness, propagated-saturation detail presence and withheld-unit cases; metrics that show it is broken are null metrics, missing expert counts and unflagged saturated variants. No cross-service trace IDs or alerts apply because this is a local tool. A bug reported three weeks later can be reconstructed from the generated artifacts if the accepted detail keys and artifact columns are written exactly. User-visible failure-envelope surfacing is deferred because UI files are owned by another agent.

**Section 9: Deployment & Rollout Review.** There is no hosted deploy, database migration, feature flag or simultaneous old/new server fleet; this is a local git repository with static UI and Python modules. Rollout is a branch commit after synthetic tests, then a push for review; rollback is reverting the commit, which is fast because no data migration occurs. The risk window is limited to contributors running the branch while the plan is incomplete, mitigated by keeping segmentation math frozen and gating behavior explicit. Environment parity is straightforward because validation commands run on the same local Python environment used by the server. Post-change verification is `pytest`, the two harness reruns with explicit baseline forwarding, and a grep/readback of the exact detail keys and CSV columns. No deploy-time infrastructure improvement is in scope.

**Section 10: Long-Term Trajectory Review.** Reversibility is 4/5: the code diff is easy to revert, but the deferred data acquisition and named-reviewer dependency are slow to recover. Technical debt is limited to the four deferred items that must not be forgotten: labelled benchmark, optical mask set, preset failure-envelope surfacing, and learned/human-in-loop pilots. The plan remains understandable to a new engineer because each accepted obligation names a file, call path and test. Path dependency is low because the saturation label is explicit data rather than a global heuristic. The 12-month ideal remains a per-field audit packet; this plan moves toward it by making gating and artifacts auditable but does not create the labelled benchmark itself. The SELECTIVE EXPANSION cherry-picks were the right size: they closed concrete acceptance ambiguities without pulling in a classifier, UI work or a new service.

**Section 11: Design & UX Review.** `SKIPPED (no UI scope)`. Phase 0 found no UI scope and `web/` is owned by another agent; no screens, components, interactions, responsive behavior or design-system changes are accepted. The report-visible semantic caveat is an API/report documentation obligation, not a UI design decision. A later `/design-review` can audit rendered output after the UI agent lands its work.

### Mandatory outputs

**NOT in scope.** Deferred: named domain reviewer and `annotation_filled.csv` (D5); MDF/XCT and optical mask acquisition (D22/D24); labelled benchmark as first-class deliverable (D22); user-visible preset failure envelope (D25); owner/date placeholders and research/beta fallback for blockers (D28); classifier trigger with labelled-data plan (D29); learned-segmentation pilot (D30); guided point-count product (D31); detailed competitive cadence (D33). Rejected: dendrite/non-dendrite classifier in v1, renaming `dendrite_area_fraction` in v1, touching `web/` UI files, treating uncertainty diagnostics as accuracy proof, and assuming real-mask tolerance pass (D6).

**What already exists.** Reuse mapping from 0B remains authoritative: `evaluate_masks.py` already emits Dice/IoU/boundary/area error; `analysis.py` already has three quality flags and gating; `server.py`/`report.py` already gate opt-in uncertainty; calibration exposes the validated preset; the review package already has contact sheets and an annotation template. Post-review additions reuse rather than replace these paths: the semantic caveat extends the existing report hedge, the factual correction reuses the existing point-count artifact as the acceptance basis, and deferred ideas are TODO entries rather than new code.

**Dream state delta.** Current state: implemented, gated, but sign-off blocked by masks and expert review. This plan: adds a pair-level process gate, tri-state saturation propagation, exact detail keys, point-count columns and auditable justifications. Twelve-month ideal: a per-field audit packet with mask, calibration, preset, gated metrics and cited limits. Post-review delta: the labelled benchmark is now explicitly identified as the durable asset, but it remains a deferred deliverable rather than shipped scope.

**Error & Rescue Registry.**
| Method/codepath | What can go wrong | Exception class | Rescued? | Rescue action | User sees |
|---|---|---|---|---|---|
| `analyze_image(baseline_saturation=...)` | Wrong type or unrecognized value | `TypeError` | Y (D34) | Validate `None`/`bool` before segmentation and raise with allowed values | Explicit error, no guessed label |
| `neighbourhood_stability` baseline-first pass | No calibration on input image | Missing calibration state | Y | Keep `quality_flags=None`, withhold physical units, retain detail keys | Withheld units with reason |
| `assess_quality` propagated saturation | Saturated baseline variant would otherwise pass | Gate invariant violation | Y | Set `merged_saturated`, write `propagated_saturation`/`saturation_reason` | Gated morphology metrics |
| `evaluate_masks.py` pair loop | Pair file missing or malformed | `FileNotFoundError`, `ValueError` | Y | Record per-pair `error` and keep `pairs_evaluated` below required count | Sign-off blocked |
| `summary.json`/`measurements.csv` gate | Null or non-numeric required metric | `KeyError`, `TypeError` | Y | Fail acquisition check; do not substitute zero | Sign-off blocked |
| `make_review_package.py` point-count artifact | Missing or zero expert counts | `ZeroDivisionError` risk | Y | Leave error field empty; criterion unmeasured | Unmeasured label |

**Failure Modes Registry.**
| Codepath | Failure mode | Rescued? | Test? | User sees? | Logged? |
|---|---|---|---|---|---|
| `analyze_image` | Invalid `baseline_saturation` | Y (D34) | Y (new synthetic) | Explicit error | Test output |
| `analyze_image` | No calibration | Y | Y (accepted synthetic) | Units withheld | `quality_detail` |
| `neighbourhood_stability` | Saturated baseline variants not flagged | Y | Y (accepted synthetic) | Gated metrics | `quality_detail` |
| `neighbourhood_stability` | Feature count unstable | Y | Y (accepted synthetic) | Diagnostic reason | `quality_detail` |
| `evaluate_masks.py` | Pair error/null metric | Y (process gate) | Y (artifact check) | Sign-off blocked | `summary.json` |
| Review CSV | Missing/zero expert count | Y (process gate) | Y (artifact check) | Criterion unmeasured | `annotation_filled.csv` |
| Preset envelope | Gaussian/min-size excluded | Y (documented) | Y (synthetic) | Known limitation | `FINDINGS.md` |
| External acquisition | XCT/optical masks unavailable | N/A (external) | Process only | Sign-off blocked | `ACCEPTANCE.md` |
| External review | Domain reviewer unnamed | N/A (external) | Process only | Sign-off blocked | `ACCEPTANCE.md` |

No code-path row has `RESCUED=N`, `TEST=N` and `USER SEES=Silent`; the two external acquisition/review rows are explicit blockers, not silent code gaps.

**Scope Expansion Decisions.** Accepted from 0G: D1–D4, D7–D19. Accepted from native integration: D20, D21, D23, D26, D27, D32, D33 documentation half, and D34. Deferred: D5, D22, D24's optical-mask acquisition and gate-flagged surface question, D25's user-visible envelope, D28, D29's TODO trigger, D30, D31, D33's cadence. Skipped/rejected: D6 and classifier/UI changes.

**Diagrams.**

System architecture:
```text
  labelled baseline image
          |
          v
  analyze_image(validated_preset, baseline_saturation=None)
          |                              |
          v                              v
  derived label (AF > .9 OR count <= 3)  primary result
          |                              |
          v                              v
  two-pass rerun with explicit label --> assess_quality(baseline_saturation)
          |                                      |
          v                                      v
  variant metrics + quality_detail keys --> API/report gates (units, width, gap, spacing)
          |
          v
  mask gate: summary.json + measurements.csv ; review CSV point counts ; FINDINGS.md
```

Data flow with shadow paths:
```text
  INPUT -> VALIDATE -> TRANSFORM -> PERSIST -> OUTPUT
  image  -> calibration/preset -> baseline -> derived saturation -> variants -> gated report
  nil    -> no derived label; no propagation; report keeps withheld state
  empty  -> no mask pairs; pair gate fails acquisition
  wrong  -> baseline_saturation wrong type -> TypeError (D34); no segmentation
  error  -> per-pair error/null metric -> sign-off blocked; never zero-substituted
  stale  -> report artifact carries settings/preset, so stale settings are visible
```

State machine:
```text
  baseline_saturation=None --derive--> False --variant thresholds--> unflagged control
                            --derive--> True  --all variants--> merged_saturated + detail keys
  invalid type/value --> TypeError (no transition)
  no calibration --> quality_flags=None + units withheld (orthogonal state)
```

Error flow:
```text
  caller/artifact error -> explicit classification -> withhold/block/re-raise
  wrong type             -> TypeError -> no computed result
  no calibration         -> withheld units -> detail retained
  mask pair failure      -> error row -> pairs_evaluated short -> sign-off blocked
  zero expert count      -> empty error field -> criterion unmeasured
```

Deployment sequence:
```text
  synthetic tests -> commit logical change -> push -> CI/reviewer -> merge to main
  -> local re-run of harnesses with explicit label -> artifact check -> sign-off or documented failure
```

Rollback flowchart:
```text
  bad flag/gate change? --yes--> revert commit --yes--> rerun synthetic gate tests --yes--> green
                          no--> continue
  data acquisition blocked? --yes--> record blocker in TODOS.md/ACCEPTANCE.md; no code rollback
```

**Stale Diagram Audit.** The existing diagram at `ACCEPTANCE.md:207-222` is still accurate and is superseded, not contradicted, by the architecture diagram above. No other files touched by this phase contain ASCII diagrams. The new diagrams add only accepted contracts and do not imply a classifier or UI change.

**Implementation Tasks.**
Synthesized from this review's findings. Each task derives from a specific finding above. Run with Claude Code or Codex; checkbox as you ship.

- [ ] **T1 (P2, human: ~1h / CC: ~10min)** — docs/API — Make the semantic caveat visible in API/report docs.
  - Surfaced by: Section 1 — F1; original hedge at `ACCEPTANCE.md:31-33`.
  - Files: `API.md`, `VALIDATION.md`.
  - Verify: grep/readback shows "looks like dendrites under these settings" caveat and no classifier claim.
- [ ] **T2 (P2, human: ~30min / CC: ~5min)** — docs — Record factual correction and 2D/negative-control rationale.
  - Surfaced by: Section 1/10 — F4/F13.
  - Files: `validation/anchor_expansion/FINDINGS.md`.
  - Verify: file states Gawert & Bähr is general precision support only and explains 2D-first plus Fe–C–X negative-control role.
- [ ] **T3 (P2, human: ~1h / CC: ~10min)** — TODO register — Add deferred data/product items with owner/date placeholders and triggers.
  - Surfaced by: Section 8/10 — F3/F5/F6/F9/F10/F11/F12/F14.
  - Files: `TODOS.md`.
  - Verify: entries exist for benchmark, optical masks, failure envelope, blocker owners/dates, classifier trigger, learned pilot, point-count product, competitive cadence.
- [ ] **T4 (P3, human: ~30min / CC: ~5min)** — docs — Mark headline median and overlap thresholds as provisional/descriptive.
  - Surfaced by: Section 1 — F7/F8.
  - Files: `ACCEPTANCE.md`, `VALIDATION.md`.
  - Verify: each claim is explicitly labelled descriptive/provisional with no statistical pass implied.
- [ ] **T5 (P2, human: ~30min / CC: ~5min)** — analysis — Validate `baseline_saturation` type before segmentation.
  - Surfaced by: Section 2 — D34 gap.
  - Files: `dendrite/analysis.py`, `tests/test_analysis.py`.
  - Verify: synthetic test asserts `TypeError` for invalid values and no state mutation before the error.
- [ ] **T6 (P2, human: ~20min / CC: ~5min)** — docs — Record XCT/optical modality limitation and keep gate unchanged.
  - Surfaced by: Section 1 — F5.
  - Files: `VALIDATION.md`, `TODOS.md`.
  - Verify: limitation and optical-mask TODO are present; no sign-off criterion is weakened.

**Completion Summary.**
```text
  +====================================================================+
  |            MEGA PLAN REVIEW — COMPLETION SUMMARY                   |
  +====================================================================+
  | Mode selected        | SELECTIVE EXPANSION                         |
  | System Audit         | External mask/reviewer blockers; semantic    |
  |                      | caveat; Codex resolver missing; no code pass|
  | Step 0               | D1-D19 + spec review round 3 PASS (10/10)   |
  | Section 1  (Arch)    | 3 issues found (F1,F5,F6)                   |
  | Section 2  (Errors)  | 6 error paths mapped, 1 gap resolved (D34)  |
  | Section 3  (Security)| 2 issues found, 0 High severity             |
  | Section 4  (Data/UX) | 8 edge cases mapped, 0 unhandled            |
  | Section 5  (Quality) | 2 issues found                              |
  | Section 6  (Tests)   | Diagram produced, 1 new gap resolved        |
  | Section 7  (Perf)    | 1 issue found (bounded opt-in cost)         |
  | Section 8  (Observ)  | 2 gaps found (deferred/documented)          |
  | Section 9  (Deploy)  | 2 risks flagged                             |
  | Section 10 (Future)  | Reversibility: 4/5, debt items: 4           |
  | Section 11 (Design)  | SKIPPED (no UI scope)                       |
  +--------------------------------------------------------------------+
  | NOT in scope         | written (13 items)                          |
  | What already exists  | written                                     |
  | Dream state delta    | written                                     |
  | Error/rescue registry| 6 rows, 0 CRITICAL GAPS                     |
  | Failure modes        | 9 total, 0 code CRITICAL GAPS, 2 external   |
  | TODOS.md updates     | 6 tasks / 8 deferred items proposed         |
  | Scope proposals      | 19 accepted in 0G; 15 post-review rows      |
  | CEO plan             | written (status APPROVED)                   |
  | Outside voice        | codex unavailable (model resolver missing)  |
  | Lake Score           | N/A (no scored 10/10 AskUserQuestion)       |
  | Diagrams produced    | 6 (architecture, data, state, error,        |
  |                      | deploy, rollback)                           |
  | Stale diagrams found | 1 (still accurate)                          |
  | Unresolved decisions | 3 external/gate-flagged                     |
  | Reality rows         | 7/7 rows (PLAN_REALITY), 0 unverified       |
  +====================================================================+
```

**Unresolved decisions.** D5 (named domain reviewer), mask acquisition including optical-modality masks, and the real-mask tolerance outcome remain external and are surfaced at the final approval gate. Taste decisions flagged for that gate are D20 (keep `dendrite_area_fraction` vs rename), D24 (keep XCT gate vs downgrade to sanity check), and D25 (defer user-visible failure envelope vs surface it in UI). No User Challenge is created because Codex did not complete and both voices did not recommend changing the user's stated direction.

**AUTOPLAN SKIP:** Phase 2 (Design Review) skipped — no UI scope detected; `web/` is owned by another agent. This is a skip, not a completed review.
**DX METHODOLOGY READ:** 4/4 ranges read through EOF from `.gstack/tmp/autoplan/autoplan-dx-methodology-NBNMQv/methodology.md` (offsets 1, 601, 1201, 1801; 1851 lines total).
**ENG METHODOLOGY READ:** 4/4 ranges read through EOF from `.gstack/tmp/autoplan/autoplan-eng-methodology-A5TqU6/methodology.md` (offsets 1, 601, 1201, 1801; 2088 lines total).

### Phase 2.5 — DX Review (DX POLISH)

**Scope and inputs.** DX scope was detected by the phase snapshot: `API` ×10, `flag` ×8, `shell` ×2 (threshold 2). Fresh DX input: `.gstack/tmp/autoplan/autoplan-dx-46Z16Z/dx-implementation.md`, SHA-256 `5ef71dd3a1eb4f54974d49106cc248f9fb2313f2958e6b4c1f10968ad24386bb`. Methodology read: 4/4 ranges through EOF (1–600, 601–1200, 1201–1800, 1801–1851) from `autoplan-dx-methodology-NBNMQv/methodology.md`. Product type: local API/Service plus Python library and CLI-adjacent validation harnesses. No prior DX review exists (`NO_PRIOR_DX_REVIEWS`), so prior scores are N/A.

**Research evidence.** Aside readiness probe returned `NEEDS_ASIDE`; WebSearch fallback found no comparable measured TTHW for a local metallography measurement tool. Competitive statements below are DX-choice estimates, not measured timings, and no peer silence is treated as a zero-wait claim.

TARGET DEVELOPER PERSONA
========================
Who: a materials-imaging research developer or scientific Python analyst measuring dendrites on their own machine.
Context: they install a local Python app, open the browser, upload or synthesize a micrograph, then read a gated measurement report; sign-off work adds masks, annotation counts and expert review.
Tolerance: about five minutes to a first measurement; they will abandon if the first run needs dataset acquisition, a classifier decision, or undocumented settings.
Expects: `python -m pip install -r requirements.txt`, `python run.py`, a copy-paste API example, honest metric names, and explicit withheld/gated states.

DEVELOPER EMPATHY NARRATIVE
===========================
I am a researcher with a folder of optical micrographs and a deadline. I do not want to train a model; I want a defensible area fraction with the uncertainty and limits attached. I follow the README's two local commands and click **Try sample** because I have no labelled masks yet. Within a few minutes I see an overlay and CSV report, which feels useful. Then I read that the headline number means "the selected regions look like dendrites under these settings", not a dendrite classification, and I appreciate the honesty. My next question is how the new `baseline_saturation` tri-state affects my rerun: I can guess that `None` means no inherited label, but `False` versus `True` is not obvious without a table. When I inspect the mask gate, I see the CLI can print success while the summary contains a failed pair. I would trust the tool more if the quickstart showed the new diagnostic keys and the gate failure were impossible to misread. I can accept external masks and a named reviewer as sign-off blockers, but I should not need to read `analysis.py` to know what to do next.

DX DUAL VOICES — CONSENSUS TABLE:
  Dimension                           opencode (in-host)  Codex  Consensus
  1. Getting started < 5 min?          5/10              —      N/A
  2. API/CLI naming guessable?         6/10              —      N/A
  3. Error messages actionable?        4/10              —      N/A
  4. Docs findable & complete?         6/10              —      N/A
  5. Upgrade path safe?                6/10              —      N/A
  6. Dev environment friction-free?    7/10              —      N/A
CONFIRMED = native + outside agree; primary cannot replace outside. Codex DX voice was unavailable before any call (`resolve-codex-generation-model.ts` missing), so every consensus cell is N/A. Native completed with `INPUT: dx 5ef71dd3…386bb`, matching the snapshot. Single-voice Critical CAP4 is gate-flagged, not consensus-confirmed.

**Competitive DX Benchmark**

| Tool | Start → useful result | Time + evidence type | DX choice | Source |
|---|---|---|---|---|
| Dendrite | clean clone → synthetic overlay/report | ~2–5 min estimated from 2 README commands plus **Try sample** (`README.md:228-234,51`) | validated preset, opt-in uncertainty, honest gating | `README.md`, `API.md` |
| Stripe-style gold standard | API key → first API result | Champion tier (<2 min), Hall-of-Fame reference, not re-measured | docs inject working credentials | `dx-hall-of-fame.md:5-22` |
| Vercel-style gold standard | `git push` → live URL | Champion tier (<2 min), Hall-of-Fame reference, not re-measured | one command with visible result | `dx-hall-of-fame.md:5-22` |
| scikit-image-style Python filter | install → first filter output | Competitive estimate; no comparable measured result found | copy-paste example in context | WebSearch fallback, no usable measured peer |

The approved clock is Competitive (<5 min) to first synthetic measurement, excluding mask acquisition, point-count review and real-image sign-off. The magical moment is the local overlay plus gated report from **Try sample**; the existing README/API quickstart is the delivery vehicle, and no new UI is introduced.

No User Questions were emitted: autoplan auto-decides, and the recommended in-scope vehicle was selected at each gate. A proposal to change `evaluate_masks.py` exit behaviour is a scope change conflicting with accepted D2/D13/D19 and is preserved as a final-gate taste decision rather than silently applied.

**Pass 1 — Getting Started (5/10 → 6/10).** Existing two-command local path and synthetic sample provide a real zero-data hello world; the new tri-state keyword, diagnostic keys and TTHW target are absent from docs. Accepted five-step quickstart copies Python and curl examples and states the <5-min target with external blockers excluded. A 10 would show one command to a visible first measurement with no sign-off prerequisites; that remains a residual gap because dataset acquisition stays external.

**Pass 2 — API/CLI/SDK (6/10 → 7/10).** Names are honest (`dendrite_area_fraction`, not SDAS), three flags are stable, `include_uncertainty` is opt-in, and `/api/defaults` exposes the preset. The `None`/`False`/`True` contract needs a decision table, duplicated derivations invite drift, and the surface was ambiguous. Accepted: SDK-only keyword, explicit decision table, and one internal helper used by three call sites. An analysis-core CLI remains deferred, so 10 is not claimed.

**Pass 3 — Error Messages & Debugging (4/10 → 4/10).**

ERROR PATH MATRIX (agent-ready-v1)
Path | Class | what | fix | recovery | code | context | trace | redaction | channel | Cap
`baseline_saturation=<invalid>` | usage | pass after fix | pass after fix | N/A pre-work | pass after fix | N/A | N/A | pass after fix | pass (typed) | CAP6 closed by accepted detail
`evaluate_masks.py` pair error/null metric | env/partial | ~ | fail | fail | fail | ~ | fail | ~ | **fail: exit 0** | CAP4 + CAP6
`annotation_filled.csv` missing/zero counts | expected gate | fail | fail after fix | fail after fix | fail | ~ | N/A | N/A | fail | CAP6 documented/deferred
calibration withheld | degraded | ~ | fail | fail | N/A | pass | N/A | N/A | pass | CAP6 residual
two-pass rerun baseline failure | env/partial | fail | fail | fail | fail | fail | fail | ~ | ~ | CAP6 residual

The Critical finding is `CAP4:validation/mask_metrics/evaluate_masks.py:channel pair failures and null required metrics exit 0 with a success-looking summary`, verified at `evaluate_masks.py:295-351`: exceptions become `error` rows, null-valued rows still count as evaluated, a success-looking line is printed, and the function returns 0. Accepted D2/D13/D19 explicitly keep exit behaviour unchanged and use a documented process gate, so the fix is not applied without user approval. The accepted documentation must state that exit 0 is not sign-off acceptance. CAP6 fix/recovery/trace gaps for the harness are recorded as TODO debt. No leaked secret, unsafe fix or terminal-only block was found.

**Pass 4 — Documentation & Learning (6/10 → 7/10).** The exact caveat is mandated, reports carry calibration/preset and `FINDINGS.md`/`TODOS.md` capture justifications and blockers; the new diagnostic keys and tri-state table have no worked example and the caveat's exact section was unnamed. Accepted quickstart names README/API sections and includes copy-paste examples. A 10 would require interactive examples and complete report-header rendering, which is deferred with UI ownership.

**Pass 5 — Upgrade & Migration Path (6/10 → 6/10).** No breaking API change is planned; preserving the three flags and opt-in uncertainty avoids migration burden. There is no changelog/migration note for the new keyword and diagnostic keys. Accepted TODO debt records upgrade/migration guidance; no score inflation.

**Pass 6 — Developer Environment & Tooling (7/10 → 7/10).** Python stdlib server, NumPy/SciPy/Pillow/Matplotlib, synthetic tests and validation harnesses fit the local research workflow; Windows was exercised in this review. No CI/CD contract or analysis-core CLI exists; adding either is out of scope for this sign-off hardening and is deferred.

**Pass 7 — Community & Ecosystem (3/10 → 3/10).** The repository is local-first with no community channel or plugin model. This is honest residual debt, not a blocker for a single-team measurement tool; recorded in TODOS.md.

**Pass 8 — DX Measurement & Feedback Loops (4/10 → 5/10).** Opt-in `include_uncertainty` emits 11-run sensitivity diagnostics and reports state calibration/preset, but no TTHW instrumentation, drop-off analytics or recurring friction audit exists. Accepted TTHW target and measurement TODO; competitive cadence remains deferred by CEO decision. No telemetry or automated release gate was added.

## DX Review Scorecard

```
+====================================================================+
|              DX PLAN REVIEW — SCORECARD                             |
+====================================================================+
| Dimension            | Score  | Prior  | Trend  |
|----------------------|--------|--------|--------|
| Getting Started      | 6/10   | N/A    | —      |
| API/CLI/SDK          | 7/10   | N/A    | —      |
| Error Messages       | 4/10   | N/A    | —      |
| Documentation        | 7/10   | N/A    | —      |
| Upgrade Path         | 6/10   | N/A    | —      |
| Dev Environment      | 7/10   | N/A    | —      |
| Community            | 3/10   | N/A    | —      |
| DX Measurement       | 5/10   | N/A    | —      |
+--------------------------------------------------------------------+
| TTHW                 | ~2–5 min | <5 min | target set            |
| Competitive Rank     | Competitive (estimated)                     |
| Magical Moment       | designed via README/API quickstart + sample |
| Product Type         | API/Service + Python library                |
| Mode                 | POLISH                                      |
| Overall DX           | 6/10   | N/A    | —      |
+====================================================================+
| DX PRINCIPLE COVERAGE                                               |
| Zero Friction      | gap (TTHW target set, not measured)            |
| Learn by Doing     | covered (synthetic sample + examples)          |
| Fight Uncertainty  | gap (CAP4 exit-0 gate conflict)                |
| Opinionated + Escape Hatches | gap (thresholds fixed by design)     |
| Code in Context    | covered (accepted docs examples)               |
| Magical Moments    | covered (local overlay/report)                 |
| Agents Are Users   | gap (CAP6 harness debt)                        |
+====================================================================+
```

DX IMPLEMENTATION CHECKLIST
===========================
[x] Time to hello world < 5 min (target accepted; observation estimated ~2–5 min)
[x] Installation is one command (`pip install -r requirements.txt`)
[x] First run produces meaningful output (synthetic overlay/report)
[x] Magical moment delivered via README/API quickstart + **Try sample**
[ ] Every error message meets the agent-ready error contract (CAP4/CAP6 debt)
[x] API/CLI naming is guessable (with accepted decision table)
[x] Every new parameter has a documented sensible default (`None`)
[x] Docs have copy-paste examples that actually work (accepted; verify after edit)
[ ] Examples show full sign-off use cases (external masks/reviewer remain blockers)
[ ] Upgrade path documented with migration note (TODO)
[ ] Breaking changes have deprecation warnings + codemods (N/A; no breaking change)
[ ] TypeScript types included (N/A for Python/HTTP)
[ ] Works in CI/CD without special configuration (unverified; not introduced)
[ ] Free tier available, no credit card required (N/A; local open workflow)
[ ] Changelog exists and is maintained (TODO)
[ ] Search works in documentation (unverified; not introduced)
[ ] Community channel exists and is monitored (TODO)

**What already exists.** README two-command local start and synthetic sample; API.md async job contract, `/api/defaults`, `include_uncertainty` examples and error envelope; three quality flags plus `quality_detail`; mask-evaluator CSV/summary artifacts; review package contact sheets and annotation template. Reuse these instead of adding a UI, SDK or new CLI.

**NOT in scope.** Analysis-core CLI, parameterized threshold/override surface, changing `evaluate_masks.py` exit status, user-visible preset failure envelope in `web/`, community channel, telemetry/drop-off analytics and recurring competitive review. Each is a documented TODO or existing CEO deferral.

**TODOS.md updates (accepted).** Add entries for analysis-core CLI; provenance-recording threshold/justification overrides; harness agent-ready fix/recovery/trace that does not change exit status unless separately approved; upgrade/migration note; community channel; DX measurement instrumentation; and preserve the CEO deferrals for Approach B, labelled benchmark, optical masks, preset failure envelope, classifier trigger, learned segmentation, guided point counts and competitive cadence.

## Implementation Tasks
Synthesized from this review's findings. Each task derives from a specific finding above. Run with Claude Code or Codex; checkbox as you ship.

- [ ] **T1 (P1, human: ~1h / CC: ~10min)** — docs — Add five-step quickstart and TTHW target to `README.md` and `API.md`.
  - Surfaced by: Pass 1 — no quickstart for new tri-state/diagnostic keys.
  - Files: `README.md`, `API.md`.
  - Verify: documented synthetic command runs and examples include `baseline_saturation` plus both `quality_detail` keys.
- [ ] **T2 (P1, human: ~3h / CC: ~25min)** — analysis/docs — Add `derive_baseline_saturation` helper and tri-state decision table.
  - Surfaced by: Pass 2 — duplicated derivation and ambiguous surface.
  - Files: `dendrite/analysis.py`, `dendrite/server.py` docs via `API.md`, both validation harnesses, `tests/test_analysis.py`.
  - Verify: one helper used at three call sites; synthetic test covers `None/False/True` and invalid type.
- [ ] **T3 (P1, human: ~1h / CC: ~10min)** — analysis/docs — Extend invalid-`baseline_saturation` TypeError fields.
  - Surfaced by: Pass 3 — CAP6 fix/code gaps.
  - Files: `dendrite/analysis.py`, `API.md`, `tests/test_analysis.py`.
  - Verify: message includes operation, actual value, allowed values, safe fix and `BASELINE_SATURATION_INVALID`; no new error class.
- [ ] **T4 (P2, human: ~45min / CC: ~5min)** — docs/gate — Document that evaluator exit 0 is not sign-off acceptance; record CAP4 taste decision.
  - Surfaced by: Pass 3 — CAP4 conflict with accepted D2/D13/D19.
  - Files: `VALIDATION.md`, `ACCEPTANCE.md`.
  - Verify: process-gate check names all failure conditions; no `evaluate_masks.py` exit-code change.
- [ ] **T5 (P2, human: ~45min / CC: ~5min)** — docs — Document bounded acquisition/retry recovery and frozen thresholds.
  - Surfaced by: Passes 3, 8 — CAP6 recovery gaps and missing target rationale.
  - Files: `VALIDATION.md`, `API.md`, `TODOS.md`, `validation/anchor_expansion/FINDINGS.md`.
  - Verify: recovery text and owner/date placeholders present; thresholds marked fixed with justification path.
- [ ] **T6 (P3, human: ~30min / CC: ~5min)** — docs/debt — Record DX debt TODOs.
  - Surfaced by: Passes 2, 5–8 — CLI, overrides, migration, community and measurement gaps.
  - Files: `TODOS.md`.
  - Verify: all six DX debt entries present without UI edits.

**Unresolved decisions.**
- DX D35: CAP4 mask-gate failure signalled as success; applying a CLI exit-code change would cross accepted D2/D13/D19 and is reserved for the final approval gate.
- DX D36: harness agent-ready fix/recovery/trace, analysis-core CLI and parameterized threshold overrides are deferred to `TODOS.md` rather than applied inside this hardening scope.
- Prior CEO D5: named domain reviewer and filled `validation/review/annotation_filled.csv` are not available.
- Prior CEO: MDF/XCT `HandSeg` and optical mask acquisition remain external blockers.
- Prior CEO: real-mask Dice/IoU/boundary and Al–Cu area-fraction tolerance outcomes remain unmeasured.

### Phase 3 — Eng Review (always last)

**Scope and inputs.** Fresh blind input: `.gstack/tmp/autoplan/autoplan-eng-PBTXVH/eng-implementation.md`, SHA-256 `551993b3ee716733a513f9c6eb0a6946eaf4f79cf79aa864152fbb202ea0a8e9`. Methodology: 4/4 ranges read through EOF from `.gstack/tmp/autoplan/autoplan-eng-methodology-A5TqU6/methodology.md` (1–600, 601–1200, 1201–1800, 1801–2088). The in-host reviewer read the 210-line native prompt through EOF and returned `INPUT: eng 551993b3ee716733a513f9c6eb0a6946eaf4f79cf79aa864152fbb202ea0a8e9`. Verdict: **REQUEST CHANGES** — 3 High, 5 Medium, 2 Low. No scope reduction is accepted; the findings tighten wiring, evidence and verification already inside the approved plan.

**Scope challenge grounded in code.** `analyze_image` already computes the mask and metrics and owns three quality flags; `analyses.AnalysisResult.to_payload` calls `apply_quality_gating` using `quality_detail['suppressed_fields']`; `server._process_job` resolves `quality_view` at `server.py:286` before the opt-in stability call; `neighbourhood_stability` creates its own baseline and cannot write the caller's primary result; `calibration.quality_view` suppresses morphology from the top-level flag alone; the two harnesses carry separate threshold logic and a hardcoded known-saturated label set; `evaluate_masks.py` returns 0 for any non-empty selection and emits per-pair error rows; `make_review_package.py` writes only a blank expert template. `git fetch origin main` completed and `git log origin/main --since=2026-11-26 -- <named files>` returned no overlapping implementation, so the fixes are not already done upstream. Complexity count of selected work: 8 production/harness files (`analysis.py`, `calibration.py`, `server.py`, the two validation runners, `evaluate_masks.py`, `make_review_package.py`, `FINDINGS.md` as evidence), plus `tests/` and the five docs/TODO files named in the accepted block. No new service, queue or production module is selected.

**Eng dual voices (Step 0.5).** Native in-host review completed from the bound prompt. Codex Eng voice: unavailable. Preflight failed before any Codex call with `error: Module not found "C:/Users/laksh/.config/opencode/skills/gstack/bin/../scripts/resolve-codex-generation-model.ts"`; the resolver script is absent. No outside completion or consensus credit is claimed.

```text
ENG DUAL VOICES — CONSENSUS TABLE:
  Dimension                           opencode (in-host)  Codex       Consensus
  1. Architecture sound?              ENG-1/2/3 blockers  unavailable N/A
  2. Test coverage sufficient?        ENG-1/2/3/10 gaps   unavailable N/A
  3. Perf risks + budget named?       ENG-9 finding       unavailable N/A
  4. Security threats covered?        ENG-4/5/9 findings  unavailable N/A
  5. Error paths handled?             ENG-2/4/5/6 findings unavailable N/A
  6. Deployment risk manageable?      no new finding      unavailable N/A
CONFIRMED requires both voices. Missing outside voice makes every cell N/A.
The three single-voice High blockers are surfaced here and accepted as fixes below.
```

### Findings and dispositions

**ENG-1 — HIGH — `unstable_feature_count` cannot reach the API/report as specified.** The native reviewer traced `analysis.py:1020-1089` (stability builds its own baseline), `server.py:286-296` (`quality_view` runs before stability) and `calibration.py:297-299` (shallow detail snapshot). The detail keys would exist only inside the stability summary and be absent from `result["quality_detail"]`, `quality.json` and `summary.csv`; current tests would stay green. Disposition: **accepted as D38** — pass the primary result into stability or merge returned baseline detail before gating, and move stability ahead of `quality_view` on the opt-in path. Add API/report tests for presence with `include_uncertainty=true` and absence/no cross-request leakage without it.

**ENG-2 — HIGH — no-calibration propagation is recorded but not gated.** `calibration.quality_view` derives flags from current variant numbers when calibration is null; the Gaussian design case (AF 0.366, 300 features) would not set `merged_saturated`, so morphology/density fields would be published while detail says propagated saturation. Disposition: **accepted as D39** — treat `propagated_saturation=True` and its reason as suppression inputs independent of top-level flags, populate `suppressed_fields` in `assess_quality`, and pin direct/inherited/none precedence. Add an end-to-end no-calibration test covering payload and artifacts.

**ENG-3 — HIGH — two-pass harness fix is not verifiable as written.** `rerun_core_checks.py:49-54` uses a hardcoded set while `run_expanded_validation.py:324-328` derives saturation inline; a derived `False` baseline or a post-fix `--from-measurements` rebuild could be mistaken for validation. Disposition: **accepted as D40** — both harnesses call the shared helper on a first-pass baseline, record `baseline_saturation_derived` and `saturation_reason`, assert every known-saturated baseline derives `True`, and mark reuse-mode summaries `propagation_fix_validated: false`. Add a fixture proving five previously unflagged variants are now flagged and a non-saturated control remains unflagged.

**ENG-4 — MEDIUM — tri-state boundary contract under-specified.** Identity checks, keyword stripping from settings/overrides and value rendering were not defined for `0`, `1`, `"true"` and `np.bool_(True)`. Disposition: **accepted as D41** — validate `value is None or value is True or value is False` before `load_image`; strip the key from every settings/override recording; use the five-field `BASELINE_SATURATION_INVALID` message with a bounded value repr and an `API.md` anchor. Keep the keyword non-HTTP; an HTTP attempt must receive documented `invalid_settings`.

**ENG-5 — MEDIUM — point-count artifact has no deterministic computation or fail-closed gate.** The template can be hand-edited into a false ≤10% claim; no checker validates counts, excludes gated rows or records "unmeasured" as an artifact. Disposition: **accepted as D42** — add a deterministic checker in `make_review_package.py` that validates reviewer/date and integer counts, guards zero totals, computes per-row error, excludes gated rows, and writes `anchor_error.json` with `status`, `n_rows`, median and exclusion counts. Reviewer naming stays external.

**ENG-6 — MEDIUM — mask sign-off gate remains prose-only.** The evaluator returns 0 even with error rows and missing metrics. Disposition: **accepted as D43** — add a read-only `mask_signoff_status` helper over `summary.json` and `measurements.csv` that fails on any error row, blank/non-finite required metric or count mismatch; test 8-clean, 1-error, 1-missing-metric and 7-evaluated cases. Do not change `evaluate_masks.py` exit status (D2/D13/D19/D35). **Amended 2026-12-04:** the 8-pair XCT run showed `0/8` within tolerance while the presence-only gate returned `signed_off`, so the gate now also requires `pairs_within_tolerance == pairs_total` and a true per-row `within_tolerance`; regression tests cover out-of-tolerance rows and summary/row disagreement.

**ENG-7 — MEDIUM — one helper contradicted by three threshold homes.** Thresholds live in `analysis.py`, `calibration.py`, the expanded harness and the hardcoded label set. Disposition: **accepted as D44** — one derivation and threshold source in `dendrite/analysis.py`; calibration fallback and both harnesses call it. A call-site readback test must find no other `0.9`/`<= 3` derivation in those paths.

**ENG-8 — MEDIUM — justification exception is not machine-linked.** Free-form `FINDINGS.md` prose cannot be tied to `unstable_variants`. Disposition: **accepted as D45** — define a required row schema (image ID, variant, numeric deltas, named reviewer note) and fail closed when a real-image unstable variant has no matching row.

**ENG-9 — LOW — error echo and 10x-load cost unaddressed.** Unbounded `repr` can pollute logs, and the quickstart could invite expensive 11-run jobs on first use. Disposition: **accepted as D46** — one truncated repr (~120 characters) in the error message; keep the hello world on the synthetic sample without uncertainty and document uncertainty as an opt-in advanced step with a smoke timing budget.

**ENG-10 — LOW — math freeze asserted, not verified.** Disposition: **accepted as D47** — add a deterministic fixture asserting mask, `dendrite_area_fraction`, feature count, widths and spacings are bit-identical with `baseline_saturation=None` before and after the change.

**Dispositions summary.** ENG-1–ENG-10 accepted as D38–D47; D37 records the user's file-arrangement answer. No finding is rejected or deferred. D20, D24, D25 and D35 remain final-gate taste items from earlier phases; D36 remains deferred DX debt.

### Section 1 — Architecture review

No new module, service or package is introduced, so the design-twice boundary rule is not triggered as a mandatory new-shape review. The user was nevertheless asked about arrangement because the change spans several files; the answer was **Original arrangement** (`<gstack-qid:plan-eng-review-structure>`): keep `derive_baseline_saturation` and the threshold constants in `dendrite/analysis.py`, have `calibration.py`, server, harnesses and docs call that one surface, and add read-only checkers in their existing validation modules. The alternative `dendrite/quality.py` is rejected because it creates a new production indirection layer without hiding more behavior behind a smaller interface.

```text
  existing production boundary                     accepted wiring change
  ┌──────────────────────┐                         ┌────────────────────────────┐
  │ analyze_image        │<-- one helper ----------│ derive_baseline_saturation │
  │ (frozen math + flags)│    + tri-state guard    │ (0.9 / count<=3, analysis) │
  └──────────┬───────────┘                         └────────────┬───────────────┘
             │ AnalysisResult                                   │
             v                                                  v
  ┌──────────────────────┐    baseline result    ┌────────────────────────────┐
  │ neighbourhood_stability│<--------------------│ two-pass baseline-first    │
  │ opt-in, 11 runs        │                     │ call in server/harnesses   │
  └──────────┬───────────┘                         └────────────┬───────────────┘
             │ detail before presentation                       │
             v                                                  v
  ┌──────────────────────┐    shared flags/detail ┌────────────────────────────┐
  │ quality_view         │<-----------------------│ propagated saturation gate  │
  │ API + report         │                        │ + withheld units/morphology │
  └──────────┬───────────┘                         └────────────────────────────┘
             v
  ┌──────────────────────┐   read-only checks   ┌────────────────────────────┐
  │ mask evaluator        │-------------------->│ mask_signoff_status         │
  │ review package        │-------------------->│ anchor_error.json checker   │
  └──────────────────────┘                      └────────────────────────────┘
```

Coupling stays low: saturation is explicit data, not a global heuristic; the three top-level flags and measurement math remain frozen. The acceptable scaling pressure remains the opt-in 11-run stability path, now explicitly documented as expensive. The single point of failure remains external labelled-data acquisition, not code. Security is unchanged: no endpoint, credential, network call or remote store is added; local CSV and `baseline_saturation` inputs are validated at their boundaries. Distribution is a local git commit/push, with no CI/CD artifact introduced. One realistic production failure per new path is handled: wrong keyword type raises before segmentation, missing calibration inherits suppression rather than leaking morphology, and failed mask/point-count artifacts block sign-off instead of printing success.

### Section 2 — Code quality review

The existing pattern is one keyword in a settings-building function and one detail dict that both API and report consume. Accepted work keeps that pattern: one helper in `analysis.py`, one binding for the tri-state keyword, one presentation-gate input for inherited saturation, and read-only checkers in existing validation modules. No fourth top-level flag, wrapper service or new abstraction is accepted. DRY violations are removed rather than duplicated: `0.9`/`<= 3` have one production source, and `quality_view` no longer derives a conflicting flag from the current variant. Error handling is moved to the boundary (identity validation before `load_image`, bounded value echo) and the two process gates. Naming (`baseline_saturation`, `propagated_saturation`, `saturation_reason`, `unstable_feature_count`, `mask_signoff_status`, `anchor_error.json`) states caller intent. The existing ASCII diagrams in `ACCEPTANCE.md` remain accurate; the new diagram above supersedes but does not contradict them. Technical debt added to `TODOS.md` is explicit and does not hide in code.

### Section 3 — Test review

Framework: Python `unittest`, detected from `tests/test_*.py`; no evaluation/LLM suite applies to this deterministic 2D pipeline. Concrete sources read before the diagram: `dendrite/analysis.py`, `dendrite/calibration.py`, `dendrite/server.py`, both validation runners, `validation/mask_metrics/evaluate_masks.py`, `validation/review/make_review_package.py`, and `tests/test_analysis.py`, `tests/test_server.py`, `tests/test_mask_metrics.py`, `tests/test_report.py`. Full test plan artifact: `C:\Users\laksh\.gstack\projects\lakshchatt04-spec-dendrite\laksh-main-eng-review-test-plan-20261126T215538Z.md`.

```text
NEW/BEHAVIOUR-CHANGING CODEPATH                         TEST TYPE / STATUS
─────────────────────────────────────────────────────────────────────────────
tri-state validation (None/True/False/invalid)          unit table -- MISSING -> D41
invalid value -> TypeError, no segmentation              unit + patched load_image -- MISSING -> D41
derive_baseline_saturation(result)                       unit -- MISSING -> D44
assess_quality propagated saturation detail              unit -- MISSING -> D39
quality_view inherited suppression, no calibration       unit -- MISSING -> D39
stability writes primary-result detail before gating     unit -- MISSING -> D38
server include_uncertainty detail in API/artifacts       integration -- MISSING -> D38
server no-opt-in detail absent / no cross-request leak    integration -- MISSING -> D38
two-pass core-fix harness derived labels                  harness self-check -- MISSING -> D40
two-pass expanded harness derived labels                  harness self-check -- MISSING -> D40
--from-measurements marked propagation_fix_validated=false unit/summary -- MISSING -> D40
mask_signoff_status artifacts gate                       unit -- MISSING -> D43
anchor point-count checker zero/missing/gated rows       unit -- MISSING -> D42
FINDINGS.md unstable-variant justification check         unit -- MISSING -> D45
bounded error echo/cost docs                              unit + docs readback -- MISSING -> D46
mask/measurement math frozen regression fixture          unit -- MISSING -> D47
```

Every diagram item maps to an accepted test or documented check; no LLM/prompt change triggers an eval suite. Existing tests cover synthetic masks, async jobs, the mask evaluator return value and report assembly, but none assert the new detail propagation or artifact gates. The 2am confidence test is a labelled saturated baseline with no calibration: flags `None`, both detail fields present, units and morphology nulled in both payload and artifacts. A hostile QA test passes `baseline_saturation="true"` or a zero point count and verifies that neither becomes a silent pass. Flakiness risk is low because these are deterministic synthetic/artifact tests; real-mask and expert-count outcomes remain manual process gates recorded as pass or documented failure.

### Section 4 — Performance review

No N+1 query, cache, connection pool, background queue or new hot path is introduced. The only material cost remains the opt-in `neighbourhood_stability` 11-run pass; the accepted baseline-first pass adds one computation to that opt-in path and the two sign-off harnesses. `MAX_JOBS=20`, `MAX_ACTIVE_JOBS=8` and the absence of a per-job timeout mean a batch of large opt-in jobs could starve default analysis, so `include_uncertainty=true` is explicitly documented as an advanced step with a smoke timing budget (D46) rather than part of the five-step quickstart. Memory remains bounded by image arrays and per-run result dicts. No p99 budget is claimed for the default path because no new work runs there; the bench step is the documented synthetic timing check, not a CI benchmark.

### Reality rows and verification

REALITY: premise-table pass Every design premise has a file:line receipt; unverified=0 ACCEPTANCE.md:5
REALITY: already-done pass git fetch origin main completed and source files show no matching commit since the ask date validation/mask_metrics/evaluate_masks.py:263
REALITY: surface-check pass evaluator and expanded-harness --help completed; core-fix reuse flag and API routes verified in source validation/core_fixes/rerun_core_checks.py:47
REALITY: binding-decisions pass decision search returned no rows and the plan carries no Binding decisions section ACCEPTANCE.md:2
REALITY: numbers pass threshold and run counts re-derived from the generated artifacts validation/core_fixes/summary.json:11
REALITY: deferred-asks pass no linked issue exists and all deferred asks are preserved TODOS.md:1
REALITY: pr-count pass no ship policy exists, so the default single PR remains in force ACCEPTANCE.md:205

`PLAN_REALITY: phase=eng rows=7/7 missing=none unverified=0 verdict=complete`

### Failure modes registry

| Codepath | Failure mode | Critical gap? | Rescued? | Test? | User sees | Logged? |
|---|---|---|---|---|---|---|
| `analyze_image` | Wrong `baseline_saturation` type/value | No (D41) | Y: pre-segmentation `TypeError` | Y, D41 | Explicit error, no guessed label | Test output + bounded echo |
| `neighbourhood_stability` | Detail not propagated before gating | Yes (ENG-1) -> D38 | Y: primary-result merge before `quality_view` | Y, D38 | Keys in payload and artifacts | `quality_detail` |
| `quality_view` | Propagated saturation with null calibration leaks morphology | Yes (ENG-2) -> D39 | Y: inherited suppression input | Y, D39 | Units/morphology withheld | `quality_detail` |
| Both harnesses | Hardcoded/inline saturation disagrees with derivation | Yes (ENG-3) -> D40 | Y: shared helper + derived-label rows | Y, D40 | Sign-off evidence records reason | `measurements.csv`/`summary.json` |
| Review package | Missing/zero expert count becomes false ≤10% | No (D42) | Y: `anchor_error.json=unmeasured` | Y, D42 | Criterion unmeasured | Artifact |
| Mask evaluator | Error row/missing metric returns success | No (D43) | Y: read-only signoff helper | Y, D43 | Sign-off blocked | `summary.json` |
| `FINDINGS.md` | Unlinked unstable variant | No (D45) | Y: schema checker | Y, D45 | No acceptance | `FINDINGS.md` |
| Measurement math | Unverified freeze | No (D47) | Y: frozen fixture | Y, D47 | Unchanged numbers | Test output |
| External acquisition | XCT/optical masks or reviewer unavailable | N/A | Process gate only | Manual | Sign-off blocked | `TODOS.md` |

No code-path row remains with an unaddressed critical gap; the three original critical gaps are recorded above with their accepted fix decisions.

**NOT in scope.** No new `dendrite/quality.py` module, classifier, UI/`web/` edit, `evaluate_masks.py` exit-code change, HTTP acceptance of `baseline_saturation`, parameterized threshold surface, background queue, new endpoint, telemetry service, real-mask pass assumption, or renaming `dendrite_area_fraction`. D20, D24, D25 and D35 remain final-gate taste items; D36 and all CEO external blockers remain deferred.

**What already exists.** Reuse rather than replacement is authoritative: `analyze_image` and `AnalysisResult` already compute and carry quality detail; `apply_quality_gating` already nulls fields listed in `suppressed_fields`; `quality_view` already applies the presentation gate to API and report artifacts; `neighbourhood_stability` already runs the opt-in 11-pass diagnostic; `evaluate_masks.py` already writes per-pair Dice/IoU/boundary/area error and error rows; `make_review_package.py` already writes contact sheets and a blank annotation template; `TODOS.md` already carries prior deferred scope. The accepted work adds wiring, checkers and tests around these surfaces.

**Completion Summary.**
```text
- Step 0: Scope Challenge — scope accepted as-is; 10 grounded findings, no reduction
- Reality rows: 7/7 applicable rows emitted (PLAN_REALITY), 0 unverified premises
- Architecture Review: 3 issues found (ENG-1, ENG-2, ENG-3)
- Code Quality Review: 4 issues found (ENG-4, ENG-7, ENG-8, ENG-9)
- Test Review: diagram produced, 16 gaps identified; artifact written to disk
- Performance Review: 2 issues found (ENG-9 opt-in cost and bounded error echo)
- NOT in scope: written
- What already exists: written
- TODOS.md updates: existing external blockers and 6 deferred DX/product items reconciled
- Failure modes: 3 critical gaps flagged in native review; all accepted as D38-D40
- Unresolved decisions: 0 new in this review (prior taste/external items remain)
- Outside voice: codex unavailable (resolver script missing before any Codex call)
- Parallelization: 2 lanes, 1 native + 1 unavailable outside, 2 sequential
- Lake Score: N/A (no scored 10/10 AskUserQuestion)
```

<!-- autoplan-accepted:eng -->
- D38 (ENG-1): Give `neighbourhood_stability` an explicit handle on the primary `AnalysisResult` (parameter or returned baseline detail). When the opt-in call runs, merge `quality_detail['unstable_feature_count']` and `quality_detail['unstable_feature_count_max_abs_relative_change']` onto that primary result before `quality_view` and before API/report artifacts are built; keep both keys absent without opt-in and prevent cross-request leakage. Test in `tests/test_analysis.py` and `tests/test_server.py`, asserting the keys in the JSON payload, `quality.json` and `summary.csv` with `include_uncertainty=true`, and absent otherwise.
- D39 (ENG-2): In `dendrite/analysis.py`, populate `quality_detail['suppressed_fields']` for inherited saturation; in `dendrite/calibration.py`, treat `propagated_saturation is True` or `saturation_reason` as a suppression input independent of the top-level flag. With `baseline_saturation=True` and no calibration, keep `quality_flags=None`, withhold physical units, and null morphology/density fields in both API and report. Pin precedence as direct-threshold > inherited > none and test the three states.
- D40 (ENG-3): Both `validation/core_fixes/rerun_core_checks.py` and `validation/anchor_expansion/run_expanded_validation.py` must compute a first-pass baseline, call the shared derivation helper, and pass the derived label explicitly to every variant including baseline. Record `baseline_saturation_derived` and `saturation_reason` per image; assert every known-saturated baseline derives `True` and fail loudly on mismatch; mark `--from-measurements` summaries `propagation_fix_validated: false`. Add a fixture/harness self-check proving the five previously unflagged variants now carry `merged_saturated` while a non-saturated Gaussian control stays unflagged.
- D41 (ENG-4): Validate `baseline_saturation` by identity (`None`, `True`, `False`) before `load_image`; `0`, `1`, `"true"`, `np.bool_(True)` and all other values raise `TypeError` with no coercion. Strip the keyword from settings and every `overrides` recording. The single message must carry operation, bounded value repr (~120 chars), allowed values, safe first-line fix and stable code `BASELINE_SATURATION_INVALID` with an `API.md` anchor; no fourth top-level flag and no new API error class. Table-test invalid values with patched `load_image`, assert all five message fields, and verify that an HTTP field returns documented `invalid_settings` rather than being accepted.
- D42 (ENG-5): Add a deterministic point-count checker in `validation/review/make_review_package.py` that validates reviewer/date and integer counts for Al–Cu IDs 1–5, rejects `total <= 0` and `dendritic > total`, computes `expert_area_fraction_error_pct`, excludes `validation_saturated=true` and gated `product_quality_flags`, and writes `anchor_error.json` with `status: measured|unmeasured`, `n_rows`, median and exclusion counts. Unit-test zero/missing totals, non-numeric cells, gated-row exclusion, non-anchor IDs and a complete ID 1–5 set; reviewer naming stays an external blocker.
- D43 (ENG-6): Add a read-only `mask_signoff_status(output_dir)` helper in `validation/mask_metrics/evaluate_masks.py` (or its test module) that parses `summary.json`/`measurements.csv` and blocks sign-off on any pair `error`, blank/non-finite `dice`, `iou`, `boundary_mean_px` or `area_fraction_relative_error`, `pairs_evaluated != pairs_total`, `pairs_within_tolerance != pairs_total`, or any row not flagged `within_tolerance`. Test 8-clean, 1-error, 1-missing-metric, 7-evaluated, one out-of-tolerance pair, a summary/row tolerance mismatch and a missing tolerance flag. Do not change `evaluate_masks.py` exit status (D2/D13/D19/D35).
- D44 (ENG-7): Keep the only `0.9` / `feature_count <= 3` derivation and constants in `dendrite/analysis.py` as `derive_baseline_saturation(result)`; call it from `neighbourhood_stability`, `calibration.py`, both validation harnesses and their summary logic. Add a call-site readback/grep-level test proving one production threshold source and no remaining inline derivation in those paths.
- D45 (ENG-8): Define a stable `FINDINGS.md` table row for unstable variants containing image ID, variant, numeric area/count deltas and a named reviewer note; every real-image unstable variant in `summary.json` must have a matching row. Add a fail-closed checker test for a variant with and without its matching row; no acceptance from unlinked prose.
- D46 (ENG-9): Emit the invalid value repr once, truncated to about 120 characters, in the `BASELINE_SATURATION_INVALID` message. Keep the five-step hello world on the synthetic sample without uncertainty; document `include_uncertainty=true` as an opt-in advanced step costing 11 segmentations with a synthetic smoke timing budget in `README.md`/`API.md`. Assert truncation and read back the docs.
- D47 (ENG-10): Add a deterministic frozen-math fixture asserting bit-identical mask, `dendrite_area_fraction`, feature count, widths and spacings for `baseline_saturation=None` before and after the change; no measurement-math edit is accepted without that fixture passing.
<!-- /autoplan-accepted:eng -->

### Decision Audit Trail

<!-- AUTONOMOUS DECISION LOG -->
| # | Phase | Decision | Classification | Principle | Rationale | Rejected |
|---|---|---|---|---|---|---|
| D37 | Eng | Keep `derive_baseline_saturation` in `dendrite/analysis.py`; no `dendrite/quality.py` | User decision | P5, P3 | User selected Original arrangement; fewest moving parts and no new production indirection. | New production module and indirection layer |
| D38 | Eng | Propagate instability detail onto the primary result before gating | Mechanical | P1, P5 | Without the write path the required API/report condition is silently unmet. | Leaving detail inside the stability summary |
| D39 | Eng | Inherit saturation suppression when calibration is absent | Mechanical | P1, P5 | Detail without gating would publish unusable morphology. | Deriving flags only from current variant numbers |
| D40 | Eng | Two-pass harness audit with derived-label evidence and reuse-mode marker | Mechanical | P1, P5 | The five-run fix must be provable, not inferred from a hardcoded set. | --from-measurements validation credit; hardcoded labels |
| D41 | Eng | Identity validation, keyword stripping and five-field bounded error | Mechanical | P5 | Prevents bool-like coercion and log leakage before segmentation. | Coercion, unbounded repr, new error class |
| D42 | Eng | Deterministic point-count checker and `anchor_error.json` | Mechanical | P1, P5 | Stops a hand-edited CSV from producing a false 10% claim. | Manual calculation as acceptance evidence |
| D43 | Eng | Read-only mask signoff helper with unchanged CLI exit | Mechanical | P5 | Makes the documented process gate executable without crossing D2/D13/D19. | CLI exit-code change (D35) |
| D44 | Eng | Single threshold source and shared helper calls | Mechanical | P5 | Removes four threshold homes that could drift from the API rule. | Duplicate derivation in calibration/harnesses |
| D45 | Eng | Machine-linked `FINDINGS.md` justification rows | Mechanical | P5 | Makes the only instability escape hatch auditable. | Unlinked prose |
| D46 | Eng | Bounded error echo and advanced-step cost docs | Mechanical | P5 | Protects logs and keeps the first-run path cheap. | Unbounded repr; uncertainty in hello world |
| D47 | Eng | Frozen-math regression fixture | Mechanical | P1 | Converts the asserted freeze into a verifiable invariant. | Freeze claim without a regression test |

## GSTACK REVIEW REPORT

| Review | Trigger | Why | Runs | Status | Findings |
|--------|---------|-----|------|--------|----------|
| CEO Review | `/plan-ceo-review` via `/autoplan` | Scope & strategy | 1 | ISSUES OPEN | 14 native findings F1–F14; 15 post-review integration rows D20–D34; 3 unresolved |
| Outside Review | Codex CEO + DX + Eng voices | Independent 2nd opinion | 3 | unavailable | No completed external review; model resolver script missing before any Codex call in all three phases |
| Eng Review | `/plan-eng-review` via `/autoplan` | Architecture & tests (required, last) | 1 | ISSUES OPEN | 10 native findings ENG-1–ENG-10 (3 High, 5 Medium, 2 Low); accepted D37–D47; 0 new unresolved |
| Design Review | `/plan-design-review` | UI/UX gaps | 0 | — | Skipped; no UI scope and `web/` owned by another agent |
| DX Review | `/plan-devex-review` via `/autoplan` | Developer experience gaps | 1 | ISSUES OPEN | score: 5/10 → 6/10, TTHW: ~2–5 min → <5 min; 1 CAP4 and 8 CAP6 findings; 2 unresolved |

**OUTSIDE COVERAGE:** Codex CEO, DX and Eng voices were all unavailable: each invocation failed before any Codex call because `scripts/resolve-codex-generation-model.ts` is missing in the installed skills. No clean-review credit and no consensus confirmation were taken from any attempt. All three consensus tables therefore show N/A; the native passes remain valid as single-voice reviews.

**VERDICT:** CEO + DX + ENG ISSUES OPEN — all required review phases are complete; Final Approval Gate required; Outside Voice unavailable. The three Eng High blockers are accepted as D38–D40 and must be implemented before any sign-off claim; D20, D24, D25 and D35 remain taste decisions for the gate.

**UNRESOLVED DECISIONS:**
- Taste at final gate D20: keep `dendrite_area_fraction` with the measurement-only caveat versus rename the metric.
- Taste at final gate D24: keep XCT `HandSeg` as the sign-off mask gate versus downgrade it to a sanity check.
- Taste at final gate D25: defer the user-visible preset failure envelope versus surface it in `web/` (owned by another agent).
- Taste at final gate DX D35: CAP4 mask-gate failure signalled as success; CLI exit-code change conflicts with accepted D2/D13/D19.
- Deferred DX D36: harness agent-ready fix/recovery/trace, analysis-core CLI and parameterized threshold overrides are in `TODOS.md`.
- Prior CEO D5: named domain reviewer and filled `validation/review/annotation_filled.csv` are not available.
- Prior CEO: MDF/XCT `HandSeg` and optical mask acquisition remain external blockers.
- Prior CEO: real-mask Dice/IoU/boundary and Al–Cu area-fraction tolerance outcomes remain unmeasured and must be recorded as pass or documented failure.

## Final Approval Gate

**Status: APPROVED.** Owner reply: `rec` at gate revision 1. Resolved choices: `d1a` (keep `dendrite_area_fraction` with caveat), `d2a` (keep XCT `HandSeg` gate), `d3a` (defer user-visible failure envelope), `d4a` (keep `evaluate_masks.py` exit 0 with a process gate), and `p1a` (approve as-is and proceed to implementation). No plan change was requested. The accepted implementation obligations are D1–D47; external blockers and deferred items remain recorded in `TODOS.md` and are not represented as completed v1 evidence.


