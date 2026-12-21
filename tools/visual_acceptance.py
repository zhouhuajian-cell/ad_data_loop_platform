"""Independent delivered-image review. Does not grant training eligibility."""
import argparse, json
from pathlib import Path
import xml.etree.ElementTree as ET
import cv2
import numpy as np
from PIL import Image


def lane(image,edit):
    if image is None or edit is None or image.shape[:2]!=edit.shape or not edit.any():
        raise ValueError("invalid lane input")
    g=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY).astype(np.float32)
    delta=(g-cv2.blur(g,(23,23)))[edit>0]
    contrast=float(np.median(delta))
    clipping=float(np.mean(g[edit>0]>=254))
    return dict(contrast=contrast,clipping=clipping,review=contrast<6 or clipping>.05)


def crops(root,d):
    for row in d["frames"]:
        stem=row["frame"]
        if d["module"]=="tsr":
            rgb=Image.open(root/(stem+".jpg")).convert("RGB")
            group=ET.parse(root/(stem+".xml")).findall("LabelInfo/TrafficSign/Object")
            for node in group[-row["objects"]:]:
                rect=tuple(int(float(node.get(k))) for k in ("edgePts00X","edgePts00Y","edgePts01X","edgePts01Y"))
                yield stem,str(int(float(node.get("fValue")))),rgb.crop(rect),None
        else:
            camera=next(root.glob("*/cam*_sim"))
            frame=cv2.imread(str(camera/(stem+".jpg")))
            raw=cv2.imread(str(camera.parent/camera.name[:-4]/(stem+".jpg")))
            folder="label_lidar_hs_pandar128_topmiddle"
            native=ET.parse(camera.parent/folder/(stem+".xml"))
            delivered=ET.parse(camera.parent/(folder+"_sim")/(stem+".xml"))
            ids={n.findtext("uuid") for n in native.findall(".//LabelInfo/*/Object")}
            obj,=[n for n in delivered.findall(".//LabelInfo/*/Object") if n.findtext("uuid") not in ids]
            cal=native.find("./CaptureInfo/Lidar2CamParam/"+camera.name[:-4])
            def params(key,n):
                return np.array([float(cal.findtext(key+str(i))) for i in range(n)])
            from scipy.spatial.transform import Rotation
            rot=Rotation.from_euler("xyz",[float(obj.findtext("obj"+a)) for a in ("Roll","Pitch","Yaw")])
            center=np.array([float(obj.findtext("objW"+a)) for a in "xyz"])
            dims=np.array([float(obj.findtext("obj"+a)) for a in ("Length","Width","Height")])
            from itertools import product
            points=rot.apply(np.array(list(product([-.5,.5],repeat=3)))*dims)+center
            uv=cv2.projectPoints(points,params("rotation_vector",3),params("translation_vector",3),
                    params("intrinsic_matrix",9).reshape(3,3),params("distortion_coeffs",8))[0].reshape(-1,2)
            if not np.isfinite(uv).all():raise ValueError("invalid projection")
            x,y=np.maximum(0,np.floor(uv.min(0)).astype(int))
            r,b=np.minimum(frame.shape[1::-1],np.ceil(uv.max(0)).astype(int))
            if r<=x or b<=y or not np.any(cv2.absdiff(frame[y:b,x:r],raw[y:b,x:r])>35):
                raise ValueError("no subject in projected region")
            camera_center=-cv2.Rodrigues(params("rotation_vector",3))[0].T@params("translation_vector",3)
            to_camera=camera_center-center
            dot=float(np.dot(rot.as_matrix()[:,0],to_camera)/max(.01,np.linalg.norm(to_camera)))
            orientation=("front" if dot>.8 else "rear" if dot<-.8 else None)
            yield stem,obj.get("kind"),Image.fromarray(frame[y:b,x:r,::-1]),orientation


def review(manifests,out):
    classifier=None
    with out.open("x") as dest:
        for manifest in manifests:
            d=json.loads(manifest.read_bytes())
            root=manifest.parent
            kind=d["module"]
            if kind=="gnd":
                for row in d["frames"]:
                    stem=row["frame"]
                    result=lane(cv2.imread(str(root/stem/"img_rec"/(stem+".png"))),
                                cv2.imread(str(root/stem/"edit_mask"/(stem+".png")),-1))
                    print(json.dumps(dict(result,frame=stem,job=d["job"])),file=dest)
                continue
            if classifier is None:
                import clip_ru_crop_semantics as models
                from asset_semantic_review import CLASSES
                models.PROMPTS["obj"]={c:"a real "+c.replace("_"," ")+" on a road" for c in CLASSES["obj"].split()}
                models.PROMPTS["tsr"]={str(k):"a circular maximum speed limit sign displaying the number "+str(k) for k in range(5,151,5)}
                models.PROMPTS["tsr"].update(other="a blurry sign without legible digits",end="end of speed restriction")
                models.PROMPTS["heading"]={"front":"front view of a vehicle showing its grille and headlights",
                                           "rear":"rear view of a vehicle with trunk and red tail lights",
                                           "side":"side view of a vehicle or obscured vehicle"}
                classifier=models.Classifier()
            batch=list(crops(root,d))
            images=[b[2] for b in batch]
            directions=classifier.score("heading",images) if kind=="obj" else [[] for _ in batch]
            labels=classifier.score(kind,images)
            if not batch or len(labels)!=len(batch) or len(directions)!=len(batch):
                raise ValueError("missing visual checks")
            for (stem,expected,_,heading),votes,orientation in zip(batch,labels,directions):
                ok=len(votes)>=2 and all(v["label"]==expected for v in votes)
                if heading is not None:
                    ok=ok and len(orientation)>=2 and all(v["label"]==heading for v in orientation)
                print(json.dumps(dict(frame=stem,job=d["job"],expected=expected,votes=votes,
                    heading=heading,orientation=orientation,review=not ok)),file=dest)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("manifests",type=Path,nargs="+")
    args=parser.parse_args()
    review(args.manifests,args.out)
