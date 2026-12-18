#!/usr/bin/env python3
"""Sparse real-LiDAR camera depth diagnostic for a GND task frame."""
import json
import os
import sys

import cv2
import numpy as np

from gnd_clip_world import calibration, files_for_clip, read_cloud


COLORS = np.array([[0, 175, 255], [84, 225, 244], [133, 210, 52],
                   [207, 188, 38], [248, 121, 124]], dtype=np.uint8)


def main(job_dir, stem, out):
    cfg = json.load(open(os.path.join(job_dir, "config.json"), encoding="utf-8"))
    src = cfg["source"]
    K, _, Tcb = calibration(src)
    imgs, clouds, _ = files_for_clip(src)
    idx = None
    ad = os.path.join(job_dir, "annotations", stem + ".json")
    if os.path.isfile(ad):
        idx = json.load(open(ad, encoding="utf-8")).get("index")
    if not isinstance(idx, int) or not (0 <= idx < len(imgs)):
        for i, im in enumerate(imgs):
            if os.path.splitext(os.path.basename(im))[0] == stem:
                idx = i
                break
    if not isinstance(idx, int) or not (0 <= idx < len(clouds)):
        raise ValueError("找不到该帧对应 LiDAR")
    xyz = read_cloud(clouds[idx])[:, :3]
    pc = np.c_[xyz, np.ones(len(xyz))] @ np.linalg.inv(Tcb).T
    z = pc[:, 2]
    m = z > 0.5
    pc, z = pc[m], z[m]
    uv = (pc[:, :3] @ K.T)
    uv = uv[:, :2] / uv[:, 2:3]
    img = cv2.imread(os.path.join(job_dir, stem + "_gnd.jpg"))
    if img is None:
        raise ValueError("GND 仿真帧不存在")
    h, w = img.shape[:2]
    u = np.rint(uv[:, 0]).astype(np.int64)
    v = np.rint(uv[:, 1]).astype(np.int64)
    ok = (u >= 0) & (u < w) & (v >= 0) & (v < h)
    u, v, z = u[ok], v[ok], z[ok]
    canvas = np.zeros((h, w, 3), dtype=np.uint8)
    if len(z):
        cols = COLORS[np.digitize(z, [10, 20, 40, 80])]
        # far-to-near so near LiDAR points win on overlap
        order = np.argsort(-z)
        canvas[v[order], u[order]] = cols[order]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if not cv2.imwrite(out, canvas):
        raise OSError("写入深度图失败")
    # Simulated depth: only visible synthetic-marking pixels, depth from the
    # road ground plane intersected with each camera ray (world-fixed pose).
    sim_path = out.replace("_real_depth.png", "_sim_depth.png")
    sm = cv2.imread(os.path.join(job_dir, "synthetic_masks", stem + ".png"), 0)
    try:
        if sm is not None and sm.shape == (h, w):
            manifest = json.load(open(os.path.join(job_dir, "trajectory_manifest.json"), encoding="utf-8"))
            ground = float(manifest["ground_z"])
            ys, xs = np.where(sm > 0)
            rays = np.linalg.inv(K) @ np.vstack([xs + 0.5, ys + 0.5, np.ones(len(xs))])
            d_body = Tcb[:3, :3] @ rays
            # Ground plane is expressed in the current body/LiDAR frame;
            # KISS-ICP poses are not required for a road-surface ray cast.
            C_w = Tcb[:3, 3]
            d_w = d_body
            with np.errstate(divide="ignore", invalid="ignore"):
                s = (ground - C_w[2]) / d_w[2]
                # d_cam ray has z=1, so the ray parameter s is camera depth.
                depth = s
            ok2 = (s > 0) & np.isfinite(depth) & (depth > 0.05)
            sim = np.zeros((h, w, 3), dtype=np.uint8)
            if ok2.any():
                sim[ys[ok2], xs[ok2]] = COLORS[np.digitize(depth[ok2], [10, 20, 40, 80])]
            cv2.imwrite(sim_path, sim)
    except Exception:
        # Simulated depth is optional when pose/ground/mask is unavailable.
        pass
    return len(z)


if __name__ == "__main__":
    try:
        n = main(sys.argv[1], sys.argv[2], sys.argv[3])
        print(json.dumps({"ok": True, "points": n}))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        sys.exit(1)
