"""Offline read-only production asset inventory. Never grant training eligibility from votes."""
import argparse, collections, hashlib, json, re
from pathlib import Path
import cv2
import numpy as np


def inspect(path, kind, index):
    from tsr_shape_guard import MISLABELED
    data=path.read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    row=dict(path=str(path),kind=kind,sha256=digest,status="review",issues=[])
    if kind=="obj":
        import trimesh
        mesh=trimesh.load(str(path),force="mesh",process=False)
        if mesh.extents is None:raise ValueError("empty_mesh")
        dims=mesh.extents[[0,2,1]]  # glTF Y-up -> production length/width/height
        if not len(mesh.faces) or not np.isfinite(mesh.vertices).all() or min(dims)<=0:
            raise ValueError("invalid_mesh")
        row.update(dimensions=dims.tolist(),faces=len(mesh.faces))
        meta=index.get(str(path))
        if not meta:row["issues"].append("missing_index")
        else:
            row["category"]=meta.get('true_class')
            if not np.allclose(dims,meta.get('lwh',[]),atol=.08,rtol=.1):
                row["issues"].append("check_scale_axes")
        return row
    image=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_UNCHANGED)
    if image is None or image.ndim!=3 or image.shape[2] not in (3,4):
        raise ValueError("invalid_image")
    h,w=image.shape[:2]
    row["size"]=[w,h]
    alpha=image[:,:,3] if image.shape[2]==4 else np.full((h,w),255,np.uint8)
    if not alpha.any():raise ValueError("transparent")
    if kind=="gnd":
        meta=json.loads((path.parent/"meta.json").read_bytes())
        if meta.get("key")!=path.parent.name or path.name not in meta.get("files",[]) or meta.get('size')!=[w,h]:
            row["issues"].append("texture_metadata")
        if not meta.get("license"):row["issues"].append("missing_license")
        return row
    if digest in MISLABELED:
        row["status"]="blocked"
        row["issues"].append("known_wrong_semantics")
    if image.shape[2]!=4:row["issues"].append("no_alpha")
    if min(h,w)<24:row["issues"].append("low_resolution")
    mask=(alpha>32).astype(np.uint8)
    count,_,stats,_=cv2.connectedComponentsWithStats(mask)
    if count>2 and np.sum(stats[1:,4]>max(32,.03*mask.sum()))>1:row["issues"].append("multiple_components")
    speed=re.fullmatch(r"speed_limit_(\d+)(?:_v\d+)?(?:_circ)?",path.stem)
    if speed:
        row["claimed_speed"]=int(speed[1])
        if not .8<=w/h<=1.25 or not .56<mask.mean()<.91:row["issues"].append("check_speed_outline")
    return row


def run(out,root,only=None):
    from tsr_shape_guard import VERIFIED_SPEED
    model=root/'assets_global/OBJ_3D'
    index={}
    for f in model.glob('asset_index_obj3d*.json'):
        for meta in json.loads(f.read_bytes())['assets']:index[meta['path']]=meta
    groups=[("tsr",root/name,"*.png") for name in ("tsr_library_v2","tsr_library","tsr_library_v3")]
    groups.extend([("gnd",root/'gnd_assets',"*.png"),("obj",model/'canonical',"*.glb")])
    seen=set()
    with out.open('w',encoding='utf8') as dest:
        for kind,folder,glob in groups:
            if only and kind!=only:continue
            counts=collections.Counter()
            for path in sorted(folder.rglob(glob)):
                try:
                    row=inspect(path,kind,index)
                    digest=row["sha256"]
                    row["duplicate"]=digest in seen
                    seen.add(digest)
                    if (path.parent.name,digest) in VERIFIED_SPEED:
                        row["status"]="verified_material"
                except Exception as exc:
                    row=dict(kind=kind,path=str(path),status="blocked",issues=[str(exc)[:140]])
                    if path.is_file():
                        try:row["sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
                        except OSError:pass
                counts[row['status']]+=1
                dest.write(json.dumps(row,ensure_ascii=False)+'\n')
            dest.flush()
            print(folder,dict(counts),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--root",type=Path,default=Path('/data'))
    p.add_argument("--only",choices=["tsr","gnd","obj"])
    args=p.parse_args()
    run(args.output,args.root,args.only)
