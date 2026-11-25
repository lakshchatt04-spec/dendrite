# Expert overlay review package (preparation only)

This directory contains material prepared for the human expert overlay review
(#7). Automation has **not** made the scientific call: it has only assembled
contact sheets and an empty annotation template.

## Contents

- `annotation_template.csv` — one row per selected image with the automated
  measurements and blank expert fields: `expert_is_dendritic`,
  `expert_mask_boundary_ok`, `expert_saturated_agreement`, `expert_notes`,
  `reviewer`, `reviewed_at`.
- `contact_sheets/` — thumbnails of the automated overlays with the image name,
  area fraction, feature count and any flags. `SAT` marks a validation-side
  saturation flag; product flags are appended when present.
- `overlays/` — locally generated full-resolution overlays (ignored by git).

## Protocol for the reviewer

1. Work from the contact sheets, opening the referenced full-resolution
   overlay when a boundary or flag is unclear.
2. Record an independent judgement for each field. Do not treat the folder
   label or the automated area fraction as the answer.
3. State whether the automated mask follows dendrite boundaries, whether the
   field looks dendritic, and whether the saturation flag is appropriate.
4. Save a filled copy as `annotation_filled.csv`; do not overwrite the template.
5. Return notes to the document owner for consolidation into `VALIDATION.md`.
   The validation agent does not interpret the results or sign them off.

## Reproduce

```bash
python validation/anchor_expansion/run_expanded_validation.py --workers 4
python validation/review/make_review_package.py
```
