# Square QC3 offline fine-tune

Run from the repository root in PowerShell on an authorized training session only.
The run directory must be absent. The delivered run already exists. For an independent
repeat change only OUT to a fresh authorized path first. Never remove the original.

```powershell
python -B -m unittest discover -s tests -p test_train_square_qc3.py
Get-Content -Raw tools/train_square_qc3.py | ssh root@10.2.248.34 /opt/ad_mining/venv/bin/python -B -
```

The script uses the v3-ro-20261226 snapshot and its tsr_training_guard.
GPU preflight recorded 0% utilization and 11478 MiB free. The lease covers training
and validation with a 43% allocator cap and a 2500 MiB free-memory stop threshold.
The run used Python 3.8.10, Ultralytics 8.4.130 and Torch 2.4.1+cu121 on a 4070 Ti.
Seed 20261229 fixes sampling. GPU kernels can vary across environments.

## Data audit

Only original selected train JPEGs with matching SHA256 are eligible. The allowlist
uses DE/CZ/SK for fitting and AT for development. Both exclude paths containing
20260916 and panel native/external sha and source_sha. No RO, blind review or
evaluation examples were used for fitting or selection. The baseline's earlier
training history is outside this split guarantee.

| Split | Sources | Collection folders | 35% | 150% | Scenes | Nearby background | Other-class crops |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train | 1029 | 109 | 400 | 597 | 400 | 100 | 200 |
| AT dev | 131 | 16 | 60 | 73 | 60 | 15 | 30 |

Margins are per side relative to the longer dimension, constrained by image edges.
The close-crop quota controls sampling. Each margin is checked independently,
so a wider view can retain a complete neighbor cut by the smaller view.
Background means no intersecting annotation. Missing annotations remain possible.
The seven output IDs retain baseline order. Original selected training labels and
dev labels cover IDs 0 through 4 only. The AP50 vector follows these five IDs.
Signal and crosswalk have no measured AP and may regress.

## Outputs

Under /data/models/tsr_sign_global/runs/qc-square-20261229, best.pt is the
reload-checked candidate. train-sha.txt lists unique training sources only.
sources.json includes both partitions. meta.json records the two model hashes,
parameters and best-checkpoint development results. fit/results.csv tracks epochs.
The mixed crop and scene metrics reflect repeated views of some images and are
unsuitable for estimating independent RO performance or baseline improvement.

Six epochs at 512, batch 4, peak reserved 1504 MiB. Best validation on
238 views with 625 labels yielded precision 0.6285, recall 0.5160,
mAP50 0.5556, mAP50-95 0.4130 and guide AP50 0.6773.

- Baseline SHA256 4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd
- Candidate SHA256 5361405b54d2d0026fc24a72c344a93d120d1f0aeab819ac5c65f25103099bc9
