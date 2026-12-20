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


if __name__=='__main__':
    import sys,clip_flow
    with clip_flow.db() as c: source=clip_flow.source(c,sys.argv[1])
    print(json.dumps(manifest(source),ensure_ascii=False))
