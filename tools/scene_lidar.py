"""On-demand physical LiDAR & ego-odometry fusion for scene mining.

Strictly uses raw point clouds (.bin/.las), camera-LiDAR calibration, and ego pose/odometry.
NEVER reads human <LabelInfo> 3D GT annotations, preserving 100% generalization to unannotated cars.
"""
import bisect
import hashlib
import json
import tempfile
import math
import os
from pathlib import Path
import xml.etree.ElementTree as ET

import cv2
import numpy as np

if __package__:
    from .lidar_depth_core import load_points
else:
    from lidar_depth_core import load_points

VULNERABLE = {"person", "bicycle", "motorcycle", "rider", "electric scooter", "dog"}


def enabled():
    return os.getenv("SCENE_DISABLE_LIDAR", "0") != "1"


def has_lidar(clip):
    if not enabled():
        return False
    le = (clip.get("context") or {}).get("lidar_events") or {}
    if le.get("camera_object_ranges") or le.get("ego_speed_mps") or le.get("ego_geometry"):
        return True
    src = clip.get("sensor_source") or {}
    root = src.get("sensor_root")
    return bool(root and (Path(root) / "lidar_hs_pandar128_topmiddle").is_dir())


def ego_speeds(clip):
    if not enabled():
        return []
    le = (clip.get("context") or {}).get("lidar_events") or {}
    return list(le.get("ego_speed_mps") or [])


def _read_las_xyz(path):
    import laspy
    las = laspy.read(str(path))
    return np.column_stack((las.x, las.y, las.z)).astype(np.float64)


def _load_xyz(path):
    p = str(path)
    if p.lower().endswith(".bin"):
        with open(p, "rb") as f:
            raw = f.read()
        n = int.from_bytes(raw[:4], "little")
        pts = np.frombuffer(raw[4:4 + n * 16], dtype=np.float32).reshape(n, 4)[:, :3].astype(np.float64)
    else:
        pts = _read_las_xyz(p)
    return pts[np.isfinite(pts).all(axis=1)]


def _sensor_index(clip):
    cached = clip.get("_lidar_index")
    if cached is not None:
        return cached
    src = clip.get("sensor_source") or {}
    root_str = src.get("sensor_root")
    paths = src.get("frame_paths") or [f.get("path", "") for f in clip.get("frames", [])]
    times = src.get("frame_timestamps") or clip.get("times") or []
    if not enabled() or not root_str or len(paths) < 2:
        clip["_lidar_index"] = False
        return False
    root = Path(root_str)
    cloud_dir = root / "lidar_hs_pandar128_topmiddle"
    if not cloud_dir.is_dir():
        clip["_lidar_index"] = False
        return False
    try:
        clouds = sorted(
            (float(p.stem), p)
            for p in cloud_dir.iterdir()
            if p.is_file() and p.suffix.lower() in (".bin", ".las")
        )
    except ValueError:
        clip["_lidar_index"] = False
        return False
    if not clouds:
        clip["_lidar_index"] = False
        return False

    # Load camera-LiDAR calibration (from parameter_yaml or CaptureInfo/Lidar2CamParam ONLY).
    K = D = rvec = tvec = R = None
    xml_dir = root / "label_lidar_hs_pandar128_topmiddle"
    if xml_dir.is_dir():
        for fp in paths[:5]:
            xp = xml_dir / (Path(fp).stem + ".xml")
            if not xp.is_file():
                continue
            try:
                node = ET.parse(str(xp)).getroot()
                cal = node.find("./CaptureInfo/Lidar2CamParam/cam_st_x2f_front")
                if cal is None or cal.get("validFlag") != "1":
                    continue
                K = np.array([float(cal.findtext("intrinsic_matrix" + str(k))) for k in range(9)], dtype=np.float64).reshape(3, 3)
                rvec = np.array([float(cal.findtext("rotation_vector" + str(k))) for k in range(3)], dtype=np.float64).reshape(3, 1)
                tvec = np.array([float(cal.findtext("translation_vector" + str(k))) for k in range(3)], dtype=np.float64).reshape(3, 1)
                D = np.array([float(cal.findtext("distortion_coeffs" + str(k)) or 0.0) for k in range(8)], dtype=np.float64)
                R, _ = cv2.Rodrigues(rvec)
                break
            except Exception:
                continue
    if K is None:
        try:
            if __package__:
                from .gnd_clip_world import calibration
            else:
                from gnd_clip_world import calibration
            K, D, cam_to_body = calibration(str(root))
            body_to_cam = np.linalg.inv(cam_to_body)
            R = body_to_cam[:3, :3]
            rvec, _ = cv2.Rodrigues(R)
            tvec = body_to_cam[:3, 3].reshape(3, 1)
        except Exception:
            clip["_lidar_index"] = False
            return False

    # Resolve original camera calibration pixel size from principal point (avoids SMB JPEG header open).
    im_w = 1920.0 if K[0, 2] > 720 else 1280.0
    im_h = 1080.0 if K[1, 2] > 420 else 720.0
    if not (850 <= K[0, 2] <= 1050 and 480 <= K[1, 2] <= 600) and paths and os.path.isfile(paths[0]):
        try:
            from PIL import Image
            with Image.open(paths[0]) as im:
                im_w, im_h = float(im.size[0]), float(im.size[1])
        except Exception:
            pass

    cloud_ts = [t for t, _ in clouds]
    frame_map = {}
    for idx, fp in enumerate(paths):
        try:
            ts = float(times[idx]) if idx < len(times) else float(Path(fp).stem)
        except ValueError:
            continue
        pos = bisect.bisect_left(cloud_ts, ts)
        cands = [j for j in (pos - 1, pos) if 0 <= j < len(clouds)]
        if not cands:
            continue
        best_j = min(cands, key=lambda j: abs(cloud_ts[j] - ts))
        if abs(cloud_ts[best_j] - ts) <= 0.055:
            xp = xml_dir / (Path(fp).stem + ".xml") if xml_dir.is_dir() else None
            frame_map[idx] = (ts, clouds[best_j][1], xp if (xp and xp.is_file()) else None)

    info = dict(K=K, D=D, rvec=rvec, tvec=tvec, R=R, im_w=im_w, im_h=im_h, frames=frame_map)
    clip["_lidar_index"] = info
    return info


