# RO fixed-material pixel replay

From the repository root in PowerShell, with the reviewed manifest already in place, run

```powershell
python -B -m unittest discover -s tests -p test_ro_pixel_study.py
python -B tools/ro_pixel_study.py "$env:LOCALAPPDATA/TSR-PR/shape-1229"
```

The second command replaces pixel-study.json beside replay570.json. It streams code and rows over SSH to the reviewed CPU tools environment. It verifies source SHA256 and returns only measurements. The remote tools and materials must remain unchanged for reproducibility. Each array entry retains index, sha, box and shape. Errors before delivery have raw=false and error. For rendered rows before is pre-codec, base is JPEG95, attempt is optional and final selects the successful attempt or base. Summary keys starting with True restrict to primary rows. Counts are boxes and distinct source hashes, transitions are gained and lost hashes.

## Observed replay

570 boxes on 518 frames. All raw labels matched. 100 stopped before pixel checks, including 58 residual bright rims. Of 470 delivered, 248 passed on 236 frames both before and after full-frame OpenCV JPEG quality 95, with zero flips. Primary stayed at 198 boxes on 190 frames. No detector ran. Passing here means unchecked due to model_unavailable after passing the pixel checks.

Of 222 JPEG failures, 30 stopped at contour checks. The remaining 192 split as follows. Gate2 runs first, so the eight joint failures appear in its 91 rejections. Gate3 rejected 101.

| Absolute difference over 38 | Failed | Recovered |
| --- | ---: | ---: |
| Edge only | 83 | 52 |
| Brightness only | 101 | 76 |
| Both | 8 | 4 |

Diagnostics independently measure signed grayscale means using the renderer QC box. Edge compares the 15% inset center to the surrounding ring extending 15% outside. Brightness compares delivered to original with an 8% width inset, minimum two pixels. Across all 222 failures including contour stops, 50 had a larger absolute difference in (38,43]. The unchanged check_frame decides using unrounded values.

## Experiment and limits

Keep all original passes. For Gate2 or Gate3 failures intersect the neighbor-safe changed mask with the input box, restoring source pixels elsewhere. Shift all channels opposite the larger signed discrepancy by 1.25 times its excess over 34, rounded and bounded to 6 through 24. Taper this correction over two pixels at mask edges. Recheck the complete JPEG95 decode once. Reject unsuccessful attempts.

380 boxes on 355 frames passed, gaining 132 boxes and 119 frames with zero lost passes. All 132 gains trimmed some original render margin. Cropping may leave old markings or cut a face. The result combines cropping and exposure changes, so the gain cannot be attributed solely to exposure. Clipping can reduce contrast and 13 gains were within two levels of a threshold. Outside-box preservation applies to experimental edits before encoding. Full-frame lossy JPEG can change pixels elsewhere. Baseline passes retain their original renderer margins. These are independent single-box trials on the same sample used for tuning. They do not establish joint-frame compatibility, visual quality, detector acceptance or deployment readiness.
