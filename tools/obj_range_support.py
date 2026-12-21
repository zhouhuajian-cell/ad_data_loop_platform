"""Resolve depth ordering with current-frame point-supported vehicle envelopes."""
import numpy as np
import xml.etree.ElementTree as ET
from scipy.spatial.transform import Rotation


def support(rd,sd,foreground,xyz,K,R,t,xml,camera_name="cam_st_x2f_front"):
    from obj_occlusion_3d import project_lidar
    unknown=foreground & ~np.isfinite(rd) & np.isfinite(sd) & (sd>.05) & (sd<200)
    ys,xs=np.nonzero(unknown)
    if not len(xs):return 0
    sparse=project_lidar(xyz,K,R,t,rd.shape)
    rays=np.column_stack([xs,ys,np.ones(len(xs))])@np.linalg.inv(K).T
    R=np.asarray(R).reshape(3,3)
    t=np.asarray(t).reshape(3)
    depth=sd[ys,xs]
    lower=np.full(len(xs),np.inf)
    upper=np.full(len(xs),np.inf)
    conflict=np.zeros(len(xs),bool)
    source=ET.parse(xml)
    camera=source.find("./CaptureInfo/Lidar2CamParam/"+camera_name)
    if camera is None or camera.get("validFlag")!="1":return 0
    for n in source.findall("./LabelInfo/Vehicle/Object"):
        try:
            center=np.array([float(n.findtext("objW"+s)) for s in "xyz"])
            size=np.array([float(n.findtext("obj"+s)) for s in ("Length","Width","Height")])
            rot=Rotation.from_euler("xyz",[float(n.findtext("obj"+s)) for s in ("Roll","Pitch","Yaw")]).as_matrix()
        except (ValueError,TypeError):
            continue
        if not np.isfinite([center,size]).all() or min(size)<=0 or center[0]<1:continue
        c=R@center+t
        axes=R@rot
        origin=-c@axes
        direction=rays@axes
        direction[np.abs(direction)<1e-9]=1e-9
        a=(-size/2-origin)/direction
        b=(size/2-origin)/direction
        near=np.minimum(a,b).max(1)
        far=np.maximum(a,b).min(1)
        hit=(near>0)&(near<far)
        if not hit.any():continue
        # Ignore unsupported boxes as evidence. Never see through one.
        from scipy.spatial import cKDTree
        subset=xyz[np.max(np.abs(xyz-center),axis=1)<=np.linalg.norm(size)]
        inside=np.all(np.abs((subset-center)@rot)<=size/2+.08,axis=1)
        points=subset[inside]@R.T+t
        if len(points)<8 or np.min(points[:,2])<=0:
            conflict|=hit
            continue
        uv=points@np.asarray(K).T
        uv=uv[:,:2]/uv[:,2:]
        idx=np.rint(uv).astype(int)
        h,w=sd.shape
        valid=(idx[:,0]>=0)&(idx[:,0]<w)&(idx[:,1]>=0)&(idx[:,1]<h)
        u,v=idx[valid].T
        samples=uv[valid][foreground[v,u] & (np.abs(sparse[v,u]-points[valid,2])<.25)]
        if len(samples)<8:
            conflict|=hit
            continue
        distance=cKDTree(samples).query(np.column_stack((xs[hit],ys[hit])),k=3)[0][:,-1]
        supported=hit.copy()
        supported[hit]=distance<=32
        conflict|=hit & ~supported
        lower[supported]=np.minimum(lower[supported],near[supported])
        upper[supported]=np.minimum(upper[supported],far[supported])
    # Resolve only when the entire interval is strictly on one side. These
    # are order bounds, not LiDAR measurements or delivered sensor labels.
    ok=(~conflict)&np.isfinite(lower)&((upper+.6<depth)|(lower-.6>depth))
    rd[ys[ok],xs[ok]]=np.where(upper[ok]<depth[ok],upper[ok],lower[ok])
    return int(ok.sum())
