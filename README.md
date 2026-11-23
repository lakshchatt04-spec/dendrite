# Dendrite

A local-first web app for measuring dendrite structures in alloy microscopy images.

**Status:** analysis core and report generation implemented and tested; server and UI pending. Dataset sourcing is handled separately.

## Purpose

When molten metal solidifies, crystals can grow into branching, tree-like structures called dendrites. Their size, spacing, and shape influence the final material’s strength and reliability. This tool helps researchers measure those structures automatically instead of tracing them by hand.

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
5. **Cleanup.** Holes are filled, components smaller than `min_feature_size_px` are removed, and an optional disk erosion separates densely packed arms. Gawert & Bähr used Gaussian filtering, minimum object size, and erosion in their dendrite binarization pipeline.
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
| `separation_px` | `0` | Optional erosion radius for touching arms. |
| `connectivity` | `2` | 1 = 4-connectivity, 2 = 8-connectivity. |
| `um_per_px` | `1.0` | Calibration for physical units. |
| `voronoi_dcrit` | `0.12` | Minimum normalized Voronoi ridge length, following Tschopp et al. |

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

## Design decisions

- **Local-first:** runs on the researcher’s machine; images do not need to leave the computer.
- **No heavy web framework:** Python standard-library HTTP server plus static HTML/CSS/JS.
- **Existing scientific stack:** NumPy, SciPy, Pillow, and Matplotlib.
- **Calibration-aware:** accepts µm/pixel so measurements can be physical, not just pixel counts.
- **Adjustable and auditable:** segmentation settings are saved with outputs.
- **Reproducible output:** settings, metrics, CSVs, plots, and overlay PNG are bundled in a report ZIP.

## Build steps

1. Initialize this private GitHub repository and push the planning scaffold. ✅
2. Record the literature-backed analysis approach in the README. ✅
3. Implement the analysis core with synthetic-image tests. ✅
4. Implement report generation: summary CSV, per-feature CSV, plots, overlay PNG, and ZIP. ✅
5. Implement the local web server and artifact endpoints. ⏳
6. Implement the browser UI.
7. Add run instructions and verify end-to-end with the sample image.

## Future extensions

- Local/adaptive or 2D-Otsu segmentation for difficult fields of view.
- Distance-transform watershed splitting of complex connected dendrite clusters.
- Machine-learning core detection or semantic segmentation once labelled data are available, following work such as Wan et al. ([Crystals, 2021](https://doi.org/10.3390/cryst11091060)).
