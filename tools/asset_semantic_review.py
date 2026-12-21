"""Content-addressed, resumable two-encoder audit. Votes never issue certificates."""
import argparse, hashlib, io, json, os
from pathlib import Path
import numpy as np
from PIL import Image

os.environ.setdefault("PYOPENGL_PLATFORM","egl")
CLASSES={
    "tsr":"maximum_speed_limit end_of_speed_limit warning mandatory_direction prohibition parking pedestrian_crossing traffic_light stop yield street_name information_direction motorway railway_crossing temporary_construction supplementary_plate unrelated_or_blank",
    "gnd":"arrow_left arrow_right arrow_straight crosswalk_zebra double_yellow hatch_zone lane_dashed_white lane_dashed_yellow lane_solid_white lane_solid_yellow road_edge_white speed_bump stop_line unrelated_or_blank",
    "obj":"pedestrian truck car van suv motorcycle bicycle bus pickup forklift traffic_cone scooter wheelbarrow rider barrier traffic_barrel unrelated_or_empty"
}


def views(data):
    import trimesh,pyrender
    mesh=trimesh.load(io.BytesIO(data),file_type="glb",force="mesh",process=False)
    mesh.apply_translation(-mesh.bounding_box.centroid)
    mesh.apply_scale(1./np.linalg.norm(mesh.extents))
    scene=pyrender.Scene(bg_color=[.5,.5,.5,1.],ambient_light=[.4,.4,.4])
    scene.add(pyrender.Mesh.from_trimesh(mesh,smooth=False))
    camera=scene.add(pyrender.PerspectiveCamera(yfov=np.pi/4))
    light=scene.add(pyrender.DirectionalLight(color=np.ones(3),intensity=2.))
    renderer=pyrender.OffscreenRenderer(384,384)
    try:
        for angle in (.65,2.25):
            pose=trimesh.transformations.rotation_matrix(angle,[0,1,0])@trimesh.transformations.rotation_matrix(-.24,[1,0,0])
            pose[:3,3]=pose[:3,2]*1.55
            scene.set_pose(camera,pose)
            scene.set_pose(light,pose)
            color,depth=renderer.render(scene)
            if np.count_nonzero(depth)<256:raise ValueError("empty render")
            yield Image.fromarray(color)
    finally:
        renderer.delete()


def review(source,out):
    import clip_ru_crop_semantics as models
    for kind,labels in CLASSES.items():
        models.PROMPTS[kind]={k:{"tsr":"traffic sign showing ","gnd":"road marking showing ","obj":"3D model of a "}[kind]+k.replace("_"," ") for k in labels.split()}
    model=models.Classifier()
    seen=set()
    if out.exists():
        for line in out.open():
            row=json.loads(line)
            if row.get("votes"):seen.add((row["kind"],row["sha256"]))
    rows=list(map(json.loads,source.open()))
    with out.open("a") as dest:
        for kind in ("gnd","obj","tsr"):
            batch=[]
            def flush():
                if not batch:return
                votes=iter(model.score(kind,[image for _,images in batch for image in images]))
                for item,images in batch:
                    result=[next(votes) for _ in images]
                    labels={v["label"] for pair in result for v in pair}
                    agreed=len(labels)==1 and all(len(p)>=2 for p in result)
                    print(json.dumps(dict(item,votes=result,consensus=next(iter(labels)) if agreed else None)),file=dest)
                dest.flush()
                batch.clear()
            for row in rows:
                if row["kind"]!=kind or row["status"]=="blocked":continue
                key=(kind,row["sha256"])
                if key in seen:continue
                path=Path(row["path"])
                item=dict(kind=kind,sha256=key[1],path=str(path),policy="dual-view-v1")
                try:
                    raw=path.read_bytes()
                    if hashlib.sha256(raw).hexdigest()!=key[1]:raise ValueError("revision changed")
                    if kind=="obj":images=list(views(raw))
                    else:
                        rgba=Image.open(io.BytesIO(raw)).convert("RGBA")
                        image=Image.new("RGB",rgba.size,"gray")
                        image.paste(rgba,mask=rgba.getchannel("A"))
                        images=[image]
                except Exception as exc:
                    print(json.dumps(dict(item,error=str(exc)[:180])),file=dest,flush=True)
                    continue
                seen.add(key)
                batch.append((item,images))
                if len(batch)>= (4 if kind=="obj" else 16):flush()
            flush()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("inventory",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    review(args.inventory,args.out)
