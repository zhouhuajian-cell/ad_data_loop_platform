"""One isolated detector session per batch runner. Never write platform state."""
import io
import os
import sys
import time
import hashlib
from contextlib import contextmanager
from pathlib import Path
import json
import cv2
import numpy as np

from tsr_p0_scan import digest, read, MODEL, PLATFORM

RUNS = Path("/data/models/tsr_sign_global/runs")
BASELINE = Path("/opt/ad_mining/tsr_sign.pt")
BASE_SHA = "4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd"
NAMES = "speed_limit prohibition warning mandatory guide signal crosswalk".split()
SHAPES = ("circle","square","triangle")
REPLACEMENT = {"circle":"speed_limit_50.png","square":"ro_road_sign_f06.png","triangle":"warning_slippery.png"}


class PinnedDetector:
    def __init__(self, path, sha):
        from ultralytics import YOLO
        if digest(path.read_bytes()) != sha:
            raise RuntimeError("unexpected QC model digest")
        self.net = YOLO(str(path))
        if self.net.task != "detect" or self.net.names != dict(enumerate(NAMES)):
            raise RuntimeError("detector contract changed")

    def predict(self, image, conf, verbose=False, imgsz=960, **kw):
        return self.net.predict(image, conf=conf, imgsz=imgsz, verbose=False, save=False,
                                iou=.7, device=0)

    __call__ = predict


class Supplement:
    """In-process equivalent to the QC3 worker for leased offline GPU batches."""
    def __init__(self):
        self.net = None
        self.frame = self.whole = None

    def check(self, jpeg, sha, bbox):
        from tsr_qc3_cpu import WEIGHT, SHA, _match
        if self.net is None:
            self.net = PinnedDetector(WEIGHT,SHA)
        if self.frame != sha:
            raw = Path(jpeg).read_bytes()
            if digest(raw) != sha:
                raise ValueError("QC3 JPEG identity")
            self.image = cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
            self.frame,self.whole = sha,None
        from eval_square_qc3 import predict
        # eval_square_qc3 uses device=0, .35 proposal floor. Apply the .75 cut before matching.
        def filtered(box=None):
            return [d for d in predict(self.net.net,self.image,box,.35) if d[1] >= .75]
        result = _match(bbox, filtered(bbox), "crop")
        if result["matched"]:
            return result
        if self.whole is None:
            self.whole = filtered()
        return _match(bbox, self.whole, "full")


