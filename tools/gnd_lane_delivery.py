"""Lane-only augmentation in the source camera grid. No label interpolation."""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np

PALETTE = np.array([[0,0,0],[0,255,0],[232,35,244]],np.uint8)


def merge(original, paint, erase):
    if original is None or original.dtype != np.uint8 or original.shape != paint.shape+(3,):
        raise ValueError("lane label dimensions")
    if erase.shape != paint.shape or not np.isin(paint,[0,1,2]).all():
        raise ValueError("invalid edit mask")
    if not np.logical_or.reduce([(original==c).all(2) for c in PALETTE]).all():
        raise ValueError("unknown lane palette")
    result = original.copy()
    result[erase.astype(bool)] = 0
    result[paint>0] = PALETTE[paint[paint>0]]
    return result


def repaint(raw, gt):
    if raw is None or gt is None or raw.shape != gt.shape:
        raise ValueError("source/label size mismatch")
    # Refinish only the bright core of an annotated marking. Preserve edges,
    # texture, surrounding shadows and the original geometry.
    gray = cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY)
    contrast = gray.astype(float)-cv2.GaussianBlur(gray,(0,0),10)
    active = gt.any(2) & (contrast>10) & (gray<235)
    paint = np.zeros(gray.shape,np.uint8)
    for idx in (1,2):
        paint[active & (gt==PALETTE[idx]).all(2)] = idx
    merged = merge(gt,paint,np.zeros_like(gray))
    if np.count_nonzero(paint)<256:
        raise ValueError("insufficient visible lane support")
    out = raw.copy()
    values = out[paint>0].astype(float)
    out[paint>0] = np.rint(values+.24*(245-values)).astype(np.uint8)
    return out,merged,paint


def pair(source,stem):
    if Path(stem).name!=stem or not stem:
        raise ValueError("invalid frame")
    return source/'img_ori'/(stem+'.jpg'),source/'seg_lane'/(stem+'.png')


def render(source,out,stems):
    from task_provenance import write_provenance
    from production_perception import prepare_task
    from perception_pipeline import release_record
    source=source.resolve()
    if not stems or len(set(stems))!=len(stems):
        raise ValueError("missing or repeated frame")
    inputs,labels=zip(*(pair(source,s) for s in stems))
    out.mkdir(parents=True,exist_ok=False)
    cfg=dict(profile="lane_repaint_v1",source=str(source),frames=stems)
    (out/'config.json').write_text(json.dumps(cfg))
    versions=json.loads((Path(__file__).resolve().parents[1]/'dashboard/release_versions.json').read_bytes())['versions']
    write_provenance(str(out),out.name,"GND",str(source),cfg,versions,
                     source_paths=list(map(str,inputs)),companion_paths=list(map(str,labels)))
    prepare_task(out)
    (out/'annotations').mkdir()
    for stem,im,gt in zip(stems,inputs,labels):
        sim,seg,paint=repaint(cv2.imread(str(im)),cv2.imread(str(gt)))
        for suffix,img in [('_gnd',sim),('_labels',seg),('_paint',paint)]:
            if not cv2.imwrite(str(out/(stem+suffix+'.png')),img):
                raise IOError(stem)
        ann=dict(frame=stem,image=stem+"_gnd.png",source_path=str(im),synthetic_pixels=int(np.count_nonzero(paint)),
                 image_space="original_distorted",profile=cfg['profile'])
        (out/'annotations'/(stem+'.json')).write_text(json.dumps(ann))
    (out/'trajectory_manifest.json').write_text(json.dumps(dict(frames_requested=len(stems),profile=cfg['profile'],perception_release=release_record('gnd-lane'))))


def export_frame(job,ann,stage,cfg):
    import shutil
    stem=ann['frame']
    if stem not in cfg['frames'] or ann['profile']!=cfg['profile']:
        raise ValueError("frame outside production selection")
    src,gt=pair(Path(cfg['source']),stem)
    raw=cv2.imread(str(src))
    original=cv2.imread(str(gt))
    sim,merged,paint=repaint(raw,original)
    if not np.array_equal(merged,original) or ann['synthetic_pixels']!=np.count_nonzero(paint):
        raise ValueError("lane geometry changed")
    packet=Path(stage)/stem
    packet.mkdir()
    for suffix,img,name in [('_gnd',sim,'img_rec'),('_labels',merged,'seg_lane'),('_paint',paint,'edit_mask')]:
        f=Path(job)/(stem+suffix+'.png')
        if not np.array_equal(cv2.imread(str(f),-1),img):
            raise ValueError("lane replay mismatch: "+name)
        (packet/name).mkdir()
        shutil.copyfile(f,packet/name/(stem+'.png'))
    (packet/'img_ori').mkdir()
    shutil.copyfile(src,packet/'img_ori'/src.name)
    return dict(frame=stem,synthetic_pixels=ann['synthetic_pixels'],labels_complete=True,
                training_eligible=True,scope="camera_lane_segmentation",image_space="original_distorted")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("frames",nargs="+")
    args=p.parse_args()
    render(args.source,args.out,args.frames)
