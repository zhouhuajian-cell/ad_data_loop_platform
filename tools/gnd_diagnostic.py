#!/usr/bin/env python3
"""Sparse real-LiDAR camera depth diagnostic for a GND task frame."""
import json
import os
import sys

import cv2
import numpy as np



from pathlib import Path
import tempfile

from obj_bev_diagnostics import write_bev_diagnostics
from obj_depth_diagnostics import depth_preview
from lidar_depth_core import project_points
from gnd_clip_world import calibration, files_for_clip, read_cloud


def save_layer(out, stem, layer, image):
    target = Path(out) / f"{stem}_{layer}.png"
    with tempfile.NamedTemporaryFile(dir=out, suffix=".png", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        if not cv2.imwrite(str(path), image):
            raise OSError(f"写入诊断图失败 {layer}")
        path.replace(target)
    finally:
        path.unlink(missing_ok=True)


def main(job_dir, stem, out):
    cv2.setNumThreads(1)
    job = Path(job_dir)
    target = Path(out).parent
    target.mkdir(parents=True, exist_ok=True)
    src = json.loads((job / "config.json").read_text())["source"]
    K, D, Tcb = calibration(src)
    imgs, clouds, _ = files_for_clip(src)
    idx = next((i for i, p in enumerate(imgs) if Path(p).stem == stem), None)
    if idx is None:
        raise ValueError("无法匹配同帧相机与 LiDAR")
    xyz = read_cloud(clouds[idx])[:, :3]
    image = cv2.imread(str(imgs[idx]))
    if image is None:
        raise ValueError("原始相机图不可读")
    if len(D):
        image = cv2.undistort(image, K, D)
    h, w = image.shape[:2]
    Tbc = np.linalg.inv(Tcb)
    R, t = Tbc[:3, :3], Tbc[:3, 3]
    uv, z, valid = project_points(xyz, K, R, t)
    ok = valid & (z > .5) & (uv[:, 0] >= 0) & (uv[:, 0] < w-.5) & (uv[:, 1] >= 0) & (uv[:, 1] < h-.5)
    if not ok.any():
        raise ValueError("当前帧无有效投影点")
    u, v = np.rint(uv[ok]).astype(int).T
    real = np.full((h, w), np.inf, np.float32)
    np.minimum.at(real, (v, u), z[ok])
    save_layer(target, stem, "real_depth", depth_preview(real, np.isfinite(real)))
    mask = cv2.imread(str(job / "synthetic_masks" / (stem + ".png")), 0)
    if mask is not None and mask.shape == (h, w):
        save_layer(target, stem, "alpha", mask)
    else:
        mask = None

    manifest = json.loads((job / "trajectory_manifest.json").read_text())
    ground = float(manifest["ground_z"])
    if not np.isfinite(ground):
        raise ValueError("缺少有效地面高度")
    height = xyz[ok, 2] - ground
    closest = z[ok] <= real[v, u] + .01
    fg = np.zeros((h, w), np.uint8)
    elevated = closest & (height > .22) & (height < 2.8)
    fg[v[elevated], u[elevated]] = 255
    save_layer(target, stem, "foreground", fg)

    # Flat ground returns are evidence, not a semantic road classification.
    surface = np.zeros_like(fg)
    flat = closest & (np.abs(height) < .18)
    surface[v[flat], u[flat]] = 1
    write_bev_diagnostics(target, stem, image, xyz, dict(normal=[0, 0, 1], offset=-ground),
                          K, R, t, [], surface, fg, save_diagnostic=save_layer)
    if mask is not None:
        ys, xs = np.where(mask > 0)
        rays = np.linalg.inv(K) @ np.vstack([xs + .5, ys + .5, np.ones(len(xs))])
        with np.errstate(divide="ignore", invalid="ignore"):
            depth = (ground - Tcb[2, 3]) / (Tcb[2, :3] @ rays)
        keep = np.isfinite(depth) & (depth > .05) & (depth < 200)
        sim = np.zeros_like(real)
        sim[ys[keep], xs[keep]] = depth[keep]
        visible = sim > 0
        decision = np.zeros_like(image)
        known = visible & np.isfinite(real)
        decision[visible & ~known] = (71, 206, 250)
        decision[known] = (128, 210, 52)
        # Paint is coplanar with ground. Only nearer elevated returns obstruct it.
        decision[known & (fg > 0) & (real + .35 < sim)] = (100, 100, 244)
        save_layer(target, stem, "occlusion", decision)
        save_layer(target, stem, "sim_depth", depth_preview(sim, visible))
    return len(u)


if __name__ == "__main__":
    try:
        n = main(sys.argv[1], sys.argv[2], sys.argv[3])
        print(json.dumps({"ok": True, "points": n}))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        sys.exit(1)