@contextmanager
def session():
    from rc10m_infer import WEIGHT, POLICY, ARM, HOME
    sys.path[:0] = [str(RUNS/p) for p in ("rc10_1228/src","tsr-recovery-rc8-20261227/pkg01",
        "tsr-single-rc9-20261227/src","v4-rc5-20261227","v4-rc3-20261226/rc4",
        "v4-rc3-20261226","tsr-first-stage-20261227","v3-ro-20261226")]
    from tsr_training_guard import training_lease
    from tsr_rc8_forward import infer
    from tsr_rc8_eval import attach,select
    from tsr_rc8_features import encoder
    from tsr_rc8_face import checked_heads
    from tsr_rc10_detector import Arm
    import torch
    from ultralytics import YOLO
    from PIL import Image
    # Only the approved renderer and its original QC modules may be resolved here.
    sys.path.insert(0,str(PLATFORM))
    import perception_pipeline
    perception_pipeline.service_endpoint=lambda:None
    import perception_rpc
    if perception_rpc.endpoint() or not torch.cuda.is_available():
        raise RuntimeError("expected an isolated GPU")
    import auto_qc, quality_contract, tsr_engine
    import tsr_qc3_cpu
    from rc10m_loop import verify_render
    from tsr_shape_guard import protect_neighbors
    from tsr_sign_render import render_sign
    for m in (quality_contract,tsr_engine,tsr_qc3_cpu):
        if Path(m.__file__).resolve().parent != PLATFORM:
            raise RuntimeError("unapproved module: "+str(m.__file__))
    torch.set_num_threads(2)
    if torch.get_num_interop_threads()!=1:
        torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    weights = ARM/"fit/fit/weights/best.pt"
    policy = ARM/"policy/policy.json"
    if digest(weights.read_bytes())!=WEIGHT or digest(policy.read_bytes())!=POLICY:
        raise ValueError("detector version changed")
    state = read(policy)
    params = dict(state["choice"]["params"],cut=.001)
    with training_lease(), torch.inference_mode():
        torch.cuda.set_per_process_memory_fraction(.60)
        detector=PinnedDetector(BASELINE,BASE_SHA)
        auto_qc._get_model = quality_contract._get_model = lambda *a,**k: detector
        model = YOLO(str(weights))
        Arm("rc10m").check(model.model)
        enc = encoder("cuda")
        heads = checked_heads(HOME/"heads1",state["face"])
        class RC:
            def infer(self, path, sha):
                raw=Path(path).read_bytes()
                if digest(raw)!=sha:
                    raise ValueError("rendered JPEG changed")
                with Image.open(io.BytesIO(raw)) as im:
                    frame=np.asarray(im.convert("RGB"))[:,:,::-1].copy()
                pred = infer(model,frame,1536,0,"tiles")
                pred.update(single_front=True,sha=sha)
                hits = attach([(frame,pred)],enc,heads)[0]["hits"]
                return [dict(bbox=list(map(int,h["box"])),conf=float(h["score"]))
                        for h in select(hits,params,WEIGHT)], False
        yield Engine(detector,RC(),Supplement(),verify_render,render_sign,protect_neighbors,tsr_engine.check_frame)


def catalog(country):
    from tsr_shape_guard import allowed_material,asset_geometry,VERIFIED_SPEED
    from rc10m_countries import country_folder, rules
    if country not in rules()["existing"]:
        raise ValueError("country requires prior manual onboarding")
    from batch_replace import tsr_mod
    root=country_folder("/data/tsr_library_v2" if country!="DE" else "/data/tsr_library",country)
    pools={s:[] for s in SHAPES}
    seen=set()
    for p in sorted(root.glob("*.png")):
        if p.is_symlink() or p.resolve().parent!=root.resolve() or not allowed_material(str(p)):
            continue
        sha=digest(p.read_bytes())
        verified=(country,sha) in VERIFIED_SPEED
        if country=="DE" and not verified:
            continue
        if sha in seen:
            continue
        shape,direction=asset_geometry(str(p))
        if shape not in pools:
            continue
        name=tsr_mod.normalize_class_name(p.stem)
        if verified:
            name="speed_limit_%s"%VERIFIED_SPEED[(country,sha)]
        pools[shape].append(dict(material=p.name,path=str(p),sha256=sha,shape=shape,
                                 direction=direction,semantic_verified=verified,**{"class":name}))
        seen.add(sha)
    if not seen:
        raise ValueError("no usable materials for country")
    return pools


def choices(pools,shape,seed):
    # Stable first attempt, then content-distinct alternatives on failure only.
    return sorted(pools.get(shape,[]),key=lambda x:(x["material"]!=REPLACEMENT.get(shape),
                  digest((seed+x["sha256"]).encode())))[:5]


def plain(obj):
    if isinstance(obj,np.generic):
        return obj.item()
    if isinstance(obj,np.ndarray):
        return obj.tolist()
    raise TypeError(type(obj).__name__)


def checked_image(frame):
    data=Path(frame["path"]).read_bytes()
    if digest(data)!=frame["sha256"]:
        raise ValueError("source_changed")
    im=cv2.imdecode(np.frombuffer(data,np.uint8),1)
    if im is None or im.shape[:2]!=(frame["height"],frame["width"]):
        raise ValueError("source_geometry_changed")
    return im


def overlaps(a,b):
    return max(a[0],b[0])<min(a[2],b[2]) and max(a[1],b[1])<min(a[3],b[3])


