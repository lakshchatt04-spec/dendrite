# Real-image validation artifacts

Run from the repository root after downloading the Mendeley dataset described
in [README.md](../README.md):

```bash
python validation/extract_dataset.py
python validation/calibrate_images.py
python validation/validate_dataset.py
```

The scripts write:

- `data/metadata.csv`: parsed alloy, microscopy, and scale-bar metadata.
- `data/calibration.csv`: detected scale-bar pixel length and derived µm/pixel.
- `validation/baseline.csv`: one calibrated baseline result per selected image.
- `validation/sensitivity.csv`: baseline plus parameter-variation results.
- `validation/summary.json`: machine-readable aggregate statistics.
- `validation/overlays/`: locally generated overlay PNGs (ignored by git).

The primary dataset has image-level labels only. Results therefore support
calibration, stability, and negative-control checks, not pixel-accuracy claims.
See [VALIDATION.md](../VALIDATION.md) for interpretation and limitations.
