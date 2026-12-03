# Agent handoff — Dendrite merged roadmap

Created 2026-11-26 from a read-only audit of the merged P0–P5 roadmap.
No source, validation, or UI files were changed. Working tree was clean on
`main` tracking `origin/main`.

## 0. Read this first

This repository is in a **sign-off-blocked** state. The acceptance contract is
not signed off, and no agent may manufacture evidence to make it look signed off.

Non-negotiables:

1. Never assume a pass. Every result is **measured pass** or **documented
   failure** with owner and date.
2. Do not relax thresholds. Dice ≥ 0.85, IoU ≥ 0.74, boundary mean ≤ 1 px,
   area-fraction error ≤ 10%, calibration uncertainty ≤ 2% are provisional
   floors/targets until measurement exists (`ACCEPTANCE.md:5-10,105-106`;
   `TODOS.md:20-25`).
3. `python validation/mask_metrics/evaluate_masks.py` must keep exit-0
   behavior (`evaluate_masks.py:514`). Exit 0 is not acceptance.
4. The process gate is the read-only `mask_signoff_status(output_dir)`
   (`evaluate_masks.py:293-423`).
5. XCT HandSeg is the approved pixel-mask sign-off source. Optical-modality
   overlap is a separate external blocker (`TODOS.md:51-52`).
6. Do **not** add a classifier or learned segmentation before labelled
   pixel validation exists.
7. `web/` is owned by another agent (`docs/designs/signoff-first-hardening.md:20`;
   `ACCEPTANCE.md:199,360,453`). Do not edit it as part of this workstream.
8. Do not update `VALIDATION.md` / `ACCEPTANCE.md` with pass claims until the
   underlying evidence exists. If gates fail, record failure + escalation
   owner/date.

## 1. Current state at a glance

| Priority | State |
|---|---|
| P0 | Harnesses built; external evidence missing. Not sign-off-ready. |
| P1 | Almost entirely unimplemented. Needs its own evidence/approval before touching v1 acceptance. |
| P2 | Backend/API are ahead of `web/`; UI work requires the UI owner. |
| P3 | Independent engineering debt; safe to do, but not sign-off evidence. |
| P4 | Correctly deferred / conditional. |
| P5 | **Live exposure found** — see §5. |

## 2. P0 audit snapshot

### Implemented

- `validation/mask_metrics/evaluate_masks.py`
  - pairs slices/masks by normalised stem (`67-100`);
  - computes Dice, IoU, area fraction and relative error (`110-141`);
  - symmetric boundary mean/p95/max (`144-181`);
  - applies provisional criteria as diagnostics (`194-206,217`);
  - writes `measurements.csv` + `summary.json` (`473-508`);
  - always returns 0 (`514`).
- `mask_signoff_status(output_dir)` (`293-423`) is read-only and checks:
  ≥8 pairs (`MIN_SIGNOFF_PAIRS` at `64`), `pairs_evaluated == pairs_total`,
  no pair errors, and numeric `dice`, `iou`, `boundary_mean_px`,
  `area_fraction_relative_error` on every row.
- `validation/review/make_review_package.py`
  - expert point-count checker for Al–Cu IDs 1–5 (`112-225`);
  - requires reviewer + date (`139-142`), positive integers, dendritic ≤ total
    and > 0 (`154-185`);
  - writes `anchor_error.json` (`228-238`).
- Calibration uncertainty is genuinely measured and passing:
  98–291 px bars → 0.34–1.02%, all high confidence
  (`ACCEPTANCE.md:113`; `validation/anchor_expansion/FINDINGS.md:16-17`).

### Missing / blocked externally

- No `data/mdf_xct/`, no tracked `HandSeg` pairs, no
  `validation/mask_metrics/output/`. `validation/mask_metrics/README.md:9-11`
  says no real-image number has been produced.
- No real Dice / IoU / boundary displacement / area-fraction error values.
  Only synthetic tests: `tests/test_mask_metrics.py`,
  `tests/test_signoff_checkers.py`, `tests/test_validation_harnesses.py`.
- `validation/review/annotation_filled.csv` does not exist.
  `validation/review/anchor_error.json:12-30`: `status: unmeasured`,
  `median: null`, `missing_ids: [1,2,3,4,5]`.
- No optical-modality masks. Generated overlays under `validation/review/overlays/`
  are not manual ground truth.