class Engine:
    def __init__(self,detector,rc,supplement,verify,render,protect,check):
        self.detector,self.rc,self.supplement=detector,rc,supplement
        self.verify,self.render,self.protect,self.check=verify,render,protect,check
        self.assets={}

    def apply(self,image,target,neighbors,material):
        sha=material["sha256"]
        if sha not in self.assets:
            raw=Path(material["path"]).read_bytes()
            if digest(raw)!=sha:
                raise ValueError("material_changed")
            self.assets[sha]=cv2.imdecode(np.frombuffer(raw,np.uint8),-1)
        cv2.setRNGSeed(1229)
        np.random.seed(1229)
        box=target["box"]
        candidate,info=self.render(image,box,self.assets[sha],target["shape"],neighbors=neighbors)
        if not info.get("ok"):
            return None,info.get("reason") or "geometry_rejected"
        bbox=[int(round(float(x))) for x in info["bbox"]]
        x,y,r,b=map(int,info.get("blend_bbox",info["bbox"]))
        if not (0<=x<r<=image.shape[1] and 0<=y<b<=image.shape[0]):
            return None,"invalid_placement"
        patch=candidate[y:b,x:r]
        changed=np.any(patch!=image[y:b,x:r],axis=2)
        safe=self.protect(changed,[x,y,r,b],box,neighbors)
        if safe is None or not safe.any():
            return None,"neighbor_or_empty"
        if info.get("face_hull") and (changed & ~safe).any():
            face=np.zeros_like(changed,dtype=np.uint8)
            cv2.fillConvexPoly(face,np.int32(info["face_hull"]),1)
            if (changed & ~safe & (face>0)).any():
                return None,"neighbor_overlap"
        output=image.copy()
        output[y:b,x:r][safe]=patch[safe]
        obj=dict(target_id=target["target_id"],bbox=bbox,source_bbox=box,shape=target["shape"],
                 scene_shape=target["shape"],material=material["material"],material_sha256=sha,
                 renderer=info["renderer"],semantic_verified=material["semantic_verified"],
                 **{"class":material["class"]})
        return output,obj

    def attempt(self, original, frame, plan, folder):
        """Render a complete frame from the original and test the exact bytes once."""
        from render_selected import annotate_squares, supplement_squares, square_counts
        from tsr_shape_guard import source_triangle_orientation
        image=original.copy()
        objects=[]
        attempted=[]
        info=dict(rendered=False,passed=False,route="hold",targets=attempted)
        for target,material in plan:
            tid=target["target_id"]
            other=[t["box"] for t in frame["targets"] if t["target_id"]!=tid]
            other += [o["bbox"] for o in objects]
            entry=dict(target_id=tid,material=material["material"],material_sha256=material["sha256"])
            attempted.append(entry)
            if target["shape"]=="triangle" and source_triangle_orientation(original,target["box"])!=material.get("direction"):
                entry["reason"]="triangle_orientation_mismatch"
                continue
            updated, obj=self.apply(image,target,other,material)
            if updated is None:
                entry["reason"]=obj
                continue
            if any(overlaps(obj["bbox"],prev["bbox"]) for prev in objects):
                entry["reason"]="overlap_previous"
                continue
            image=updated
            objects.append(obj)
            entry["reason"]="rendered"
        if not objects:
            return dict(info,reason=attempted[0]["reason"] if attempted else "no_asset")
        good, buf=cv2.imencode(".jpg",image,[cv2.IMWRITE_JPEG_QUALITY,95])
        if not good:
            raise RuntimeError("encode_failed")
        raw=buf.tobytes()
        delivered=cv2.imdecode(buf,cv2.IMREAD_COLOR)
        sha=digest(raw)
        info.update(rendered=True,objects=objects,image_sha256=sha)
        status,records=self.check(original,delivered,objects)
        info["records"]=records
        if len(records)!=len(objects):
            raise ValueError("partial QC records")
        if status=="failed":
            return dict(info,reason=next((r["reason"] for r in records if r["status"]=="failed"),"quality_failed"))
        if any(r.get("context_error") is not None or r.get("reason") in ("inference_failed","model_unavailable") for r in records):
            raise RuntimeError("independent_qc_unavailable")
        # Deliver the same bytes that the detectors saw, never re-encode.
        folder.mkdir(parents=True,exist_ok=True)
        file=folder/(sha+".jpg")
        if not file.exists():
            with file.open("xb") as stream:
                stream.write(raw)
        # Historical SK OTHER scores are classifier scores, not the RC10M detector cut.
        rc_cut=frame["cut"]
        if frame["model"] not in (MODEL,"original_tsr_xml"):
            from rc10m_countries import rules,threshold
            rc_cut=threshold(frame["country"],rules())
        if self.verify(self.rc,str(file),objects,rc_cut)!=sha:
            raise ValueError("verification JPEG mismatch")
        counts=square_counts()
        annotate_squares(original,delivered,objects,records,counts,lambda:self.detector)
        supplement_squares(objects,records,counts,self.supplement,str(file),sha)
        info["image"]=str(file)
        info["squares"]=counts
        rc=all(o["rc10m_check"]["matched"] for o in objects)
        info["quality"]=dict(status=status,passed=status=="passed",rc10m=rc,
                             detector=BASE_SHA,cut=rc_cut,min_iou=.50)
        if any(o.get("square_qc",{}).get("defects") for o in objects):
            return dict(info,reason="defect_hint")
        if status!="passed":
            routes=[o["qc3_check"]["route"] for o in objects if "qc3_check" in o]
            if counts["qc3_unavailable"]:
                raise RuntimeError("supplement_unavailable")
            route="exception" if "exception" in routes else ("candidate" if "candidate" in routes else "hold")
            return dict(info,reason="independent_unmatched",route=route)
        if not rc:
            return dict(info,reason="rc10m_unmatched",route="exception")
        if any(o.get("square_qc",{}).get("semantic")=="conflict" for o in objects):
            return dict(info,reason="semantic_conflict",route="exception")
        if frame["country"]=="DE" and any(
            not o["semantic_verified"] or (r.get("full_frame_check") or r.get("model_check") or {}).get("class_id")!=0
            for o,r in zip(objects,records)):
            return dict(info,reason="speed_check_failed",route="exception")
        return dict(info,reason="ok",passed=True,route="passed")


