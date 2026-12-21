"""Read back delivered pixels and annotations, independent of renderer status."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import cv2
import numpy as np


def read(path, flags=cv2.IMREAD_COLOR):
    image=cv2.imread(str(path),flags)
    if image is None:
        raise ValueError("unreadable: "+path.name)
    return image


def verify_pair(raw,sim,region,lossless=False):
    if raw.shape!=sim.shape or raw.shape[:2]!=region.shape or not region.any():
        raise ValueError("missing edit or invalid output dimensions")
    delta=cv2.absdiff(raw,sim).max(axis=2)
    changed=delta>0 if lossless else delta>12
    if not np.any(changed & region):
        raise ValueError("no visible change inside declared region")
    outside=~region if lossless else cv2.dilate(region.astype('uint8'),np.ones((33,33),'uint8'))==0
    if not outside.any():
        raise ValueError("no background available for verification")
    spill=float(np.mean(delta[outside]>(0 if lossless else 45)))
    if spill>(0 if lossless else .03):
        raise ValueError("unexpected background changes")
    return dict(changed_pixels=int(changed.sum()),outside_ratio=round(spill,7),
                inside_mean_change=round(float(delta[region].mean()),3))


def verify(stage,job,report):
    module=report['module']
    rows=[]
    identities=set()
    if module=='obj':
        packet=stage/Path(report['provenance']['source_path']).name
        camera,=packet.glob('cam*_sim')
    for item in report['frames']:
        stem=item['frame']
        if module=='gnd':
            packet=stage/stem
            raw=read(packet/'img_ori'/(stem+'.jpg'))
            sim=read(packet/'img_rec'/(stem+'.png'))
            edit=read(packet/'edit_mask'/(stem+'.png'),-1)
            labels=read(packet/'seg_lane'/(stem+'.png'))
            original=read(Path(report['provenance']['source_path'])/'seg_lane'/(stem+'.png'))
            if not np.array_equal(labels,original) or not np.isin(edit,[0,1,2]).all():
                raise ValueError("source lane labels not preserved")
            for idx,color in [(1,[0,255,0]),(2,[232,35,244])]:
                if not np.all(labels[edit==idx]==color):
                    raise ValueError("edit class inconsistent with delivered segmentation")
            region=edit>0
        elif module=='obj':
            raw=read(packet/camera.name[:-4]/(stem+'.jpg'))
            sim=read(camera/(stem+'.jpg'))
            # Compare in the native grid. Project the render mask back through
            # the recorded calibration instead of reusing pinhole coordinates.
            cfg=json.loads((job/'render_configs'/(stem+'.json')).read_bytes())
            mask=read(job/(stem+'_alpha.png'),0)
            k=cfg['K']
            K=np.array([[k['fx'],0,k['cx']],[0,k['fy'],k['cy']],[0,0,1]],float)
            xml=packet/'label_lidar_hs_pandar128_topmiddle'/(stem+'.xml')
            original=ET.parse(xml)
            delivered=ET.parse(packet/'label_lidar_hs_pandar128_topmiddle_sim'/xml.name)
            if len(delivered.findall('.//LabelInfo/*/Object'))!=len(original.findall('.//LabelInfo/*/Object'))+item['synthetic_objects']:
                raise ValueError("OBJ original / synthetic count mismatch")
            selected=original.find('./CaptureInfo/Lidar2CamParam/'+camera.name[:-4])
            dist=np.array([float(selected.findtext('distortion_coeffs%d'%i,'0')) for i in range(8)])
            if dist.any():
                h,w=raw.shape[:2]
                y,x=np.indices((h,w),dtype=np.float32)
                grid=cv2.undistortPoints(np.stack((x,y),-1).reshape(-1,1,2),K,dist,P=K)
                mask=cv2.remap(mask,grid.reshape(h,w,2),None,cv2.INTER_NEAREST)
            region=mask>8
        else:
            meta=json.loads((stage/(stem+'_export.json')).read_bytes())
            source=Path(meta['source_image'])
            raw=read(source)
            sim=read(stage/(stem+'.jpg'))
            region=np.zeros(raw.shape[:2],bool)
            nodes=ET.parse(stage/(stem+'.xml')).findall('LabelInfo/TrafficSign/Object')
            if len(nodes)!=len(ET.parse(meta['source_xml']).findall('LabelInfo/TrafficSign/Object')):
                raise ValueError("TSR XML count changed")
            for n in nodes[-item['objects']:]:
                if n.get('isVirtualScene')!='true':
                    raise ValueError('missing virtual sign')
                x,y,r,b=[int(float(n.attrib[key])) for key in ('edgePts00X','edgePts00Y','edgePts01X','edgePts01Y')]
                region[y:b,x:r]=True
        digest=hashlib.sha256(raw).hexdigest()
        if digest in identities:raise ValueError("duplicate source pixels in camera delivery")
        identities.add(digest)
        rows.append(dict(frame=stem,source_pixels_sha256=digest,**verify_pair(raw,sim,region,module=='gnd')))
    return dict(policy="camera-pixel-readback-v1",frames=rows)
