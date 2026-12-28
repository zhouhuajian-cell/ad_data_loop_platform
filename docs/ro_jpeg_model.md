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

## Platform mode

```powershell
python -B tools/ro_jpeg_model.py --platform "$env:LOCALAPPDATA/TSR-PR/shape-1229"
```

This separate mode writes jpeg-platform.json and leaves jpeg-model.json intact.
It retains the same protected single-object render. Independent QC sees the
OpenCV decode and the rendered bbox rounded to one decimal. RC10M sees the
same JPEG bytes decoded by Pillow as RGB then converted to BGR, with the
JPEG digest as its input identity. The source sha remains the join key
alongside index, box and shape. jpeg_sha identifies the composite.

The launcher sends the local rc10m_loop.verify_render function with the replay.
A Linux anonymous memory file supplies its path and an in-process adapter
supplies detections without the production inference cache. The verifier
chooses maximum IoU against the rounded rendered bbox before applying
IoU >= .50 and confidence >= .89. It reports four-decimal IoU and null
confidence below the overlap threshold. Use rc10m for the actual decision.

The platform run reproduced every row's pixel, status, reason, confidence,
rc10m and joint result above. Rendered bbox values were numerically unchanged.
After rounding both runs to four decimals, 197 of 198 IoUs differed.
All 15 RC10M misses met the overlap requirement but missed the score cutoff.
Agreement on this sample does not make the two matching rules interchangeable.
The replay checks one target at a time and does not exercise competition for
a shared detection across multiple rendered targets.