def _read_ego_pose(xml_path):
    """Read ONLY CaptureInfo/EgoPoseParam (odometry/GNSS-INS), never LabelInfo."""
    if not xml_path:
        return None
    try:
        node = ET.parse(str(xml_path)).getroot()
        pose = node.find("./CaptureInfo/EgoPoseParam")
        if pose is None or pose.get("validFlag") != "1":
            return None
        wx = float(pose.findtext("wx"))
        wy = float(pose.findtext("wy"))
        wz = float(pose.findtext("wz"))
        yaw = float(pose.findtext("yaw"))
        roll = float(pose.findtext("roll") or 0.0)
        if not all(math.isfinite(v) for v in (wx, wy, wz, yaw)):
            return None
        # When Euler decomposition uses the roll≈±pi, pitch≈±pi branch (e.g. HS5002/E5001),
        # raw Euler yaw is reflected: true heading in XY is (pi - yaw).
        if math.isfinite(roll) and abs(roll) > 2.2:
            yaw = math.atan2(math.sin(math.pi - yaw), math.cos(math.pi - yaw))
        return (wx, wy, wz, yaw)
    except Exception:
        return None


def _refine_poses_heading(poses):
    """Derive gimbal-free true world heading from ego XY trajectory whenever ego is moving."""
    if len(poses) < 2:
        return
    keys = sorted(poses)
    pts = [(k, poses[k][0], poses[k][1]) for k in keys]
    for idx, (k, ts, (wx, wy, wz, yaw)) in enumerate(pts):
        best_heading = None
        for span in (1, 2, len(pts) - 1):
            j0 = max(0, idx - span)
            j1 = min(len(pts) - 1, idx + span)
            if j1 > j0:
                dx = pts[j1][2][0] - pts[j0][2][0]
                dy = pts[j1][2][1] - pts[j0][2][1]
                if math.hypot(dx, dy) >= 0.45:
                    best_heading = math.atan2(dy, dx)
                    break
        if best_heading is not None:
            poses[k] = (ts, (wx, wy, wz, best_heading))


from functools import lru_cache


@lru_cache(maxsize=1)
def _cache_root():
    root = Path("/opt/ue5_releases/lidar-cache-20261230/ranges")
    try:
        if os.name != "posix" or not root.is_dir() or root.resolve() != root:
            return None
        st = root.stat()
        if st.st_uid != os.geteuid() or st.st_mode & 0o077:
            return None
        dev = "%d:%d" % (os.major(st.st_dev), os.minor(st.st_dev))
        with open("/proc/self/mountinfo") as mounts:
            if any(line.split()[2] == dev and line.split(" - ")[1].split()[0] in ("ext4","xfs")
                   for line in mounts):
                return root
    except (OSError, ValueError, IndexError):
        pass
    return None


_FIELDS = ("range_m","x_m","y_m","z_m","lidar_points")


def _range_key(clip, i, info, cloud, dets):
    root = _cache_root()
    if root is None:
        return None
    try:
        image = clip["frames"][i].get("source_sha256")
        if not image or any("x_m" in d or "range_m" in d for d in dets):
            return None
        st = cloud.stat()
        key = [2, image, clip["source_hash"], str(cloud), st.st_size, st.st_mtime_ns,
               info["im_w"], info["im_h"],
               [np.asarray(info[k]).tolist() for k in ("K","D","rvec","tvec","R")],
               [(d["box"],d.get("raw_label"),d.get("label")) for d in dets]]
        return root / hashlib.sha256(json.dumps(key,allow_nan=False).encode()).hexdigest()
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        return None


def _restore(path, dets):
    if path is None:
        return False
    try:
        checksum, data = path.read_bytes().split(b"\n",1)
        if hashlib.sha256(path.name.encode()+data).hexdigest().encode()!=checksum:
            return False
        values = json.loads(data)
        if not isinstance(values,list) or len(values)!=len(dets) or not all(
                isinstance(v,dict) and (not v or set(v)==set(_FIELDS)) and
                all(isinstance(x,(int,float)) and math.isfinite(x) for x in v.values()) for v in values):
            return False
        for d,v in zip(dets,values):
            d.update(v)
        return True
    except (OSError, ValueError, TypeError, OverflowError):
        return False


