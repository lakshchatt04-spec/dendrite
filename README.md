# Dendrite

A local-first web app for measuring dendrite structures in alloy microscopy images.

**Status:** planning. No implementation has been started yet.

## Purpose

When molten metal solidifies, crystals can grow into branching, tree-like structures called dendrites. Their size, spacing, and shape influence the final material’s strength and reliability. This tool will help researchers measure those structures automatically instead of tracing them by hand.

## Done looks like

A researcher can:

1. Upload a microstructure image.
2. See dendrites highlighted with clear boundary lines.
3. Read physical measurements such as:
   - dendrite area fraction versus surrounding material,
   - feature size distribution,
   - branch width,
   - branch length density,
   - spacing between neighboring branches.
4. Download a report containing CSV tables and plots.

## Proposed architecture

```text
dendrite/
├─ web/                     # Browser UI
│  ├─ index.html            # upload, settings, results, downloads
│  ├─ styles.css
│  └─ app.js                # calls backend, renders preview/metrics/plots
├─ dendrite/                # Python analysis package
│  ├─ analysis.py           # image loading, segmentation, measurements
│  ├─ report.py             # CSV, plots, ZIP report generation
│  └─ sample.py             # synthetic demo image generator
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
   - normalizes the image,
   - corrects uneven illumination,
   - thresholds the image to separate dendrites from surrounding material,
   - removes small noise and fills gaps,
   - labels each connected dendrite,
   - extracts a centreline/skeleton,
   - computes area fraction, feature sizes, branch widths, branch length, and gap spacing.
4. The backend returns a boundary-overlay image, metrics, plots, and generated report files.
5. The researcher reviews the results and downloads the report.

## Design decisions

- **Local-first:** runs on the researcher’s machine; images do not need to leave the computer.
- **No heavy framework:** Python standard-library HTTP server plus static HTML/CSS/JS.
- **Existing dependencies:** NumPy, SciPy, Pillow, and Matplotlib are already available.
- **Calibration-aware:** accepts µm/pixel so measurements can be physical, not just pixel counts.
- **Adjustable segmentation:** polarity (bright/dark dendrites), smoothing, threshold offset, minimum feature size, and background correction are configurable.
- **Reproducible output:** settings and metrics are saved with CSVs and plots in a report ZIP.

## Build steps

1. Initialize this private GitHub repository and push the planning scaffold.
2. Implement the analysis core with synthetic-image tests.
3. Implement report generation: summary CSV, per-feature CSV, plots, overlay PNG, and ZIP.
4. Implement the local web server and artifact endpoints.
5. Implement the browser UI.
6. Add run instructions and verify end-to-end with the sample image.
