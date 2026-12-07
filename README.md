# Dendrite

A local-first web app for measuring dendrite structures in alloy microscopy images.

**Status:** the local web app is implemented and tested end to end with synthetic tests. The API follows [API.md](API.md) v1, including calibration inputs, quality gates, and opt-in per-image neighbourhood uncertainty. Real-image validation now covers 89 images / 479 analyses; see [VALIDATION.md](VALIDATION.md) for results and limits, and [ACCEPTANCE.md](ACCEPTANCE.md) for the measurement-only scope decision, Al–Cu anchor, and provisional error tolerances. Pixel-mask sign-off is still **blocked**: eight real MDF/XCT pairs measure 0/8 within tolerance even after an XCT-specific preset fix, and a named domain reviewer is still outstanding. See [Pixel-mask validation](#pixel-mask-validation-measured-failure) and [XCT_DIAGNOSIS.md](validation/mask_metrics/XCT_DIAGNOSIS.md).

## Purpose

When molten metal solidifies, crystals can grow into branching, tree-like structures called dendrites. Their size, spacing, and shape influence the final material’s strength and reliability. This tool helps researchers measure those structures automatically instead of tracing them by hand.

**Scope for v1:** measurement only. The tool reports morphology for the field the
user selected; it does not classify a micrograph as dendritic or non-dendritic.
Classification is deferred until pixel-labelled data and separate acceptance
criteria are available ([ACCEPTANCE.md](ACCEPTANCE.md)).

## Done looks like

A researcher can:

1. Upload a microstructure image.
2. See dendrites highlighted with clear boundary lines.
3. Read measurements such as:
   - dendrite area fraction versus surrounding material,
   - feature size and shape distributions,
   - branch width and skeleton length,
   - matrix gap width,
   - nearest-core and Voronoi-based dendrite spacing.
4. Download a report containing CSV tables, plots, settings, and an overlay image.

## Proposed architecture

```text
dendrite/
├─ web/                     # Browser UI
│  ├─ index.html            # upload, settings, results, downloads
│  ├─ styles.css
│  └─ app.js                # calls backend, renders preview/metrics/plots
├─ dendrite/                # Python analysis package
│  ├─ analysis.py           # segmentation, skeletonization, measurements
│  ├─ report.py             # CSV, plots, overlay PNG, ZIP report generation
│  └─ sample.py             # synthetic demo/test image generators
├─ tests/
│  └─ test_analysis.py      # synthetic-image correctness checks
├─ run.py                   # single command to launch the app
├─ requirements.txt
└─ README.md
```

## Runtime flow

1. The researcher uploads an image in the browser, or clicks **Try sample**.
2. The browser sends the image and analysis settings to the backend.
3. The backend:
   - normalizes the image and orients polarity so dendrites are bright,
   - estimates and removes uneven background illumination,
   - smooths the corrected image,
   - thresholds with Otsu plus an adjustable offset,
   - fills holes and removes small components,
   - optionally erodes touching dendrites to separate them,
   - labels connected dendrites and extracts Zhang–Suen skeletons,
   - computes area, morphology, branch, gap, and core-spacing metrics.
4. The backend returns a boundary-overlay image, metrics, plots, and generated report files.
5. The researcher reviews the results and downloads the report.

## Literature-backed analysis approach

There is no single universally best segmentation method for all microstructures; a 2024 review notes that similar intensities, overlapping textures, and ambiguous boundaries make generic segmentation unreliable ([Ibrahim et al., 2024](https://doi.org/10.33971/bjes.24.1.6)). For this MVP we therefore use a transparent classical pipeline whose parameters are exposed to the researcher. Deep learning is deferred until representative labelled data are available.

### Segmentation

1. **Polarity orientation.** If dendrites are darker than the matrix, the normalized grayscale image is inverted so dendrites are always bright.
2. **Background flattening.** Uneven illumination is handled before thresholding. Two options are provided:
   - `gaussian`: subtract a blurred background estimate.
   - `rolling_ball`: subtract a morphological opening with a disk-shaped footprint, following the metallography application of Rodrigues & Militzer ([Materials Characterization, 2020](https://doi.org/10.1016/j.matchar.2020.110273)).
   
   This is important because dendrite-specific work has shown that raw global Otsu is unreliable when low-frequency intensity variation is present ([Gawert & Bähr, 2021](https://doi.org/10.3390/ma14112827)).
3. **Smoothing.** A small Gaussian filter suppresses speckle without erasing thin arms.
4. **Thresholding.** Otsu’s method ([Otsu, 1979](https://doi.org/10.1109/TSMC.1979.4310076)) is applied to the corrected image, with an additive offset expressed as a fraction of the corrected intensity range. Otsu performs worse under uneven illumination and noise, which is why flattening and filtering come first ([Xing et al., 2020](https://doi.org/10.1155/2020/5047976)).
5. **Cleanup.** Holes are filled (optionally capped by `max_fill_hole_px`), components smaller than `min_feature_size_px` are removed, and an optional disk erosion separates densely packed arms. Gawert & Bähr used Gaussian filtering, minimum object size, and erosion in their dendrite binarization pipeline.
6. **Skeletonization.** Boundaries are reduced to one-pixel centreline skeletons using Zhang–Suen thinning ([Zhang & Suen, 1984](https://doi.org/10.1145/357994.358023)).

### Exposed parameters

| Parameter | Default | Meaning |
|---|---:|---|
| `polarity` | `bright` | Whether dendrites are brighter or darker than the matrix. |
| `background_method` | `rolling_ball` | `none`, `gaussian`, or `rolling_ball`. |
| `background_radius_px` | `30` | Scale of the background estimate; should be several times the dendrite width. |
| `smoothing_sigma_px` | `1` | Gaussian smoothing sigma. |
| `threshold_offset` | `0.0` | Additive shift as a fraction of corrected intensity range. |
| `min_feature_size_px` | `50` | Drops small components; 50 px follows Gawert & Bähr’s example. |
| `fill_holes` | `true` | Fills enclosed holes in dendrite regions. |
| `max_fill_hole_px` | `0` | Largest enclosed hole to fill, in pixels; `0` fills every hole (unbounded). A positive cap leaves larger enclosed regions (such as matrix cells surrounded by a dendrite network) open. |
| `separation_px` | `0` | Optional erosion radius for touching arms. |
| `connectivity` | `2` | 1 = 4-connectivity, 2 = 8-connectivity. |
| `um_per_px` | `1.0` | Calibration for physical units. |
| `voronoi_dcrit` | `0.12` | Minimum normalized Voronoi ridge length, following Tschopp et al. |

Two named presets wrap these settings. `VALIDATED_PRESET` is the optical
rolling-ball configuration exposed by `/api/defaults`. `XCT_PRESET` targets the
darker XCT slices (`background_method="none"`, `fill_holes=true`,
`max_fill_hole_px=100`); it is a validation diagnostic and does not change the
optical defaults or the frozen default path.

### Measurement outputs

Measurements are reported in separate, clearly named groups.

**Area and composition**

- `dendrite_area_fraction`
- `matrix_area_fraction`
- dendrite area in px² and µm²

Area fraction is reported as an area fraction, not a volume fraction, unless the stereological assumption is stated explicitly. This follows standard quantitative metallography practice such as ASTM E562 and ASTM E1245, summarized by Vander Voort ([Buehler technical note](https://www.buehler.com/assets/solutions/technotes/vol1_issue5.pdf)).

**Feature morphology**

- connected-component area, equivalent diameter, bounding box, centroid, and approximate perimeter
- per-feature core point estimated from the maximum distance-transform value

**Branch morphology**

- skeleton length and branch length density
- endpoint and junction counts
- branch width from distance-transform values along skeleton pixels

**Spacing**

- `matrix_gap_width`: twice the distance-transform value at background medial-axis maxima
- `nearest_core_spacing`: nearest-neighbour distance between dendrite core points
- `voronoi_core_spacing`: local spacing from retained Voronoi neighbours
- `density_pdas_px`: density-based estimate `sqrt(image_area / core_count)`

Spacing is split deliberately. Tschopp et al. showed that Voronoi tessellation of dendrite cores gives useful local primary dendrite arm spacing, with an edge-length threshold around `dcrit = 0.12` in their example ([Metallurgical and Materials Transactions A, 2014](https://doi.org/10.1007/s11661-013-1985-3)). Matrix gap width is not the same quantity as core-to-core spacing, so the two are reported separately.

## Synthetic validation

Tests use generated images with known ground-truth masks and core positions. Segmentation quality is measured with Dice and IoU, matching the validation style used in the segmentation literature. Spacing errors are checked with tolerance-based assertions because manual dendrite-spacing measurements themselves vary substantially between experts.

Planned checks:

1. clean bright dendrites,
2. dark dendrites on bright matrix,
3. uneven illumination with and without background correction,
4. salt-and-pepper noise plus minimum-size cleanup,
5. touching branches with optional erosion,
6. known-width branches,
7. regular and distorted core arrays for spacing,
8. empty image handling.

## Public validation datasets

Dataset sourcing is complete. Raw images are intentionally **not** committed to this repository; they should be downloaded locally and cited by DOI.

### Selected primary dataset: real 2D alloy micrographs

[Dendritic/ Non-Dendritic Micrographs](https://doi.org/10.17632/nyb6mycvfd.1) (Banerjee, 2021) is the main practical dataset for this project.

| Property | Value |
|---|---|
| License | CC BY 4.0 |
| Coverage | 577 micrographs advertised: 133 dendritic, 444 non-dendritic, 21 alloy systems |
| Zip contents observed | 133 dendritic images, 442 non-dendritic images, `Metadata.docx` |
| Formats | JPG and GIF, mostly 368×280 to 800×600 px |
| Imaging | Reflected-light optical microscopy, SEM, and TEM |
| Scale information | `Metadata.docx` gives alloy composition, microscopy method, and scale-bar length in µm for each micrograph; µm/pixel must be derived from the scale bar |
| Pixel ground truth | None; labels are image-level dendritic/non-dendritic only |
| Download size | 111,332,105 bytes (106 MiB) |
| SHA-256 | `262c0d77c9323dad41767be58db548021b4b157ea2bf10d4e376fa98f933f8b7` |

Download:

```bash
curl -L -o dendritic-non-dendritic.zip \
  https://data.mendeley.com/public-api/zip/nyb6mycvfd/download/1
```

Why this one: it is small, openly licensed, realistic, 2D, alloy-specific, and split into dendritic vs non-dendritic folders. It is well suited for visual regression, parameter tuning, negative controls, and testing whether overlays follow real branch boundaries. It is **not** suitable for Dice/IoU benchmarking because it has no pixel masks. Calibration must be handled by using the documented scale-bar length plus a measured scale-bar width in pixels.

### Quantitative backup: manually labelled dendrite slices

[3D Convolutional Neural Networks for Dendrite Segmentation Using Fine-Tuning and Hyperparameter Optimization](https://doi.org/10.18126/cxf3-hrum) (James et al., 2022, Materials Data Facility) is the preferred labelled dataset for numerical segmentation validation.

| Property | Value |
|---|---|
| License | CC BY 4.0 (shown on the MDF dataset page) |
| Material | Al-Zn alloy, X-ray computed tomography during solidification |
| Labels | Manually edited `HandSeg` slices plus larger CNN-generated `SegNet output` labels |
| Useful subset | 112 manually segmented 852×852 z-slices; the associated paper reports 32 held-out test slices |
| Access | MDF/Globus “Get the Data” link; larger and slower than the Mendeley zip |
| Pixel ground truth | Yes, binary dendrite masks |
| Caveat | XCT slices have different contrast/noise from optical metallography; dendrites are darker than the matrix in the published examples, so the `polarity` setting matters |

This dataset is the backup for Dice/IoU and area-fraction validation once a small representative slice/mask pair set has been extracted. The full 3D volumes are not needed for v1.

### Pixel-mask validation (measured failure)

Eight real XCT `HandSeg` test pairs (`c42_ObjT1_z037`–`z044`) were evaluated with
[`validation/mask_metrics/evaluate_masks.py`](validation/mask_metrics/README.md).
The result is a **documented failure, not a pass**: **0/8 pairs are within
tolerance**, so `mask_signoff_status` reports `blocked`.

Evidence record (pass or documented failure, with owner and date):

| Evidence | Date | Result | Owner |
|---|---|---|---|
| Default optical preset, 8 XCT `HandSeg` test pairs | 2026-12-04 | **Documented failure** — 0/8 within tolerance (Dice 0.100, IoU 0.053, boundary 242.25 px, area error 17.91) | TBD |
| `xct` preset (`background_method="none"`, `max_fill_hole_px=100`) | 2026-12-06 | **Documented failure** — 0/8 within tolerance (Dice 0.894, IoU 0.808, boundary 51.71 px, area error 0.212) | TBD |
| `HandSeg_Train` convention check, 6 sampled pairs | 2026-12-06 | Same omission convention as the test labels; more training labels will not lift the symmetric gate | TBD |

Sign-off gate: **blocked**. No threshold was relaxed and no pass is claimed.

Diagnosis and fix status:

1. **The default optical preset is wrong for XCT.** Unbounded `fill_holes`
   filled the enclosed matrix cell — one ~346,000-pixel hole, 48.6% of the
   frame — and `rolling_ball` inflated the area ~5.3×. The default run gave
   median Dice 0.100, IoU 0.053, boundary 242.25 px and area error 17.91
   (1791%).
2. **What was fixed.** A size-capped `max_fill_hole_px` setting (default `0` =
   unbounded, so the frozen default path is bit-identical) and an `XCT_PRESET`
   (`background_method="none"`, `fill_holes=true`, `max_fill_hole_px=100`) were
   added. `evaluate_masks.py --preset xct` selects it; optical defaults are
   unchanged.
3. **Measured after the fix.** Median Dice 0.894, IoU 0.808, boundary 51.71 px
   and area error 0.212 — still **0/8 within tolerance**. Every annotated
   boundary pixel is matched to ~1 px, but ~20 predicted structures per slice
   have no manual counterpart, which drives the symmetric boundary and area
   terms.
4. **Why more labels will not fix it.** The `HandSeg_Train` labels use the same
   convention: six sampled training pairs show the same ~24 detached predicted
   components and the same ~1 px `pred → gt` / ~82 px `gt → pred` split. This is
   the dataset's labelling convention, not a test-split artifact.
5. **What remains.** A named domain reviewer must judge whether the detached
   structures are real dendrites the labels omit, or whether a segmenter trained
   to reproduce the dataset convention is required. The symmetric Dice/IoU/
   boundary/area gates were deliberately kept unchanged rather than redefined
   on the annotated support.

Full numbers, decisions and reproduction commands are in
[`XCT_DIAGNOSIS.md`](validation/mask_metrics/XCT_DIAGNOSIS.md).

### Considered but not selected

- [Implementation of deep learning-based segmentation for quantitative microstructure analysis and 3D reconstruction in aluminum alloys](https://doi.org/10.5281/zenodo.18740450) (CC BY 4.0): directly relevant Al–Fe–Si/Al–Cu LOM and CT figures plus synthetic training data, but the two downloads total about 36.6 GB. Keep as a future deep-learning/phase-2 dataset.
- [Tomoscopic AlGe10 Dendrite Segmentation](https://doi.org/10.5281/zenodo.21397038) (CC BY 4.0): excellent time-resolved Al-Ge tomography with segmented classes, but the segmented series alone is about 619 MB and each raw series is about 8.5 GB.
- [Dendritic Characterization](https://doi.org/10.17632/3fyc9y5zk7.1) (CC BY 4.0): small and topical, but sparse documentation and no clear advantage over the selected datasets.

### How the datasets will be used

1. Continue using synthetic images for exact mask-based unit tests (IoU/Dice, branch width, spacing).
2. Run the Mendeley dendritic images as a visual smoke set and the non-dendritic images as negative controls; record settings and overlays for manual review.
3. Derive `um_per_px` per Mendeley image from `Metadata.docx` plus the image scale bar before reporting physical sizes.
4. Extracted a small MDF `HandSeg` slice/mask subset for quantitative IoU/Dice and area-fraction error checks. The measured result is 0/8 within tolerance; see [Pixel-mask validation](#pixel-mask-validation-measured-failure).
5. Report both pixel metrics and physical-unit metrics; never mix scale-bar-derived calibration with the default `1.0 um/px`.
6. Judge the results against the provisional tolerances and quality gates in [ACCEPTANCE.md](ACCEPTANCE.md); keep classification out of scope until it has its own labelled sign-off set.

## Design decisions

- **Local-first:** runs on the researcher’s machine; images do not need to leave the computer.
- **No heavy web framework:** Python standard-library HTTP server plus static HTML/CSS/JS.
- **Existing scientific stack:** NumPy, SciPy, Pillow, and Matplotlib.
- **Calibration-aware:** accepts µm/pixel so measurements can be physical, not just pixel counts.
- **Adjustable and auditable:** segmentation settings are saved with outputs.
- **Reproducible output:** settings, metrics, CSVs, plots, and overlay PNG are bundled in a report ZIP.
- **Measurement-only:** v1 quantifies morphology; it makes no dendritic/non-dendritic decision ([ACCEPTANCE.md](ACCEPTANCE.md)).
- **Quality-gated:** missing/low-confidence calibration and merged/saturated fields produce flags and withhold untrustworthy values instead of silently reporting them.
- **Validated preset:** `/api/defaults` exposes the morphology settings used in real-image validation; exploratory parameter variants are opt-in sensitivity diagnostics.

## Build steps

1. Initialize this private GitHub repository and push the planning scaffold. ✅
2. Record the literature-backed analysis approach in the README. ✅
3. Implement the analysis core with synthetic-image tests. ✅
4. Implement report generation: summary CSV, per-feature CSV, plots, overlay PNG, and ZIP. ✅
5. Implement the local web server and artifact endpoints. ✅
6. Implement the browser UI. ✅
7. Add run instructions and verify end-to-end with the sample image. ✅
8. Validate calibration, stability, and negative controls on real micrographs. ✅

## Run locally

Requires Python 3.10+ and the packages in `requirements.txt`:

```bash
python -m pip install -r requirements.txt
python run.py
```

`run.py` binds to `127.0.0.1:8000` by default and opens the browser unless
`--no-open` is passed. Use `--host` and `--port` to change the binding. Open
<http://127.0.0.1:8000/> to upload an image or load the synthetic sample, tune
the settings, and download the report ZIP and individual artifacts.

The UI can also be exercised without Python by opening
<http://127.0.0.1:8000/?mock=1>, which activates the in-browser mock API in
`web/mock-api.js`. The Python API contract is documented in [API.md](API.md).

## Getting started (five steps)

**TTHW target:** under 5 minutes from a clean local setup to the first
measurement with the synthetic sample (steps 1–4). This target excludes
external mask/reviewer acquisition and real-image sign-off.

1. Install the local dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

2. Run the zero-data Python hello world. The `baseline_saturation` values below
   are Python/SDK keywords, not HTTP fields:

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
   `analyze_image(image, baseline_saturation=True)`. `None` derives the baseline
   label from the fixed area/count thresholds,
   `False` is a caller-supplied non-saturated label, and `True` propagates
   saturation to every variant. `unstable_feature_count` is absent until the
   opt-in neighbourhood call runs, so `None` above is expected. The printed
   sentence is the required v1 caveat: a measurement means **the selected
   regions look like dendrites under these settings**, not that the alloy is
   classified as dendritic.

3. Start the local server:

   ```bash
   python run.py --no-open
   ```

4. Submit the same synthetic sample through the documented async API, without
   uncertainty:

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

   Do not send `baseline_saturation` as an HTTP part: the documented response is
   `400 invalid_settings`. Read `result.quality_detail` from the completed job;
   the same caveat applies to the API and every generated report.

5. Stop at the measured area fraction and its quality gates. Do not treat the
   hello world as sign-off evidence. Real-image Dice/IoU/boundary checks,
   Al–Cu point counts, optical masks and the named domain reviewer remain
   external blockers recorded in [TODOS.md](TODOS.md).

**Advanced, not part of the five steps:** `include_uncertainty=true` (or
`neighbourhood_stability(..., primary_result=result, baseline_saturation=None)`)
costs 11 segmentations: it re-runs segmentation 11 times. Using the `image` and
`result` from step 2, the 256×256 synthetic smoke timing budget is under 10 s
locally; measure it with:

```python
import time
from dendrite.analysis import neighbourhood_stability

start = time.perf_counter()
summary = neighbourhood_stability(image, primary_result=result, baseline_saturation=None)
print(len(summary["runs"]), round(time.perf_counter() - start, 2))
```

These spread statistics are sensitivity diagnostics, not measurement-error
proof. The fixed v1 thresholds and the deferred parameter overrides are listed
in [API.md](API.md#fixed-v1-constants).

Run the synthetic test suite with:

```bash
python -m unittest discover -s tests -v
```

For real-image validation after downloading the primary dataset, follow
[validation/README.md](validation/README.md). The results and their limits are
summarised in [VALIDATION.md](VALIDATION.md).

## Future extensions

- Local/adaptive or 2D-Otsu segmentation for difficult fields of view.
- Distance-transform watershed splitting of complex connected dendrite clusters.
- Machine-learning core detection or semantic segmentation once labelled data are available, following work such as Wan et al. ([Crystals, 2021](https://doi.org/10.3390/cryst11091060)).