def _save(path, dets):
    if path is None:
        return
    tmp = None
    try:
        data = json.dumps([{k:d[k] for k in _FIELDS} if "lidar_points" in d else {}
                           for d in dets],allow_nan=False).encode()
        if os.statvfs(path.parent).f_bavail * os.statvfs(path.parent).f_frsize < 10 * 1024**3:
            return
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
            tmp = f.name
            f.write(hashlib.sha256(path.name.encode()+data).hexdigest().encode()+b"\n"+data)
        os.replace(tmp,path)
        tmp = None
    except (OSError,ValueError,TypeError,KeyError):
        pass
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def local_experiment():
    # Verified local ext4/xfs cache directory for isolated evaluation or vector cache.
    for cand in ("/data/avsynth/state/clip_flow/vector_cache", "/data/avsynth/experiments/scene-p0-20261230"):
        base = Path(cand)
        if os.name != "posix" or not base.is_dir() or base.resolve() != base:
            continue
        try:
            st = base.stat()
            if st.st_uid != os.geteuid():
                continue
            device = st.st_dev
            with open("/proc/self/mountinfo") as mounts:
                for line in mounts:
                    if line.split()[2] == "%d:%d" % (os.major(device), os.minor(device)):
                        if line.split(" - ")[1].split()[0] in ("ext4","xfs"):
                            return base
        except OSError:
            continue
    return None
def measure_frames(clip, frame_indices, need_pose=True):
    # Cache only completed range-only projections. Motion needs fresh poses.
    base = local_experiment()
    if need_pose or not enabled() or not clip.get("source_hash") or base is None:
        return _measure(clip, frame_indices, need_pose)
    frames = sorted(set(frame_indices))
    dets = [d for t in clip["tracks"] for d in t if d["frame"] in frames]
    hashes = [clip["frames"][i].get("source_sha256") for i in frames]
    if not all(hashes):
        return _measure(clip, frames, False)
    key = [2, clip["source_hash"], hashes, clip.get("sensor_source"),
           [(d["frame"], d["box"], d.get("raw_label"), d.get("label")) for d in dets]]
    path = base / (hashlib.sha256(json.dumps(key, sort_keys=True, default=str).encode()).hexdigest()+".json")
    fields = ("range_m", "x_m", "y_m", "z_m", "lidar_points")
    try:
        values = json.loads(path.read_bytes())
        if isinstance(values,list) and len(values) == len(dets) and all(
                isinstance(v,dict) and set(v)<=set(fields) and all(
                    isinstance(x,(int,float)) and math.isfinite(x) for x in v.values()) for v in values):
            for d, v in zip(dets, values):
                d.update(v)
            clip["_range_cache_hit"] = True
            _update_kinematics(clip)
            return True
    except (OSError, ValueError, TypeError):
        pass
    ok = _measure(clip, frames, False)
    if ok and set(frames) <= clip.get("_projected", set()):
        values = [{k:d[k] for k in fields if k in d} for d in dets]
        try:
            with tempfile.NamedTemporaryFile(dir=base, delete=False) as out:
                out.write(json.dumps(values).encode())
            os.replace(out.name, path)
        except OSError:
            pass
    return ok


