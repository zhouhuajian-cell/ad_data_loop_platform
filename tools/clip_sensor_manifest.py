"""Validate the exact source frames and their native calibration and LiDAR files."""
import hashlib
import json
import math
import os
from pathlib import Path
import xml.etree.ElementTree as ET


def manifest(source):
    root=Path(source.get('sensor_root') or '').resolve(strict=True)
    frames=source.get('frame_paths') or []
    times=source.get('frame_timestamps') or []
    if not root.is_dir() or len(frames)<2 or len(frames)!=len(times):
        raise ValueError('缺少传感器目录或逐帧时间戳')
    if any(not isinstance(t,(int,float)) or not math.isfinite(t) for t in times) or any(a>=b for a,b in zip(times,times[1:])):
        raise ValueError('时间戳无效')
    camera=(root/'cam_st_x2f_front').resolve(strict=True)
    entries=[]
    for image,t in zip(frames,times):
        p=Path(image).resolve(strict=True)
        if p.parent!=camera or abs(float(p.stem)-t)>.001:
            raise ValueError('图像路径与时间戳不一致')
        xml=root/'label_lidar_hs_pandar128_topmiddle'/(p.stem+'.xml')
        point=root/'lidar_hs_pandar128_topmiddle'/(p.stem+'.bin')
        if not xml.is_file() or not point.is_file():raise ValueError('点云或标注缺失: '+p.stem)
        node=ET.parse(xml).getroot()
        calibration=node.find('./CaptureInfo/Lidar2CamParam/cam_st_x2f_front')
        if calibration is None or calibration.get('validFlag')!='1':raise ValueError('标定缺失: '+p.stem)
        keys=['intrinsic_matrix'+str(i) for i in range(9)]+['rotation_vector'+str(i) for i in range(3)]+['translation_vector'+str(i) for i in range(3)]
        values=[float(calibration.findtext(k)) for k in keys]
        if not all(math.isfinite(v) for v in values) or values[0]<=0 or values[4]<=0:
            raise ValueError('标定数值无效: '+p.stem)
        entries.append(dict(timestamp=t,image=str(p),lidar=str(point),annotation=str(xml),
                            calibration_sha256=hashlib.sha256(ET.tostring(calibration)).hexdigest()))
    return dict(schema='clip-sensor-manifest-v1',sensor_root=str(root),camera=str(camera),frames=entries)


def has_native_annotations(source):
    root=source.get("sensor_root")
    return bool(root and (Path(root)/"label_lidar_hs_pandar128_topmiddle").is_dir())


def raw_manifest(source):
    """Index timestamp-matched raw points without requiring semantic XML."""
    root=Path(source["sensor_root"]).resolve(strict=True)
    camera=(root/"cam_st_x2f_front").resolve(strict=True)
    paths=source.get("frame_paths") or []
    times=source.get("frame_timestamps") or []
    if len(paths)<2 or len(paths)!=len(times) or any(not math.isfinite(t) for t in times) or any(a>=b for a,b in zip(times,times[1:])):
        raise ValueError("invalid camera timestamps")
    entries=[]
    cloud_dir=root/"lidar_hs_pandar128_topmiddle"
    clouds=sorted((float(p.stem),p) for p in cloud_dir.iterdir() if p.is_file() and p.suffix.lower() in (".bin",".las"))
    if not clouds:
        raise ValueError("missing raw point clouds")
    import bisect
    cloud_times=[t for t,_ in clouds]
    used=set()
    for path,timestamp in zip(paths,times):
        image=Path(path).resolve(strict=True)
        if image.parent!=camera or abs(float(image.stem)-timestamp)>.001:
            raise ValueError("camera frame and timestamp mismatch")
        pos=bisect.bisect_left(cloud_times,timestamp)
        candidates=[i for i in (pos-1,pos) if 0<=i<len(clouds)]
        idx=min(candidates,key=lambda i:abs(cloud_times[i]-timestamp))
        cloud_time,cloud=clouds[idx]
        if abs(cloud_time-timestamp)>.05 or idx in used:
            raise ValueError("camera/LiDAR timestamp mismatch or reused scan: "+image.name)
        used.add(idx)
        st=cloud.stat()
        if st.st_size<20:
            raise ValueError("empty point cloud: "+cloud.name)
        if cloud.suffix.lower()=='.las':
            import laspy
            with laspy.open(str(cloud)) as file:
                n=int(file.header.point_count)
        else:
            with cloud.open("rb") as f:
                n=int.from_bytes(f.read(4),"little")
            if st.st_size!=4+16*n:
                raise ValueError("unsupported raw point encoding: "+cloud.name)
        if n<1:
            raise ValueError("empty point cloud: "+cloud.name)
        entries.append(dict(timestamp=timestamp,image=str(image),lidar=str(cloud),point_count=n,
                            lidar_timestamp=cloud_time,offset_ms=round(abs(cloud_time-timestamp)*1000,3),
                            size=st.st_size,mtime_ns=st.st_mtime_ns))
    return dict(schema="clip-raw-lidar-manifest-v2",frames=entries)


if __name__=='__main__':
    import sys,clip_flow
    with clip_flow.db() as c: source=clip_flow.source(c,sys.argv[1])
    print(json.dumps(manifest(source),ensure_ascii=False))
