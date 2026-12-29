# QC3 paired square replay

Run from the merged repository with the original private shape-1229 directory.
Use a trusted training digest for $candidateSha. Run serially.

```powershell
$d = Join-Path $env:LOCALAPPDATA 'TSR-PR/shape-1229'
python -B tools/replay_square_qc3.py $d --weight /opt/ad_mining/tsr_sign.pt --sha256 4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd --output qc3-base.json
python -B tools/replay_square_qc3.py $d --weight /data/models/tsr_sign_global/runs/qc-square-20261229/best.pt --sha256 $candidateSha --output qc3-replay.json
```

The selected jobs from replay570.json and multi-platform.json are pinned by
canonical JSON digest including order and RC10M scores. Changing metadata
requires a new audit. Each replay checks original SHA, JPEG95 SHA, render
box and pixel outcome before accepting results. RC10M is reused only for the
same delivery. The script never runs RC10M. Existing outputs are refused.

The interpreter receives the historical launcher, trial, v2 replay and local
square modules via stdin. It depends on the installed renderer, QC modules,
training_lease and CUDA. RPC discovery is disabled and Python socket connects
are denied during inference. Both checkpoints use FP32, crop/wide 960,
full 1280, confidence 0.35, NMS IoU 0.70 and target IoU 0.50.

Join the square-v2d-compatible array by index, attempt, asset and jpeg_sha.
model holds checkpoint metadata. model_check retains even a low-overlap
crop hit. full_frame_check is populated only for a successful rescue.
original repeats the same localization chain on the original frame with
bbox (the rendered box), bypassing only the synthetic pixel gate. Its
location is original for crop/full success, wide for wide rescue, missing
otherwise. These are 250 paired observations of 50 targets. They cannot
establish semantic accuracy or independent holdout performance.

Local CPU simulation with NumPy and OpenCV:

```powershell
python -B -m unittest discover -s tests -p test_replay_square_qc3.py
```