def _measure(clip, frame_indices, need_pose):
    """Lazily project raw LiDAR point clouds onto 2D detections for selected frames."""
    info = _sensor_index(clip)
    if not info:
        return False
    done = clip.setdefault("_lidar_done_frames", set())
    poses = clip.setdefault("_lidar_poses", {})
    if need_pose:
        for i in sorted(set(frame_indices)):
            if i in info["frames"] and i not in poses:
                ts, _, xml_path = info["frames"][i]
                pose = _read_ego_pose(xml_path)
                if pose is not None:
                    poses[i] = (ts, pose)
        # Ensure at least start and end clip poses exist so moving ego trajectory heading is exact
        for boundary in (min(info["frames"]), max(info["frames"])):
            if boundary not in poses:
                ts_b, _, xp_b = info["frames"][boundary]
                pb = _read_ego_pose(xp_b)
                if pb is not None:
                    poses[boundary] = (ts_b, pb)
        _refine_poses_heading(poses)
    todo = [i for i in sorted(set(frame_indices)) if i not in done and i in info["frames"]]
    if not todo:
        if need_pose:
            for track in clip.get("tracks", []):
                for d in track:
                    if "x_m" in d and "world_xy" not in d and d["frame"] in poses:
                        ts, (ewx, ewy, _, eyaw) = poses[d["frame"]]
                        cy, sy = math.cos(eyaw), math.sin(eyaw)
                        d.update(world_xy=(ewx + d["x_m"] * cy - d["y_m"] * sy,
                                           ewy + d["x_m"] * sy + d["y_m"] * cy),
                                 ego_yaw=eyaw, obs_ts=ts)
            _update_kinematics(clip)
        return bool(done)

    by_frame = {}
    for track in clip.get("tracks", []):
        for d in track:
            if d["frame"] in todo:
                by_frame.setdefault(d["frame"], []).append(d)

    K, D, rvec, tvec, R = info["K"], info["D"], info["rvec"], info["tvec"], info["R"]
    im_w, im_h = info["im_w"], info["im_h"]

    for i in todo:
        done.add(i)
        ts, cloud_path, xml_path = info["frames"][i]
        pose = poses[i][1] if i in poses else (_read_ego_pose(xml_path) if need_pose else None)
        if pose is not None and i not in poses:
            poses[i] = (ts, pose)
        dets = by_frame.get(i)
        if not dets:
            continue
        cache = None if need_pose or pose is not None else _range_key(clip,i,info,cloud_path,dets)
        if _restore(cache,dets):
            continue
        try:
            pts = _load_xyz(cloud_path)
        except Exception:
            continue
        if len(pts) < 15:
            continue
        cam_pts = (pts @ R.T) + tvec.T
        valid = (cam_pts[:, 2] > 0.5) & (cam_pts[:, 2] < 140.0)
        vis_pts = pts[valid]
        if len(vis_pts) < 10:
            continue
        road_band = vis_pts[(vis_pts[:, 0] > 3.5) & (vis_pts[:, 0] < 28.0) & (np.abs(vis_pts[:, 1]) < 4.0)]
        ground_z = float(np.percentile(road_band[:, 2], 25)) if len(road_band) >= 40 else -1.65

        uv = cv2.projectPoints(vis_pts, rvec, tvec, K, D)[0].reshape(-1, 2)
        u_norm = uv[:, 0] / im_w
        v_norm = uv[:, 1] / im_h
        in_fov = np.isfinite(u_norm) & np.isfinite(v_norm) & (u_norm >= 0.0) & (u_norm <= 1.0) & (v_norm >= 0.0) & (v_norm <= 1.0)
        if not in_fov.any():
            continue
        pts_fov = vis_pts[in_fov]
        u_fov = u_norm[in_fov]
        v_fov = v_norm[in_fov]
        non_ground = pts_fov[:, 2] > (ground_z + 0.20)
        pts_obj = pts_fov[non_ground]
        u_obj = u_fov[non_ground]
        v_obj = v_fov[non_ground]
        if len(pts_obj) < 10:
            continue
        clip.setdefault("_projected", set()).add(i)
        ground = np.abs(pts_fov[:, 2] - ground_z) <= .15
        ranges_obj = np.hypot(pts_obj[:, 0], pts_obj[:, 1])

        for d in dets:
            x1, y1, x2, y2 = d["box"]
            bw, bh = x2 - x1, y2 - y1
            if bw <= 0.003 or bh <= 0.005:
                continue
            kind = d.get("raw_label") or d.get("label", "")
            is_vuln = kind in VULNERABLE
            mx = bw * (0.14 if is_vuln else 0.18)
            my_top = bh * 0.12
            my_bot = bh * 0.10
            inside = (
                (u_obj >= x1 + mx) & (u_obj <= x2 - mx) &
                (v_obj >= y1 + my_top) & (v_obj <= y2 - my_bot)
            )
            min_pts = 3 if is_vuln else 5
            if int(inside.sum()) < min_pts:
                inside = (u_obj >= x1) & (u_obj <= x2) & (v_obj >= y1) & (v_obj <= y2)
                if int(inside.sum()) < min_pts:
                    # At 12-26m range, a narrow upright pedestrian may intersect only 2 laser scanlines
                    if is_vuln and int(inside.sum()) == 2:
                        two_rng = ranges_obj[inside]
                        if float(np.ptp(two_rng)) <= 0.85 and 4.0 <= float(np.median(two_rng)) <= 26.0:
                            min_pts = 2
                        else:
                            continue
                    else:
                        continue
            sub_pts = pts_obj[inside]
            sub_rng = ranges_obj[inside]
            # Foreground depth percentile avoids background walls behind narrow pedestrians.
            ref_r = float(np.percentile(sub_rng, 30 if (is_vuln or bw < 0.08) else 45))
            tol = max(0.65, 0.12 * ref_r)
            cluster = sub_pts[np.abs(sub_rng - ref_r) <= tol]
            if len(cluster) < min_pts:
                cluster = sub_pts[np.argsort(sub_rng)[:max(min_pts, len(sub_pts) // 2)]]
            xm = float(np.median(cluster[:, 0]))
            ym = float(np.median(cluster[:, 1]))
            zm = float(np.median(cluster[:, 2]))
            if not need_pose and is_vuln and y2 < .985:
                feet = pts_fov[ground & (np.abs(u_fov-(x1+x2)/2) <= bw*.45)
                               & (np.abs(v_fov-y2) <= min(.018, bh*.1))]
                if len(feet) >= 3:
                    ranges = np.hypot(feet[:, 0], feet[:, 1])
                    radius = np.median(ranges)
                    # Require body returns at the same depth, even against walls.
                    if np.ptp(ranges) < 1.6 and np.sum(abs(sub_rng-radius)<.9) >= 2:
                        xm, ym = map(float, np.median(feet[:, :2], axis=0))
            rm = float(math.hypot(xm, ym))
            if not (0.4 <= rm <= 150.0):
                continue
            d.update(range_m=round(rm, 3), x_m=round(xm, 3), y_m=round(ym, 3), z_m=round(zm, 3),
                     lidar_points=int(len(cluster)))
            if pose is not None:
                ewx, ewy, _, eyaw = pose
                cy, sy = math.cos(eyaw), math.sin(eyaw)
                wx = ewx + xm * cy - ym * sy
                wy = ewy + xm * sy + ym * cy
                d.update(world_xy=(wx, wy), ego_yaw=eyaw, obs_ts=ts)

        _save(cache,dets)

    _update_kinematics(clip)
    return True


def _update_kinematics(clip):
    times = clip.get("times") or (clip.get("sensor_source") or {}).get("frame_timestamps") or []
    for track in clip.get("tracks", []):
        measured = [d for d in track if "x_m" in d and "y_m" in d]
        for prev, curr in zip(measured, measured[1:]):
            i0, i1 = prev["frame"], curr["frame"]
            dt = None
            if "obs_ts" in prev and "obs_ts" in curr:
                dt = curr["obs_ts"] - prev["obs_ts"]
            elif times and i1 < len(times) and i0 < len(times):
                dt = times[i1] - times[i0]
            if dt is None or not (0.04 <= dt <= 2.0):
                continue
            if i1 - i0 <= 3 and 0.04 <= dt <= 1.0:
                vx = (curr["x_m"] - prev["x_m"]) / dt
                vy = (curr["y_m"] - prev["y_m"]) / dt
                curr.update(relative_vx=round(vx, 3), relative_vy=round(vy, 3))
                if curr["x_m"] > 0 and vx < -0.5:
                    curr["longitudinal_ttc_s"] = round(curr["x_m"] / -vx, 3)
            if "world_xy" in prev and "world_xy" in curr:
                dwx = curr["world_xy"][0] - prev["world_xy"][0]
                dwy = curr["world_xy"][1] - prev["world_xy"][1]
                curr["world_speed_mps"] = round(math.hypot(dwx, dwy) / dt, 3)


def propose_near_pedestrians_3d(clip, max_m=25.0):
    """3D-to-2D frustum proposal for near-range upright pedestrians missed by 2D detector.

    Strictly uses raw point clouds + calibration (never <LabelInfo>), requiring upright human
    geometry (height 1.25-1.95m, footprint 0.22-0.85m, ground contact) across >=3 consecutive steps.
    """
    if clip.get("_lidar_proposed_peds") or not enabled() or not clip.get("sensor_source"):
        return False
    clip["_lidar_proposed_peds"] = True
    info = _sensor_index(clip)
    if not info or len(info["frames"]) < 3:
        return False
    f_keys = sorted(info["frames"])
    # Pick a contiguous 5-frame window near clip center plus start/end check
    mid = len(f_keys) // 2
    sample_idx = sorted(set(f_keys[max(0, mid - 2):min(len(f_keys), mid + 3)] + f_keys[:3]))
    K, D, rvec, tvec, R = info["K"], info["D"], info["rvec"], info["tvec"], info["R"]
    im_w, im_h = info["im_w"], info["im_h"]
    lim_r = min(float(max_m), 25.0)

    # Collect existing 2D boxes per frame so we neither duplicate 2D persons nor split vehicles/signs
    veh_boxes = {}
    ped_boxes = {}
    for tr in clip.get("tracks", ()):
        for d in tr:
            kind = d.get("raw_label") or d.get("label", "")
            if kind in ("car", "bus", "truck", "motorcycle", "bicycle", "rider"):
                veh_boxes.setdefault(d["frame"], []).append(d["box"])
            elif kind == "person":
                ped_boxes.setdefault(d["frame"], []).append(d["box"])

    per_frame_clusters = {}
    for fi in sample_idx:
        ts, cloud_path, _ = info["frames"][fi]
        try:
            pts = _load_xyz(cloud_path)
        except Exception:
            continue
        if len(pts) < 40:
            continue
        # Near-range forward corridor filter first for fast <8ms CPU execution
        rng_all = np.hypot(pts[:, 0], pts[:, 1])
        near = (pts[:, 0] > 1.8) & (rng_all <= lim_r + 0.5) & (np.abs(pts[:, 1]) <= 11.0)
        sub = pts[near]
        if len(sub) < 20:
            continue
        road_band = sub[(sub[:, 0] > 3.0) & (sub[:, 0] < 24.0) & (np.abs(sub[:, 1]) < 4.5)]
        ground_z = float(np.percentile(road_band[:, 2], 22)) if len(road_band) >= 25 else -1.65

        obj_mask = (sub[:, 2] > ground_z + 0.20) & (sub[:, 2] < ground_z + 2.25)
        obj_pts = sub[obj_mask]
        if len(obj_pts) < 12:
            continue
        cam_pts = (obj_pts @ R.T) + tvec.T
        in_front = cam_pts[:, 2] > 0.6
        obj_pts = obj_pts[in_front]
        if len(obj_pts) < 12:
            continue
        uv = cv2.projectPoints(obj_pts, rvec, tvec, K, D)[0].reshape(-1, 2)
        un = uv[:, 0] / im_w
        vn = uv[:, 1] / im_h
        fov = np.isfinite(un) & np.isfinite(vn) & (un >= 0.005) & (un <= 0.995) & (vn >= 0.08) & (vn <= 0.98)
        obj_pts = obj_pts[fov]
        un = un[fov]
        vn = vn[fov]
        if len(obj_pts) < 12:
            continue

        # 0.38m XY grid connected components
        gx = np.floor(obj_pts[:, 0] / 0.38).astype(np.int32)
        gy = np.floor(obj_pts[:, 1] / 0.38).astype(np.int32)
        cells = {}
        for p_idx, (cx_i, cy_i) in enumerate(zip(gx.tolist(), gy.tolist())):
            cells.setdefault((cx_i, cy_i), []).append(p_idx)

        visited = set()
        cands = []
        for cell in cells:
            if cell in visited:
                continue
            stack = [cell]
            visited.add(cell)
            comp_idx = []
            comp_cells = 0
            while stack:
                cur = stack.pop()
                comp_cells += 1
                comp_idx.extend(cells[cur])
                if comp_cells > 16:
                    break
                for dx_c in (-1, 0, 1):
                    for dy_c in (-1, 0, 1):
                        nb = (cur[0] + dx_c, cur[1] + dy_c)
                        if nb in cells and nb not in visited:
                            visited.add(nb)
                            stack.append(nb)
            if comp_cells > 9 or not (10 <= len(comp_idx) <= 180):
                continue
            cpts = obj_pts[comp_idx]
            z_min, z_max = float(cpts[:, 2].min()), float(cpts[:, 2].max())
            height = z_max - z_min
            # Strict upright human physical envelope: 1.25-1.95m tall, standing near ground, 0.22-0.82m wide
            if not (1.25 <= height <= 1.95) or (z_min - ground_z) > 0.38 or (z_max - ground_z) > 2.08:
                continue
            dx_m = float(np.percentile(cpts[:, 0], 95) - np.percentile(cpts[:, 0], 5))
            dy_m = float(np.percentile(cpts[:, 1], 95) - np.percentile(cpts[:, 1], 5))
            if not (0.20 <= max(dx_m, dy_m) <= 0.82) or math.hypot(dx_m, dy_m) > 0.95:
                continue
            # Reject thin vertical poles whose horizontal std is tiny (<0.065m)
            if max(float(np.std(cpts[:, 0])), float(np.std(cpts[:, 1]))) < 0.068:
                continue
            xm, ym, zm = float(np.median(cpts[:, 0])), float(np.median(cpts[:, 1])), float(np.median(cpts[:, 2]))
            rm = math.hypot(xm, ym)
            if rm > lim_r:
                continue
            cu = un[comp_idx]
            cv = vn[comp_idx]
            box = [
                round(max(0.0, float(np.percentile(cu, 3)) - 0.008), 4),
                round(max(0.0, float(np.percentile(cv, 2)) - 0.010), 4),
                round(min(1.0, float(np.percentile(cu, 97)) + 0.008), 4),
                round(min(1.0, float(np.percentile(cv, 98)) + 0.010), 4),
            ]
            bw, bh = box[2] - box[0], box[3] - box[1]
            if bw < 0.012 or bh < 0.035 or bh < 1.15 * bw:
                continue
            cx_b, cy_b = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
            if any(vb[0] - 0.02 <= cx_b <= vb[2] + 0.02 and vb[1] - 0.02 <= cy_b <= vb[3] + 0.02
                   for vb in veh_boxes.get(fi, ())):
                continue
            if any(pb[0] - 0.02 <= cx_b <= pb[2] + 0.02 and pb[1] - 0.02 <= cy_b <= pb[3] + 0.02
                   for pb in ped_boxes.get(fi, ())):
                continue
            cands.append(dict(
                frame=fi, label="person", raw_label="person", score=0.58, box=box,
                range_m=round(rm, 3), x_m=round(xm, 3), y_m=round(ym, 3), z_m=round(zm, 3),
                lidar_points=len(comp_idx), lidar_proposal=True, obs_ts=ts,
            ))
        if cands:
            per_frame_clusters[fi] = cands

    if len(per_frame_clusters) < 3:
        return False
    # Link persistent 3D clusters across >=3 consecutive sampled frames
    ordered_f = sorted(per_frame_clusters)
    tracks_3d = []
    for f0_pos, fi in enumerate(ordered_f):
        for seed in per_frame_clusters[fi]:
            if seed.get("_used"):
                continue
            chain = [seed]
            for fj in ordered_f[f0_pos + 1:]:
                if fj - chain[-1]["frame"] > 2:
                    break
                best_nb = None
                best_d = 2.2
                for cand in per_frame_clusters[fj]:
                    if cand.get("_used"):
                        continue
                    d3 = math.hypot(cand["x_m"] - chain[-1]["x_m"], cand["y_m"] - chain[-1]["y_m"])
                    if d3 < best_d:
                        best_d = d3
                        best_nb = cand
                if best_nb is not None:
                    chain.append(best_nb)
            if len(chain) >= 3:
                for item in chain:
                    item["_used"] = True
                tracks_3d.append(chain)
    for tr in tracks_3d:
        for item in tr:
            item.pop("_used", None)
        clip.setdefault("tracks", []).append(tr)
    return bool(tracks_3d)


def ensure_metric_tracks(clip, targets, rule):
    """Populate raw LiDAR ranges & TTC on candidate tracks when stored ranges are absent."""
    if not enabled() or not clip.get("sensor_source"):
        return False
    need_ttc = "ttc_s" in rule
    frames = set()
    for track in clip.get("tracks", []):
        for d in track:
            kind = d.get("raw_label") or d.get("label")
            if not targets or kind in targets or ("vehicle" in targets and kind in ("car", "bus", "truck")) or (
                "rider" in targets and kind in ("bicycle", "motorcycle", "electric scooter")
            ):
                if "range_m" not in d or (need_ttc and "longitudinal_ttc_s" not in d):
                    frames.add(d["frame"])
                    if need_ttc and d["frame"] > 0:
                        frames.add(d["frame"] - 1)
    measured = measure_frames(clip, sorted(frames), need_pose=False) if frames else False
    # Only scan raw 3D point clouds for unanchored clusters when the clip has no 2D tracks or explicitly opts in
    if ("person" in (targets or ()) and rule.get("max_m", 999.0) <= 25.0 and "ttc_s" not in rule
            and (not clip.get("tracks") or clip.get("allow_lidar_propose"))):
        max_m = float(rule["max_m"])
        if propose_near_pedestrians_3d(clip, max_m=max_m):
            measured = True
    return measured


def verify_crowd_3d(clip, frame_groups, frames, count):
    """Verify 3D Euclidean spatial clustering when raw LiDAR is available."""
    if not has_lidar(clip) or not clip.get("sensor_source"):
        return True, ""
    ranked_frames = sorted(frames, key=lambda i: len(frame_groups.get(i, ())), reverse=True)[:4]
    if not measure_frames(clip, ranked_frames, need_pose=False):
        return True, ""
    best_3d = 0
    best_span = None
    best_rng = None
    separated = 0
    for i in ranked_frames:
        pts_3d = [(d["x_m"], d["y_m"]) for _, d in frame_groups.get(i, ()) if "x_m" in d and "y_m" in d]
        if len(pts_3d) >= count and len(pts_3d) == len(frame_groups[i]):
            depths = [math.hypot(x,y) for x,y in pts_3d]
            if max(depths)-min(depths) > 15:
                separated += 1
        for x0, y0 in pts_3d:
            near = [(x, y) for x, y in pts_3d if math.hypot(x - x0, y - y0) <= 6.8]
            if len(near) > best_3d:
                best_3d = len(near)
                xs = [p[0] for p in near]
                ys = [p[1] for p in near]
                best_span = round(math.hypot(max(xs) - min(xs), max(ys) - min(ys)), 1)
                best_rng = (round(min(math.hypot(x, y) for x, y in near), 1),
                            round(max(math.hypot(x, y) for x, y in near), 1))
    if separated >= 2 and best_3d < min(3, count):
        return False, ""
    if best_3d >= min(3, count) and best_rng:
        return True, "Calibrated 3D LiDAR: %d targets clustered within %.1fm span at %.1f-%.1fm range." % (
            best_3d, best_span, best_rng[0], best_rng[1]
        )
    return True, ""


def verify_crossing_3d(clip, track_ids, frames):
    """Multi-frame world-trajectory regression to verify true pedestrian roadway crossing."""
    if not has_lidar(clip):
        return True, ""
    if clip.get("sensor_source"):
        step = max(1, (len(frames) - 1) // 5)
        sample = sorted(set(frames[::step]) | {frames[0], frames[len(frames) // 2], frames[-1]})
        measure_frames(clip, sample)
    checked_world = 0
    has_raw_clouds = bool(_sensor_index(clip))
    for tid in track_ids:
        if tid >= len(clip["tracks"]):
            continue
        obs = [d for d in clip["tracks"][tid] if "world_xy" in d and "obs_ts" in d]
        if len(obs) < 3 and clip.get("sensor_source"):
            obs_all = [d["frame"] for d in clip["tracks"][tid]]
            if len(obs_all) >= 2:
                st = max(1, (len(obs_all) - 1) // 5)
                extra = sorted(set(obs_all[::st]) | {obs_all[0], obs_all[len(obs_all) // 2], obs_all[-1]})
                measure_frames(clip, extra)
                obs = [d for d in clip["tracks"][tid] if "world_xy" in d and "obs_ts" in d]
        if len(obs) < 2:
            continue
        dt = obs[-1]["obs_ts"] - obs[0]["obs_ts"]
        if dt < 0.3:
            continue
        checked_world += 1
        psi = obs[len(obs) // 2]["ego_yaw"]
        c_p, s_p = math.cos(psi), math.sin(psi)
        wx0, wy0 = obs[0]["world_xy"]
        ts0 = obs[0]["obs_ts"]
        # Project world trajectory onto local road longitudinal (s) and lateral (l) axes
        ts_arr = np.array([d["obs_ts"] - ts0 for d in obs], dtype=np.float64)
        s_arr = np.array([(d["world_xy"][0] - wx0) * c_p + (d["world_xy"][1] - wy0) * s_p for d in obs], dtype=np.float64)
        l_arr = np.array([-(d["world_xy"][0] - wx0) * s_p + (d["world_xy"][1] - wy0) * c_p for d in obs], dtype=np.float64)
        if len(obs) >= 4:
            # Median-of-slopes (Theil-Sen) resists single-frame background depth spikes
            v_lats = [(l_arr[j] - l_arr[i]) / (ts_arr[j] - ts_arr[i])
                      for i in range(len(obs)) for j in range(i + 1, len(obs)) if ts_arr[j] - ts_arr[i] >= 0.2]
            v_lons = [(s_arr[j] - s_arr[i]) / (ts_arr[j] - ts_arr[i])
                      for i in range(len(obs)) for j in range(i + 1, len(obs)) if ts_arr[j] - ts_arr[i] >= 0.2]
            if not v_lats:
                continue
            v_lat = abs(float(np.median(v_lats)))
            v_lon = abs(float(np.median(v_lons)))
            v_world = math.hypot(v_lat, v_lon)
            lat_cross = v_lat * dt
            along_road = v_lon * dt
        else:
            lat_cross = abs(float(l_arr[-1] - l_arr[0]))
            along_road = abs(float(s_arr[-1] - s_arr[0]))
            v_world = math.hypot(lat_cross, along_road) / dt
        # Pedestrians on foot move at ~0.4-5.2 m/s; >5.5 m/s indicates a fast vehicle/motorcycle rider or depth spike
        in_roadway = any(1.2 < d["x_m"] < 42.0 and abs(d["y_m"]) <= 4.6 for d in obs)
        if 0.42 <= v_world <= 5.5 and lat_cross >= 0.68 and lat_cross >= 0.38 * along_road and in_roadway:
            min_r = min(d["range_m"] for d in obs)
            return True, "Calibrated 3D LiDAR: target true world speed %.1f m/s, lateral road crossing %.1fm at %.1fm range." % (
                v_world, lat_cross, min_r
            )
    if checked_world > 0 or has_raw_clouds:
        return False, ""
    le = (clip.get("context") or {}).get("lidar_events") or {}
    geo = le.get("ego_geometry") or {}
    if abs(geo.get("heading_change_deg", 0.0)) >= 18.0:
        return False, ""
    return True, ""


def verify_congestion_3d(clip, frame_groups, frames, count):
    """Use LiDAR ego speed & 3D active-lane lateral bounds to eliminate parked cars and fast highways."""
    if not has_lidar(clip):
        return True, ""
    speeds = ego_speeds(clip)
    win_speeds = [speeds[min(i, len(speeds) - 1)] for i in frames] if speeds else []
    if win_speeds and min(win_speeds) > 4.5:
        # Ego is cruising above 16.2 km/h continuously -> free-flowing road, not congestion!
        return False, ""
    if not clip.get("sensor_source"):
        if win_speeds:
            return True, "Calibrated odometry: ego slow/queued speed %.1f m/s." % float(np.median(win_speeds))
        return True, ""
    sample = sorted({frames[0], frames[len(frames) // 2], frames[-1]})
    if not measure_frames(clip, sample):
        return True, ""
    max_in_lane = 0
    measured_any = False
    for i in sample:
        vehs = [d for _, d in frame_groups.get(i, ()) if "x_m" in d and "y_m" in d]
        if len(vehs) >= 2:
            measured_any = True
        in_lane = [d for d in vehs if 1.0 < d["x_m"] < 48.0 and abs(d["y_m"]) <= 5.2]
        max_in_lane = max(max_in_lane, len(in_lane))
    if measured_any and max_in_lane < min(3, count):
        return False, ""
    spd_note = ("ego speed %.1f m/s, " % float(np.median(win_speeds))) if win_speeds else ""
    if max_in_lane >= 3:
        return True, "Calibrated 3D LiDAR: %s%d vehicles queued inside active driving lanes (|y|<=5.2m, x<48m)." % (
            spd_note, max_in_lane
        )
    return True, ("Calibrated odometry: " + spd_note.rstrip(", ") + ".") if spd_note else ""


def verify_roadside_3d(clip, frame_groups, frames, stationary=False):
    """Verify roadside lateral offset and optional world-frame stationary velocity."""
    if not has_lidar(clip) or not clip.get("sensor_source"):
        return True, ""
    sample = sorted({frames[0], frames[len(frames) // 2], frames[-1]})
    if not measure_frames(clip, sample):
        return True, ""
    side_pts = []
    speeds_w = []
    for i in sample:
        for _, d in frame_groups.get(i, ()):
            if "x_m" in d and "y_m" in d and abs(d["y_m"]) >= 1.5:
                side_pts.append(d)
            if "world_speed_mps" in d:
                speeds_w.append(d["world_speed_mps"])
    if stationary and len(speeds_w) >= 2 and float(np.median(speeds_w)) > 1.8:
        return False, ""
    if side_pts:
        return True, "Calibrated 3D LiDAR: %d roadside targets at |y|=%.1f-%.1fm." % (
            len(side_pts), min(abs(d["y_m"]) for d in side_pts), max(abs(d["y_m"]) for d in side_pts)
        )
    return True, ""
