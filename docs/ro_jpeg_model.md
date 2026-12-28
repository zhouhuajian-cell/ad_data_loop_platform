# RO primary JPEG model replay

Run from the platform repository on the authorized workstation. Check GPU availability first.
The remote process requires the existing training lease locks, frozen RC10M experiment
sources and models, and the offline platform tools. Use a trusted manifest only.

```powershell
python -B -m unittest discover -s tests -p test_ro_jpeg_model.py
ssh root@10.2.248.34 nvidia-smi
python -B tools/ro_jpeg_model.py "$env:LOCALAPPDATA/TSR-PR/shape-1229"
```

The tool filters replay570.json to 198 primary boxes across 190 source hashes.
Each run replaces jpeg-model.json progressively. A nonzero exit may leave a partial
array. No source images or generated JPEGs are saved. Every source is SHA-256 checked.

Each box receives its own render with the first fixed RO asset and neighbor guard
from ro_shape_render. Both checks consume the OpenCV quality-95 JPEG decode.
The independent tsr_engine.check_frame uses the rendered bbox, including its
standard full-frame retry. RC10M uses the manifest box to measure localization
against the original target. Rendered and original coordinates differ for 197 boxes.
After frozen policy selection at cut .001, report the highest confidence among
detections with IoU >= .50, falling back to the highest confidence elsewhere
(zeros for no detection). The same detection must reach confidence .89 and IoU .50.
A render refusal is not_run. Only passed counts toward joint acceptance.

## Observed box counts

All 198 passed pixel checks. Independent QC passed 154 and returned unchecked
for 44 (all no_matching_detection). RC10M passed 183. Joint passes covered
152 boxes in 146 distinct frames with at least one pass.

| Independent QC | RC10M pass | RC10M miss |
| --- | ---: | ---: |
| passed | 152 | 2 |
| unchecked | 31 | 13 |

These are single-object localization checks on a preselected subset.
They do not establish sign identity, simultaneous multi-object quality or
population recall. The offline platform tools and independent model are
environment dependencies. RC10M weights and policy are digest checked.
