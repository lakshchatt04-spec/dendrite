# Deferred work and sign-off blockers

This file collects deferred scope from the CEO, DX and Eng reviews. It does not
change the v1 acceptance contract in `ACCEPTANCE.md`. Items marked **blocking**
must be resolved before the acceptance table can be signed off; items marked
**deferred** are approved future work and are not required for v1.

## External sign-off blockers (blocking)

- [ ] Name a domain-qualified reviewer. Owner: TBD; date: TBD. Escalate after one bounded acquisition/retry attempt.
- [ ] MDF/XCT `HandSeg` slice/mask pairs were acquired on 2026-12-04 (8 pairs under the gitignored `data/mdf_xct/`), but the measured result is a **documented failure**: 0/8 pairs within tolerance (median Dice 0.100, IoU 0.053, boundary 242.25 px, area-fraction relative error 17.91, i.e. 1791%). Still blocking. The `xct` preset (no background subtraction, `max_fill_hole_px=100`) fixes the area inflation but is also 0/8 (Dice 0.894, IoU 0.808, boundary 51.71 px, area error 0.212); the remaining gap is label completeness and the symmetric boundary metric. `HandSeg_Train/` was enumerated on 2026-12-06 (6 folders, 16 slices each); six sampled train pairs show the same convention (~24 detached components median), so more training labels will not fix the gate. The user chose on 2026-12-06 to keep the symmetric gate unchanged; redefining the metric on annotated support was not approved. Fill `validation/review/annotation_filled.csv` with expert point counts. Owner: TBD; date: TBD.
- [ ] Acquire optical-modality masks; XCT overlap does not prove optical overlap. Owner: TBD; date: TBD.
- [ ] Real-mask Dice/IoU/boundary displacement was measured on 2026-12-04 for the 8 XCT pairs and failed; record the documented failure with a named reviewer and date. Al–Cu point-count area-fraction error remains unmeasured. Never assume a pass. Owner: TBD; date: TBD.
- [ ] Record Gaussian-background and extreme-min-feature-size per-image justifications (image ID, variant, measured delta, reviewer note) in `validation/anchor_expansion/FINDINGS.md` where instability remains. Owner: TBD; date: TBD.

## Conditional follow-up (not approved for v1)

- [ ] Approach B: if and only if neighbourhood instability is the only open criterion after all blocking items are resolved, re-open the threshold/parameter decision with its own evidence and approval. No classifier or measurement-math change is implied.

## Fixed v1 constants (not override points)

These values are intentionally fixed in v1: `dendrite_area_fraction > 0.9` or
`feature_count <= 3` for saturation, 20% feature-count instability, the 11-run
neighbourhood, and the provisional Dice ≥0.85 / IoU ≥0.74 / ≤1 px floors.
Per-image justifications stay in `validation/anchor_expansion/FINDINGS.md`.
Parameterized overrides with provenance and a direct analysis-core CLI are
deferred below.

## Deferred product and validation work

- [ ] Labelled benchmark and domain validation as the defensible moat; recurring competitive-review cadence after release.
- [ ] User-visible validated-preset failure envelope in the UI (the `web/` files are owned by another agent).
- [ ] Trigger for a dendrite/non-dendrite classifier only after pixel-level validation, with its own labelled dataset, operating point and error criteria.
- [ ] Learned-segmentation pilot; guided expert point-count product; research/beta fallback messaging if external data cannot be acquired.
- [ ] Upgrade/migration notes for the `baseline_saturation` keyword and new `quality_detail` keys.
- [ ] Community channel and maintained changelog.

## DX debt (deferred)

- [ ] Analysis-core CLI for direct Python/harness use.
- [ ] Parameterized threshold/justification overrides with provenance; v1 thresholds stay fixed.
- [ ] Agent-ready fix/recovery/trace text in the validation harnesses without changing exit status unless separately approved.
- [ ] DX measurement instrumentation for TTHW and drop-off; no telemetry is added in v1.

## Final-gate taste items (resolved at gate_rev=1)

Owner reply `rec` approved the plan as-is (`p1a`) with these resolved choices:

- [x] D20 (`d1a`): keep `dendrite_area_fraction` and the exact caveat "the
  selected regions look like dendrites under these settings"; no rename.
- [x] D24 (`d2a`): keep XCT `HandSeg` as the sign-off mask gate; optical overlap
  stays an external blocker.
- [x] D25 (`d3a`): defer the user-visible preset failure envelope; `web/` files
  are owned by another agent.
- [x] D35 (`d4a`): keep `evaluate_masks.py` exit 0 with the documented
  read-only `mask_signoff_status` process gate; no CLI exit-code change.

## Recovery placeholders

- [ ] Failed mask pair: acquire or correct the pair, rerun the evaluator once, then escalate to the named owner with date.
- [ ] Missing/zero expert point count: correct the count, rerun the review package/checker once, then escalate to the named owner with date.
