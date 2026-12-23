"""Training only: associate surveyed paint and junctions with camera observations."""

import json
from pathlib import Path
import numpy as np
import cv2, yaml
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree


def lines(feature):
    geom = feature["geometry"]
    if geom["type"] == "MultiLineString":
        return geom["coordinates"]
    if geom["type"] == "LineString":
        return [geom["coordinates"]]
    return []


def read(p, key):
    return json.loads((p / "geojson" / (key + ".geojson")).read_text("utf-8-sig"))[
        "features"
    ]


def records(p):
    curves = []
    for i, f in enumerate(read(p, "标线标注")):
        for line in lines(f):
            pts = np.asarray(line, dtype=float)
            if len(pts) < 2 or pts.shape[1] != 3:
                continue
            ds = np.r_[0, np.linalg.norm(np.diff(pts, axis=0), axis=1).cumsum()]
            coords = np.linspace(0, ds[-1], int(ds[-1] * 4) + 2)
            curves.append(
                (
                    i,
                    f["properties"]["name"],
                    np.stack([np.interp(coords, ds, v) for v in pts.T], axis=1),
                )
            )
    return curves


def junctions(p, curves):
    tree = cKDTree(np.concatenate([c[2] for c in curves]))
    ids = np.concatenate([np.full(len(pts), i) for i, name, pts in curves])
    for key in ["分岔点和汇入点", "虚实变化点"]:
        for f in read(p, key):
            q = f["geometry"]["coordinates"]
            if f["geometry"]["type"] != "Point" or len(q) != 3:
                continue
            near = sorted(set(map(int, ids[tree.query_ball_point(q, 0.8)])))
            yield dict(kind=f["properties"]["pt_type"].strip(), xyz=q, nearby_ids=near)


class Camera:
    @classmethod
    def for_scoring(cls, p):
        # Keep training defaults unchanged. The legacy sensor pair may be
        # used only if its dated calibration actually exists.
        legacy = (p / "parameter_yaml_bodypose").is_dir() or any(
            (p / "parameter_yaml").glob("*/extrinsic/lidar-1_to_camera-1.yaml")
        )
        return cls(p, allow_dated_lidar=True, use_sensor_manifest=not legacy)

    def __init__(self, p, *, allow_dated_lidar=False, use_sensor_manifest=False):
        self.pose = np.loadtxt(next((p / "pose_opt").glob("*.txt")), delimiter=",")
        d = p / "parameter_yaml_bodypose"
        camera, lidar = "camera-1", "lidar-1"
        if use_sensor_manifest:
            candidates = list((p / "parameter_yaml").glob("*/sensors_used.yaml"))
            if len(candidates) != 1:
                raise ValueError("ambiguous sensor manifest")
            d = candidates[0].parent
            sensors = yaml.safe_load(candidates[0].read_text())["sensors"]
            camera, lidar = [
                sensors[k].split(",")[0].strip() for k in ("front", "lidar")
            ]
            if (camera, lidar) != ("camera-7", "lidar-2"):
                raise ValueError("unverified sensor pair")
        elif allow_dated_lidar and not d.is_dir():
            candidates = list(
                (p / "parameter_yaml").glob("*/extrinsic/lidar-1_to_camera-1.yaml")
            )
            if len(candidates) != 1:
                raise ValueError("ambiguous or missing dated calibration")
            d = candidates[0].parent.parent
            # Legacy poses use LiDAR +Y forward. Check against travel before projecting.
            delta = np.diff(self.pose[:, 1:4], axis=0)
            moving = np.linalg.norm(delta, axis=1) > 0.25
            if moving.sum() < 5:
                raise ValueError("insufficient translation")
            local = (
                Rotation.from_quat(self.pose[:-1, 4:8][moving])
                .inv()
                .apply(delta[moving])
            )
            if np.median(local[:, 1] / np.linalg.norm(local, axis=1)) < 0.95:
                raise ValueError("pose and LiDAR axes disagree")
        params = yaml.safe_load((d / "intrinsic" / (camera + ".yaml")).read_text())
        self.K = np.array(params["intrinsic"])
        self.D = np.array(params["distortion"])
        self.w, self.h = params["width"], params["height"]
        self.T = np.array(
            yaml.safe_load((d / "extrinsic" / f"{lidar}_to_{camera}.yaml").read_text())[
                "transformation"
            ]
        )
        if use_sensor_manifest:
            delta = np.diff(self.pose[:, 1:4], axis=0)
            moving = np.linalg.norm(delta, axis=1) > 0.25
            if moving.sum() < 5:
                raise ValueError("insufficient camera motion")
            local = (
                Rotation.from_quat(self.pose[:-1, 4:8][moving])
                .inv()
                .apply(delta[moving])
            )
            if (
                np.median((local @ self.T[2, :3]) / np.linalg.norm(local, axis=1))
                < 0.95
            ):
                raise ValueError("pose disagrees with camera forward axis")

    def project(self, xyz, row):
        camera = (xyz - row[1:4]) @ Rotation.from_quat(row[4:8]).as_matrix() @ self.T[
            :3, :3
        ].T + self.T[:3, 3]
        visible = (
            (camera[:, 2] > 4)
            & (camera[:, 2] < 45)
            & (abs(camera[:, 0]) < camera[:, 2])
            & (abs(camera[:, 1]) < camera[:, 2] * 0.65)
        )
        idx = np.flatnonzero(visible)
        if not len(idx):
            return idx, np.empty((0, 2), int)
        uv = cv2.projectPoints(camera[idx], np.zeros(3), np.zeros(3), self.K, self.D)[
            0
        ].reshape(-1, 2)
        ok = (
            (uv[:, 0] >= 6)
            & (uv[:, 0] < self.w - 6)
            & (uv[:, 1] > self.h * 0.42)
            & (uv[:, 1] < self.h * 0.9)
        )
        return idx[ok], np.rint(uv[ok]).astype(int)
