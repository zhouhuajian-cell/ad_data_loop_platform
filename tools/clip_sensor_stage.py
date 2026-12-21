"""Create a stable selected-frame view using links to original sensor data."""
import hashlib, json, os, re, shutil, tempfile
from pathlib import Path
from clip_sensor_manifest import manifest, raw_manifest, has_native_annotations

ROOT=Path('/data/avsynth/state/clip_sensor_views')


def create(uid,source):
    if not re.fullmatch(r'[0-9a-f]{64}',uid):raise ValueError('invalid clip id')
    annotated=has_native_annotations(source)
    info=manifest(source) if annotated else raw_manifest(source)
    token=hashlib.sha256(json.dumps(info,sort_keys=True).encode()).hexdigest()
    ROOT.mkdir(parents=True,exist_ok=True)
    target=ROOT/(uid+'-'+token[:16])
    if target.exists():
        if (target/'manifest.json').read_text()!=json.dumps(info,sort_keys=True):raise ValueError('sensor view mismatch')
        return str(target)
    temp=Path(tempfile.mkdtemp(prefix='.pending-',dir=str(ROOT)))
    try:
        folders=['cam_st_x2f_front','lidar_hs_pandar128_topmiddle']
        if annotated:folders.append('label_lidar_hs_pandar128_topmiddle')
        for name in folders:
            (temp/name).mkdir()
        for frame in info['frames']:
            for key,folder in [('image','cam_st_x2f_front'),('lidar','lidar_hs_pandar128_topmiddle'),('annotation','label_lidar_hs_pandar128_topmiddle')]:
                if key not in frame:continue
                p=Path(frame[key]);os.symlink(str(p),str(temp/folder/p.name))
        if not annotated:
            root=Path(source['sensor_root']).resolve()
            for path in root.iterdir():
                if path.is_dir() and (path.name=='parameter_yaml' or 'rtk' in path.name.lower() or 'imu' in path.name.lower()):
                    os.symlink(str(path),str(temp/path.name),target_is_directory=True)
        (temp/'manifest.json').write_text(json.dumps(info,sort_keys=True))
        try:os.rename(temp,target)
        except FileExistsError:
            if (target/'manifest.json').read_text()!=json.dumps(info,sort_keys=True):raise ValueError('sensor view mismatch')
        return str(target)
    finally:
        if temp.exists():shutil.rmtree(temp)