def process(engine,frame,pools,folder,max_rounds=5):
    """First passing complete attempt wins. Never overwrite a successful JPEG."""
    image=checked_image(frame)
    items=[(t,choices(pools,t["shape"],t["target_id"])) for t in frame["targets"] if t["usable"]]
    if not items:
        raise ValueError("no_usable_target")
    attempts=[]
    plans=set()
    def try_once(plan):
        key=tuple((o["target_id"],m["sha256"]) for o,m in plan)
        if not key or key in plans:
            return False
        plans.add(key)
        result=engine.attempt(image,frame,plan,folder)
        result["number"]=len(attempts)+1
        attempts.append(result)
        return result["passed"]
    for n in range(max_rounds):
        if try_once([(t,choices[n]) for t,choices in items if n<len(choices)]):
            break
    if attempts and not attempts[-1]["passed"] and len(items)>1:
        # For an inseparable multi-edit rejection keep all neighbors as protected
        # source targets and try the strongest singles; never combine prior outputs.
        for t,options in sorted(items,key=lambda z:-z[0]["score"])[:3]:
            if options and try_once([(t,options[0])]):
                break
    if not attempts:
        attempts.append(dict(number=1,rendered=False,passed=False,route="hold",reason="no_asset",targets=[]))
    last=attempts[-1]
    result=dict(frame_id=frame["frame_id"],status="passed" if last["passed"] else "failed",
                attempts=attempts,reason=last["reason"],route=last["route"])
    if last["passed"]:
        result["record"]=dict(frame=frame,**{k:last[k] for k in ("image","image_sha256","objects","quality")})
    return json.loads(json.dumps(result,default=plain,allow_nan=False))
