# RO offline shape replay

From the repository root on Windows, with the approved local manifest only, run

```powershell
python -B tools/ro_shape_render.py "$env:LOCALAPPDATA/TSR-PR/shape-1229"
python -B -m unittest discover -s tests -p test_ro_shape_render.py
```

The launcher streams the script and subset.json to one CPU Python process via SSH.
Review remote imports and model hooks again if the tools snapshot changes.
The script checks source SHA-256 before decoding. Each trial starts on the
original frame and uses one fixed RO PNG per hypothesis (see ASSETS), checked
by allowed_material, is_single_sign and _guess_asset_shape. OpenCV uses one
thread. OpenCL and CUDA are disabled. No image files are created.

Local render.json is a flat array in manifest, box and ASSETS order. Join on
sha, original box and shape. Stage records the last successful step.

| stage | meaning |
| --- | --- |
| source | render_sign rejected the hypothesis |
| render | rendering succeeded but neighbor protection left no safe edit or rejected it |
| protected | protected edit reached check_frame but did not clear pixel QC |
| pixel | pixel QC cleared, check_frame returned unchecked / model_unavailable |

All other boxes are sent to render_sign and checked again with protect_neighbors.
QC uses the fitted bbox on a single in-memory edit, before any export encoding.
Both detector getters are disabled in the isolated interpreter. No model,
semantic, multi-edit or final delivery validation is performed. Even a unique
pixel result cannot identify the true shape or establish deployment readiness.
Failures may be specific to the selected asset, including triangle orientation.
The summary counts combinations per box and reasons per trial within zero-hit boxes.
Keep the manifest and results outside version control.
