# RO single-box asset replay

Run from the platform repository with read-only SSH access to the reviewed tools and RO library.

```powershell
python -B -m unittest discover -s tests -p test_ro_multi_asset.py
python -B tools/ro_multi_asset.py "$env:LOCALAPPDATA/TSR-PR/shape-1229"
```

Input is replay570.json. Output multi.json replaces the previous local result after identity checks.
The remote CPU process receives code and input via stdin. Each source SHA is verified.
The first asset and neighbor clipping follow ro_shape_render. Other single-sign RO PNGs
must pass allowed_material and match the inferred shape and triangle orientation.
Order by SHA256 of decoded array shape and bytes, breaking ties by filename.
Keep at most five distinct digests including the baseline. Unknown triangle direction
leaves only the baseline for the renderer to reject. Different resolutions may remain distinct.

Each attempt starts from the original with seed 1229. Protect neighbors before full-frame
JPEG 95 encoding. Codec changes outside the mask are possible. Check the decoded image
against the original with the platform contract and model disabled. Only unchecked
model_unavailable with successful pixel_check counts. Missing metrics indicate gates
that did not run. best is a zero-based attempt index or null. Rank passing candidates by
the minimum normalized clearance across available contour dimensions, fill, edge and
absolute brightness gates using reported rounded values. Ties favor earlier candidates.

Summary columns give scope, candidate limit, boxes, passing boxes, unique passing SHA
and rejected boxes by deepest pixel gate reached (otherwise first reason). Frame counts
require one independently passing box. Joint rendering, model recall, material semantics
and visual review remain unevaluated. Reproduction depends on unchanged server code and assets.

## Replay results

569 boxes used five attempts and one had unknown direction. Across 2,846 attempts,
434 stopped at source, 50 at neighbor protection, 894 at QC and 1,468 passed pixels.

| Scope | Fixed boxes | Multi boxes | Fixed frames | Multi frames |
| --- | ---: | ---: | ---: | ---: |
| All 570 | 249 | 421 | 237 | 393 |
| Primary 198 | 198 | 198 | 190 | 190 |

Gain was 172 boxes (+30.18 percentage points) and 156 unique frames, all outside
primary coverage. Rejections by box for fixed versus multi were Gate1 30/30,
Gate2 90/8, Gate3 101/18, residual bright rim 58/52, unverified face geometry
15/14, neighbor overlap 13/13, neighbor or empty 10/10, undercoverage 2/2,
overgrowth 1/1 and unverified triangle orientation 1/1.
