"""Read timestamp-aligned LiDAR annotations without inventing motion labels."""
import math
import os
from pathlib import Path
import xml.etree.ElementTree as ET


def read_lidar_evidence(source, include_vulnerable=False):
    root=source.get('sensor_root')
    paths=source.get('frame_paths') or []
    times=source.get('frame_timestamps') or []
    if not root or len(paths)!=len(times) or len(paths)<2:
        raise ValueError('missing sensor root or frame timestamps')
    if any(not isinstance(t,(int,float)) or not math.isfinite(t) for t in times) or any(a>=b for a,b in zip(times,times[1:])):
        raise ValueError('invalid frame timestamps')
    base=Path(root).resolve()
    camera=(base/'cam_st_x2f_front').resolve()
    labels=base/'label_lidar_hs_pandar128_topmiddle'
    clouds=base/'lidar_hs_pandar128_topmiddle'
    out=[]
    for i,(path,timestamp) in enumerate(zip(paths,times)):
        image=Path(path).resolve()
        if image.parent!=camera or abs(float(image.stem)-timestamp)>.001:
            raise ValueError('camera frame and timestamp mismatch')
        xml=labels/(image.stem+'.xml'); cloud=clouds/(image.stem+'.bin')
        if not xml.is_file() or not cloud.is_file():raise ValueError('LiDAR frame or annotation missing')
        xs=xml.stat();cs=cloud.stat()
        node=ET.parse(xml).getroot()
        calibration=node.find('./CaptureInfo/Lidar2CamParam/cam_st_x2f_front')
        if calibration is None or calibration.get('validFlag')!='1':raise ValueError('invalid camera calibration')
        try:
            intrinsics=[float(calibration.findtext('intrinsic_matrix'+str(k))) for k in range(9)]
            rvec=[float(calibration.findtext('rotation_vector'+str(k))) for k in range(3)]
            tvec=[float(calibration.findtext('translation_vector'+str(k))) for k in range(3)]
            distortion=[float(calibration.findtext('distortion_coeffs'+str(k)) or 0) for k in range(8)]
        except (TypeError,ValueError):raise ValueError('invalid calibration values')
        if not all(math.isfinite(v) for v in intrinsics+rvec+tvec+distortion) or intrinsics[0]<=0 or intrinsics[4]<=0:raise ValueError('invalid calibration values')
        pose=node.find('./CaptureInfo/EgoPoseParam')
        environment=node.find('./CaptureInfo/MultiFrameInfo')
        metadata={}
        if environment is not None and environment.get('validFlag')=='1':
            metadata={k:(environment.findtext(k) or '').strip().lower() for k in ('Weather','Time','Area')}
        xyz=None
        ego_yaw=None
        if pose is not None and pose.get('validFlag')=='1':
            xyz=[float(pose.findtext(k)) for k in ('wx','wy','wz')]
            if not all(math.isfinite(x) for x in xyz):raise ValueError('invalid ego position')
            try:
                ego_yaw=float(pose.findtext('yaw'))
                if not math.isfinite(ego_yaw):ego_yaw=None
            except (TypeError,ValueError):pass
        objects=[]
        vulnerable=[]
        groups=[('Vehicle',objects)]
        if include_vulnerable:groups.extend([('Pedestrian',vulnerable),('Rider',vulnerable)])
        for group,destination in groups:
          for obj in node.findall('./LabelInfo/'+group+'/Object'):
            if obj.findtext('delete')=='1':continue
            try:
                position=[float(obj.findtext(k)) for k in ('objWx','objWy','objWz')]
                if not all(math.isfinite(x) for x in position):continue
                def opt_float(k, default=0.0):
                    try:return float(obj.findtext(k) or default)
                    except (TypeError,ValueError):return default
                destination.append(dict(track_id=obj.get('tracking_id'),kind=obj.get('kind'),group=group,position=position,
                                    points=int(obj.findtext('lidarPtsCnt') or 0),
                                    length=opt_float('objLength'),width=opt_float('objWidth'),height=opt_float('objHeight'),
                                    yaw=opt_float('objYaw'),roll=opt_float('objRoll'),pitch=opt_float('objPitch'),
                                    in_visible=(obj.findtext('inVisible') or '').strip(),certainty=opt_float('objCertainty',1.0)))
            except (TypeError,ValueError):continue
        xe=xml.stat();ce=cloud.stat()
        if (xs.st_size,xs.st_mtime_ns)!=(xe.st_size,xe.st_mtime_ns) or (cs.st_size,cs.st_mtime_ns)!=(ce.st_size,ce.st_mtime_ns):
            raise ValueError('sensor source changed during read')
        out.append(dict(index=i,timestamp=timestamp,image=str(image),lidar=str(cloud),annotation=str(xml),
                        lidar_revision=[cs.st_size,cs.st_mtime_ns],annotation_revision=[xs.st_size,xs.st_mtime_ns],
                        ego_xyz=xyz,ego_yaw=ego_yaw,vehicles=objects,vulnerable=vulnerable,environment=metadata,
                        calibration=dict(K=intrinsics,rvec=rvec,tvec=tvec,distortion=distortion)))
    return dict(policy='lidar-annotation-evidence-v1',sensor_root=str(base),frames=out)