- No spacing/width relative-error reference data found; remains unmeasured.
- `validation/anchor_expansion/FINDINGS.md:103-395` contains a table with
  image ID, variant, area/count delta, reviewer and note, but every row uses
  `pending-domain-reviewer` and the same boilerplate. The harness checks only
  nonblank fields (`validation/propagation_gates.py:330-375`), so this is
  mechanically green but not a domain justification.
- `TODOS.md:10-14` still has `Owner: TBD; date: TBD` for all five blockers.

### Important caveat — open decision

`mask_signoff_status` currently enforces **numeric presence**, not the
provisional floors. `pairs_within_tolerance` is written to `summary.json:495-497`
but is diagnostic only; `mask_signoff_status:402-423` ignores metric values when
returning `signed_off`.

**Decision needed from the human owner:** should the read-only gate also fail
when Dice/IoU/boundary are below floors? If yes, that is a deliberate change to
the current documented process gate and needs approval. Do not silently change
it.

## 3. Exact next actions (in order)

### 3.1 Name the reviewer

Get a name and date from the human owner; write them into `TODOS.md:10-14` and
replace `pending-domain-reviewer` in `FINDINGS.md` with real per-image notes
(image ID, variant, measured area/count delta, reviewer note).

One bounded acquisition/retry attempt, then escalate with owner/date.

### 3.2 Acquire and evaluate XCT HandSeg pairs

Expected default layout (`validation/mask_metrics/README.md:13-26`):

```text
data/mdf_xct/slices/       e.g. 0001.tif
data/mdf_xct/HandSeg/      e.g. 0001_HandSeg.tif
```

Run without `--limit` so `pairs_total` includes every selected pair and the
`pairs_evaluated == pairs_total` gate is meaningful:

```bash
python validation/mask_metrics/evaluate_masks.py \
  --slices data/mdf_xct/slices \
  --masks data/mdf_xct/HandSeg
```

Then check the process gate read-only:

```bash
python -c "import sys, json; sys.path.insert(0, 'validation/mask_metrics'); from evaluate_masks import mask_signoff_status; print(json.dumps(mask_signoff_status('validation/mask_metrics/output'), indent=2))"
```

Record: `pairs_evaluated`, `pairs_total`, medians, `pairs_within_tolerance`,
and each required metric. Write **pass or documented failure**, never an
assumption.

Recovery for a failed pair: acquire/correct pair → rerun evaluator once →
recheck `mask_signoff_status` → escalate with named owner/date if still failing.
Do not change the evaluator's exit-0 behavior.

### 3.3 Fill expert point counts

Create `validation/review/annotation_filled.csv` from
`validation/review/annotation_template.csv` with expert counts for Al–Cu IDs
1–5, plus reviewer name/date. Saturated/gated rows remain excluded.

Then run exactly once:

```bash
python validation/review/make_review_package.py
python -c "import json; print(json.dumps(json.load(open('validation/review/anchor_error.json', encoding='utf-8')), indent=2))"
```

`anchor_error.json` must become `measured` with `missing_ids: []`. If counts are
missing/zero, correct the CSV, rerun once, recheck, then escalate.

Keep the headline 10% area-fraction claim gated: the point-count median is a
descriptive check, not a statistical acceptance test.

### 3.4 Optical modality

Acquire reflected-light optical masks separately. XCT overlap does not prove
optical overlap. Until those masks exist, optical Dice/IoU/boundary stays
**unmeasured**.

### 3.5 Only then update docs

Update `VALIDATION.md` / `ACCEPTANCE.md` with measured outcomes. If any gate
fails, document failure + escalation owner/date. Do not relax thresholds.

Existing harness reruns (optional, for provenance):

```bash
python validation/extract_dataset.py
python validation/calibrate_images.py
python validation/validate_dataset.py
python validation/core_fixes/rerun_core_checks.py
python validation/anchor_expansion/run_expanded_validation.py
python -m unittest discover -s tests -v
```

## 4. Work that can proceed in parallel (not sign-off evidence)

### P1 — needs evidence + approval before changing v1 acceptance

- Physical-unit-aware parameters: no `background_radius_um`,
  `min_feature_size_um2`, `gap_peak_radius_um` exist. Keep px values as
  explicit fallback and record basis in `quality_detail`/reports.
- Opt-in distance-transform watershed split: no watershed code exists;
  validate split counts/spacings against expert annotation before narrowing
  `merged_saturated`.
- `matrix_gap_width` reliability: only basic guards at `analysis.py:626-647`;
  require nearby skeleton/foreground evidence before accepting a peak.
- Voronoi coverage fraction: filtering at `analysis.py:673-694`, but no
  valid-neighbour/total-cores fraction reported (missing in ~3/28 fields).
