# Dendrite local API contract (v1)

This is the seam between the browser UI and the Python analysis core. Both sides
build against this document, so either can be developed first.

Base URL in development: `http://127.0.0.1:8000`.

## Conventions

- The server binds to `127.0.0.1` only. No auth, no CORS, no cloud calls.
- All `/api/*` responses are JSON unless the endpoint says otherwise.
- Errors always have this shape:

  ```json
  {"error": {"code": "invalid_settings", "message": "..."}}
  ```

- Analysis is asynchronous: `POST /api/analyze` returns a job ID immediately and
  the UI polls `GET /api/jobs/{id}` until `status` is `complete` or `error`.
- Jobs live in memory only. Restarting the server clears them; download reports
  before restarting. Finished jobs are retained for up to one hour and are then
  evicted on the next request; queued and running jobs are never evicted.
- Completed results carry quality metadata. The server nulls values that cannot
  be trusted (see [Quality gates](#quality-gates)); clients must treat `null` as
  "withheld", never as zero.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Liveness check. |
| `GET` | `/api/defaults` | Analysis settings and their defaults. |
| `GET` | `/api/sample.png?seed=0` | Deterministic synthetic demo image (PNG). |
| `POST` | `/api/analyze` | Start an analysis job (`multipart/form-data`). |
| `GET` | `/api/jobs/{id}` | Job status, result, artifact URLs. |
| `GET` | `/api/jobs/{id}/artifacts/{name}` | One cached report artifact (PNG/CSV/JSON/TXT). |
| `GET` | `/api/jobs/{id}/report` | Download the ZIP report. |
| `GET` | `/` and `/styles.css`, `/app.js`, ... | Static UI files from `web/`. |

### `GET /api/health`

```json
{"status": "ok", "version": 1}
```

### `GET /api/defaults`

```json
{
  "version": 1,
  "defaults": {"polarity": "bright", "um_per_px": 1.0, "...": "..."},
  "default_preset": "validated",
  "presets": {"validated": {"background_method": "rolling_ball", "...": "..."}},
  "calibration": {
    "um_per_px": null,
    "scale_bar_px": null,
    "scale_bar_confidence": "none",
    "bar_masked": false
  }
}
```

The UI owns the labels, help text, and control types; the server owns the values.
`um_per_px` has no trustworthy default: physical units are withheld until a
high-confidence scale bar is supplied.

The `validated` preset is the morphology setting set held constant in the
post-fix and expanded real-image runs. It deliberately omits `polarity` and
calibration: polarity follows the imaging modality and physical units follow the
per-image scale bar. `background_gaussian`, `background_none` and extreme
minimum-feature sizes are exploratory variants, not part of this preset.

### `POST /api/analyze`

`multipart/form-data` with these parts:

| Part | Type | Required | Notes |
| --- | --- | --- | --- |
| `image` | file | yes | PNG/JPEG/TIFF/BMP. Max 30 MB by default. |
| `settings` | JSON text | no | Object whose keys are a subset of `/api/defaults`. Omitted keys use defaults. |
| `source_name` | text | no | Used for the report filename. Defaults to `image`. |
| `scale_bar_px` | text (number) | no | Measured scale-bar length in pixels. |
| `scale_bar_confidence` | text | no | `high`, `low`, or `none` (case-insensitive). |
| `bar_masked` | text (boolean) | no | `true`/`false`, also `1`/`0` or `yes`/`no`. |
| `include_uncertainty` | text (boolean) | no | `true`/`false` (also `1`/`0`, `yes`/`no`, `on`/`off`). Opt in to the parameter-neighbourhood uncertainty run; default `false`. |

The three calibration parts may also appear as keys in the JSON `settings`
object; dedicated form parts win when both are present. Invalid calibration
values return `400 invalid_calibration`, and an invalid `include_uncertainty`
value returns `400 invalid_request`.

Example settings part:

```json
{"polarity": "dark", "background_method": "gaussian", "um_per_px": 0.65}
```

Example calibration parts (send as separate multipart text fields):

```text
scale_bar_px=275
scale_bar_confidence=high
bar_masked=true
```

To add the optional per-image sensitivity analysis, also send:

```text
include_uncertainty=true
```

Response `202`:

```json
{"job_id": "9f2c...", "status": "queued", "status_url": "/api/jobs/9f2c...", "poll_ms": 400}
```

Validation errors (missing image, undecodable image, malformed JSON, bad
settings, oversized upload) return `4xx` immediately. Unexpected failures during
analysis appear as a terminal `error` status on the job with code
`internal_error`.

### `GET /api/jobs/{id}`

While running:

```json
{
  "job_id": "9f2c...",
  "status": "running",
  "created_at": "2026-11-23T10:12:00Z",
  "error": null,
  "image": null,
  "result": null,
  "artifacts": null,
  "report_url": null
}
```

Terminal `error`:

```json
{"job_id": "...", "status": "error", "error": {"code": "invalid_image", "message": "..."}}
```

Complete:

```json
{
  "job_id": "9f2c...",
  "status": "complete",
  "error": null,
  "image": {"name": "sample.png", "width": 320, "height": 256, "bytes": 54210},
  "result": {
    "metrics": {
      "dendrite_area_fraction": 0.198,
      "feature_count": 3,
      "branch_width": {"mean_px": 6.0, "median_px": 6.0, "...": "..."},
      "...": "..."
    },
    "features": [{"label": 1, "area_um2": 120.5, "...": "..."}],
    "distributions": {"branch_width_px": [6.0, "..."]},
    "settings": {"polarity": "bright", "...": "..."},
    "otsu_threshold": 0.31,
    "applied_threshold": 0.31,
    "quality_flags": ["bar_contamination"],
    "calibration_uncertainty_pct": 0.36,
    "quality_detail": {"...": "..."},
    "neighbourhood_uncertainty": null
  },
  "artifacts": {
    "overlay.png": "/api/jobs/9f2c.../artifacts/overlay.png",
    "mask.png": "/api/jobs/9f2c.../artifacts/mask.png",
    "corrected.png": "/api/jobs/9f2c.../artifacts/corrected.png",
    "summary.csv": "/api/jobs/9f2c.../artifacts/summary.csv",
    "features.csv": "/api/jobs/9f2c.../artifacts/features.csv",
    "distributions.csv": "/api/jobs/9f2c.../artifacts/distributions.csv",
    "settings.json": "/api/jobs/9f2c.../artifacts/settings.json",
    "quality.json": "/api/jobs/9f2c.../artifacts/quality.json",
    "uncertainty.json": "/api/jobs/9f2c.../artifacts/uncertainty.json",
    "uncertainty.csv": "/api/jobs/9f2c.../artifacts/uncertainty.csv",
    "README.txt": "/api/jobs/9f2c.../artifacts/README.txt",
    "plots/area_fraction.png": "/api/jobs/9f2c.../artifacts/plots/area_fraction.png",
    "...": "..."
  },
  "report_url": "/api/jobs/9f2c.../report"
}
```

`artifacts` is a flat map of report-relative path to URL. This is the same file
set bundled into the ZIP, so the UI can render plots and tables directly from
one analysis run. `uncertainty.json` and `uncertainty.csv` appear only when
`include_uncertainty=true` was submitted; otherwise `neighbourhood_uncertainty`
is `null`.

### `GET /api/jobs/{id}/report`

Returns `application/zip` with
`Content-Disposition: attachment; filename="<source>_dendrite_report.zip"`.
Before completion this returns `409`.

<a id="quickstart"></a>
## Getting started (five steps)

**TTHW target:** under 5 minutes from clean local setup to the first synthetic
measurement (steps 1–4). External mask/reviewer acquisition and real-image
sign-off are excluded from this target. The five-step path stays on the local
synthetic sample and does not opt into the 11-run neighbourhood.

1. Install dependencies and start the server:

   ```bash
   python -m pip install -r requirements.txt
   python run.py --no-open
   ```

2. Run the Python/SDK hello world with all three `baseline_saturation` labels:

   ```python
   from dendrite.analysis import analyze_image
   from dendrite.sample import synthetic_dendrite_image

   image, _ = synthetic_dendrite_image(shape=(256, 256), seed=0)
   for label in (None, False, True):
       result = analyze_image(image, baseline_saturation=label)
       detail = result.quality_detail
       print(label, result.metrics["dendrite_area_fraction"])
       print("propagated:", detail["propagated_saturation"])
       print("unstable:", detail.get("unstable_feature_count"))

   print("the selected regions look like dendrites under these settings")
   ```

   Explicit forms are `analyze_image(image, baseline_saturation=None)`,
   `analyze_image(image, baseline_saturation=False)` and
   `analyze_image(image, baseline_saturation=True)`.

3. Read the decision table below before choosing a label. `None` derives the
   baseline label, `False` records a caller-labelled non-saturated baseline, and
   `True` propagates saturation. `unstable_feature_count` is absent until
   `neighbourhood_stability(..., primary_result=result, ...)` runs, so `None`
   is expected in step 2. The exact caveat — **the selected regions look like
   dendrites under these settings** — also appears in `README.txt` inside every
   report ZIP; v1 is measurement-only and does not classify the alloy.

4. Submit the synthetic sample through the async HTTP API:

   ```bash
   curl -sS -o sample.png 'http://127.0.0.1:8000/api/sample.png?seed=0'
   JOB=$(curl -sS \
     -F 'image=@sample.png' \
     -F 'settings={"polarity":"bright"}' \
     -F 'include_uncertainty=false' \
     http://127.0.0.1:8000/api/analyze \
     | python -c 'import json,sys; print(json.load(sys.stdin)["job_id"])')
   curl -sS "http://127.0.0.1:8000/api/jobs/$JOB"
   ```

   `baseline_saturation` is a Python/SDK keyword used by
   `neighbourhood_stability` and both validation harnesses. It is not an HTTP
   form field or a `settings` key; submitting it returns the documented
   `400 invalid_settings` error shape.

5. Read `result.quality_detail` from the completed job, including
   `propagated_saturation` and any `unstable_feature_count`, then stop at the
   measured area fraction and its gates. This is not sign-off evidence; see
   [VALIDATION.md](VALIDATION.md) for the process gate and
   [TODOS.md](TODOS.md) for external blockers.

<a id="smoke-timing"></a>
### Advanced step: uncertainty smoke timing

`include_uncertainty=true` costs 11 segmentations and is deliberately excluded
from the five-step hello world. Using the `image` and `result` from step 2, the
256×256 synthetic smoke budget is under 10 s locally:

```python
import time
from dendrite.analysis import neighbourhood_stability

start = time.perf_counter()
summary = neighbourhood_stability(image, primary_result=result, baseline_saturation=None)
print(len(summary["runs"]), round(time.perf_counter() - start, 2))
```

The reported median/IQR and unstable variants are sensitivity diagnostics, not
a calibrated measurement-error estimate. Record the actual local time instead
of treating the budget as a cross-machine acceptance criterion.

<a id="baseline_saturation"></a>
### `baseline_saturation` (Python SDK only)

`analyze_image` accepts an explicit tri-state keyword:

| Value | Meaning |
| --- | --- |
| `None` (default) | No inherited label; existing per-variant area/count thresholds decide saturation. |
| `False` | Caller labelled the baseline non-saturated; existing per-variant thresholds still apply. |
| `True` | Caller labelled the baseline saturated; every variant inherits `merged_saturated` and its gating. |

This is deliberately **not** an HTTP form field or a key in the JSON `settings`
part. Submitting `baseline_saturation` through `/api/analyze` returns
`400 invalid_settings`. Validation harnesses derive the label once from the
first-pass baseline with `derive_baseline_saturation(result)`, then pass it
explicitly to every variant. The keyword is validated before image loading by
identity, so `0`, `1`, `"true"` and `numpy.bool_(True)` are rejected rather than
coerced.

An invalid Python value raises `TypeError` before segmentation. Its message
carries the stable code `BASELINE_SATURATION_INVALID`, the operation, a bounded
(~120 character) repr of the actual value, the allowed values, a safe first-line
fix, and this link (`API.md#baseline_saturation`).

`quality_detail['propagated_saturation']` records an inherited `True` label;
`quality_detail['saturation_reason']` is `direct_threshold`,
`propagated_saturation` or `none`. `quality_detail['unstable_feature_count']`
and its `unstable_feature_count_max_abs_relative_change` companion are written
on the primary result only when the opt-in stability call runs. Both are
diagnostic/gating inputs, never proof of measurement accuracy.

## Quality gates

`result.quality_flags` is a list of strings. Clients should render every flag
they recognise and ignore unknown flags; the list may grow. `quality_detail` is
an opaque diagnostic object for tooltips/logs, not a stable field contract.
`calibration_uncertainty_pct` is the relative edge-reading uncertainty of the
scale bar, `100 / scale_bar_px` (capped at 100%). It is `null` when no usable
bar length was supplied. A low-confidence bar can still carry an uncertainty
estimate; the `calibration_low_confidence` gate independently withholds
physical-unit values.

| Flag | Meaning | Effect on published values |
| --- | --- | --- |
| `merged_saturated` | Area fraction > 0.9 or ≤ 3 features; branches have merged. | `branch_width`, `matrix_gap_width`, `nearest_core_spacing`, `voronoi_core_spacing`, `density_pdas_px`, `density_pdas_um` are nulled in `metrics`, along with matching `features` fields and `distributions` arrays. Report plots show a withheld notice. |
| `bar_contamination` | A detected scale bar was not masked. | Advisory only; measurements may be biased. |
| `calibration_low_confidence` | Calibration is missing, `low`/`none`, or the bar is shorter than 50 px. | Every physical-unit value (`*_um`, `*_um2`, `*_per_um`) in `metrics` and `features` is nulled. Pixel values and dimensionless fractions remain. |

If no high-confidence scale bar is supplied, physical units are withheld even
when no flag is present. Flags emitted by the analysis core are authoritative;
if the installed core does not emit them, the server derives them from the
calibration inputs and the result metrics using the rules above. The same
resolution is used for the API result and every file in the report ZIP, so a
`null` in the API matches a blank cell or withheld plot in the report.

## Parameter-neighbourhood uncertainty

Opting in with `include_uncertainty=true` re-runs segmentation over the declared
parameter neighbourhood — background method/radius, smoothing, threshold offset
and minimum feature size — in addition to the primary analysis. There are 11
runs, so this is deliberately not part of every upload. The result field
`neighbourhood_uncertainty` has this shape (abbreviated):

```json
{
  "baseline_variant": "baseline",
  "runs": [
    {"variant": "baseline", "overrides": {}, "area_fraction": 0.198,
     "feature_count": 12, "quality_flags": [], "calibration_uncertainty_pct": 0.36},
    {"variant": "threshold_-0.05", "overrides": {"threshold_offset": -0.05},
     "...": "..."}
  ],
  "metrics": {
    "area_fraction": {
      "median": 0.201, "q1": 0.19, "q3": 0.215, "min": 0.18, "max": 0.23,
      "max_abs_relative_change": 0.054, "tolerance": 0.10,
      "within_tolerance": true
    },
    "feature_count": {"...": "..."}
  },
  "flag_stability": {
    "merged_saturated": {"runs_flagged": 0, "total_runs": 11, "stable": true},
    "...": "..."
  },
  "unstable_variants": []
}
```

`median`, `q1` and `q3` are the median and interquartile range of each metric
over the 11 runs; `min`/`max` give its range. `max_abs_relative_change` is the
largest relative change from the `baseline` run and is compared with
`tolerance` (0.10 for area fraction, 0.20 for feature count);
`unstable_variants` lists the variant names that exceeded it. These numbers are
**sensitivity diagnostics**, not a confidence interval, a measurement error, or
the probability that a segmentation is wrong.

Quality gating is not applied to the diagnostic runs, so each run carries its
own `quality_flags` and `calibration_uncertainty_pct`; `flag_stability` reports
how often each flag appears across the neighbourhood. `uncertainty.json`
contains this object verbatim, and `uncertainty.csv` flattens it into
`section,name,detail,value` rows for the metadata, summary statistics, flag
stability and per-variant values.

<a id="fixed-v1-constants"></a>
## Fixed v1 constants

These values are intentionally fixed for v1 and are not HTTP or SDK override
points:

- saturation derivation: `dendrite_area_fraction > 0.9` **or**
  `feature_count <= 3`;
- neighbourhood feature-count instability tolerance: 20% relative change;
- parameter neighbourhood: 11 runs including the baseline;
- mask floors pending real labelled measurement: Dice ≥ 0.85, IoU ≥ 0.74 and
  boundary displacement ≤ 1 px;
- calibration target: ≤ 2% relative uncertainty (a ≥50 px high-confidence bar).

Per-image justifications for excluded variants belong in
`validation/anchor_expansion/FINDINGS.md`. Parameterized threshold overrides,
per-image provenance records and a direct analysis-core CLI are deferred to
[TODOS.md](TODOS.md); Dice/IoU floors remain provisional until the XCT
`HandSeg` sign-off run exists.

## Error codes

| HTTP | Code | When |
| --- | --- | --- |
| 400 | `invalid_request` | Missing/invalid multipart parts. |
| 400 | `invalid_settings` | Unknown setting or out-of-range value, including an HTTP `baseline_saturation` attempt. |
| 400 | `invalid_calibration` | Bad scale-bar length, confidence, or mask flag. |
| 400 | `invalid_image` | Upload is missing or not a decodable image. |
| 404 | `not_found` | Unknown job, artifact, or static path. |
| 405 | `method_not_allowed` | Wrong method for a known path. |
| 409 | `not_complete` | Result/report requested before the job finishes. |
| 411 | `length_required` | `POST` without `Content-Length`. |
| 413 | `payload_too_large` | Upload over the size limit. |
| 429 | `too_many_jobs` | Too many analyses are running; try again shortly. |
| 500 | `internal_error` | Unexpected server failure. |

## Frontend development without the backend

`web/index.html?mock=1` loads `web/mock-api.js`, which replaces `fetch` with an
in-browser implementation of these same endpoints and a canned result. Mock
artifacts are data URLs so `<img>` and `<a download>` work without a server.
Every request still goes through `window.DENDRITE_REQUEST` (or `fetch`) in
`app.js`, so switching to the real server is just removing `?mock=1`.

The UI fetches artifact URLs into blob URLs before rendering, so the `artifacts`
map can be consumed with either direct URLs or a fetch-based adapter.

## Run

```bash
pip install -r requirements.txt
python run.py
# or: python run.py --port 8123 --open
```