- Weak-bimodality warning: no `bimodality` key/flag anywhere; Otsu at
  `analysis.py:478-524`.
- Field-to-field sampling / batch mode: `report.py:333-397` handles one
  `AnalysisResult`; the 11-run pass is parameter sensitivity, not field
  sampling (`ACCEPTANCE.md:119`).

### P3 — independent engineering debt

- Gating duplication: `analysis.py:285-338` (`apply_quality_gating`) /
  `363-381` (`gated_dict`) vs `calibration.py:344-402`
  (`gated_metrics`/`gated_features`/`gated_distributions`). API/report use
  `calibration.py` (`server.py:296-298`, `report.py:347`); SDK uses
  `analysis.py`; `report.py:173-188` gates CSV inline. Prefer `calibration.py`
  as single source of truth.
- SDK default: `DEFAULTS["um_per_px"] = 1.0` (`analysis.py:95`) while
  `/api/defaults` also returns `calibration.um_per_px = null`
  (`server.py:426-435`, `calibration.py:75-80`). Move toward `None` /
  "not calibrated".
- CLI: none (`run.py` starts the server only; no `dendrite/__main__.py`).
  `build_report_zip()` exists at `report.py:400-416`.
- ~~Jobs: in-memory `JOBS` dict (`server.py:48-54`); `created_at` unused for
  TTL; eviction at `566-579`.~~ Resolved 2026-12-03: finished jobs now expire
  after `FINISHED_JOB_TTL_SECONDS` (1 h) via `_purge_expired_jobs_locked`;
  queued/running jobs are never purged. Covered by
  `tests/test_server.py::test_finished_jobs_expire_after_retention_window` and
  `::test_running_jobs_are_not_evicted_by_retention`.
- Uncertainty caching: `neighbourhood_stability()` re-runs
  `analyze_image()` for all 11 variants (`analysis.py:1108-1115`); reuse
  background/smoothed/threshold without changing results.
- ~~API docs: `server.py:581-586` returns 429 `too_many_jobs`;
  `API.md:412-425` omits it. No docs/test coverage exists.~~ Resolved
  2026-12-03: `API.md` documents the 429 row and
  `tests/test_server.py::test_too_many_active_jobs_returns_documented_error`
  covers the response and the rejected-job cleanup.
- Migration notes missing for `baseline_saturation`, new `quality_detail`
  keys and any physical-unit parameters (`TODOS.md:35`, `ACCEPTANCE.md:686`).

### P2 — coordinate with UI owner only

Backend already supports calibration inputs, `presets.validated`, quality
flags and `quality_detail` (`API.md:45-64,72-89,320-342`). `web/` exposes
only `um_per_px` (`web/app.js:91-98`), renders nulls as bare `—`
(`172-178,453-472`), has no preset button, no chips/tooltips, no uncertainty
control, and `mock-api.js` lacks calibration/quality fields. User-visible
validated-preset failure envelope remains deferred (`TODOS.md:32,53`).

## 5. P5 — live unauthenticated server

At audit time a listener existed on `0.0.0.0:8000`, PID 40132:

```text
"C:\Users\laksh\AppData\Local\Python\pythoncore-3.14-64\python.exe" run.py --no-open --allow-remote --host 0.0.0.0
```

`run.py:43` explicitly notes the API has no auth. This was **not stopped**
during the read-only audit. Verify before acting:

```powershell
Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -eq 8000 }
Get-CimInstance Win32_Process -Filter "ProcessId = 40132" | Select-Object ProcessId,Name,CommandLine
```

With owner approval:

```powershell
Stop-Process -Id 40132
```

Do not leave it running after viewing.

## 6. Definition of done for sign-off

Sign-off is possible only when all of the following are recorded, with named
reviewer and date:

- ≥8 real XCT HandSeg pairs evaluated; `pairs_evaluated == pairs_total`; no
  pair errors; all four required metrics numeric on every row.
- Real Dice/IoU/boundary displacement values recorded as pass or documented
  failure against the provisional floors.
- `annotation_filled.csv` filled for IDs 1–5; `anchor_error.json` is
  `measured` with `missing_ids: []`; `make_review_package.py` rerun once.
- Optical-modality masks acquired separately, or failure documented.
- `FINDINGS.md` per-image justifications written by the named reviewer.
- `VALIDATION.md` / `ACCEPTANCE.md` updated to match evidence, including any
  escalation for failed gates.

Until then: `status: unmeasured` and `signed_off: false` are the truthful states.
