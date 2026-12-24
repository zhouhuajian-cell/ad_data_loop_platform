"""Train isolated native candidates on explicit labels. No service or production writes."""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import random
import sqlite3
import tempfile
import time
import zlib

import model_feedback as feedback
import perception_pipeline as core
from perception_learning import atomic
from perception_validation import audit, digest, read_json, score

VERSION="adaptive-models-1.1"


def clip_window(root,row,sensors=False):
    with closing(sqlite3.connect((root/"clips.db").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        record=db.execute("""SELECT e.evidence,e.confirmed,e.context,c.video FROM evidence_records e
            JOIN clips c ON c.id=e.id AND c.src_hash=e.source_hash
            WHERE c.active=1 AND e.id=? AND e.source_hash=?""",(row["uid"],row["source_hash"])).fetchone()
    if not record or record[3]!=row["group"]:
        raise ValueError("stale clip source")
    if hashlib.sha256(record[0]+record[1].encode()+(record[2] or b"")).hexdigest()!=row["evidence_revision"]:
        raise ValueError("stale clip evidence")
    frames=json.loads(zlib.decompress(record[0]))["detection"]["frames"]
    frames=frames[row["start"]:row["end"]+1]
    if (not 3<=len(frames)<=512 or any(f["index"]!=row["start"]+i or not f["source_sha256"]
                                     for i,f in enumerate(frames))):
        raise ValueError("invalid temporal source")
    if digest([f["source_sha256"] for f in frames])!=row["sha256"]:
        raise ValueError("temporal content changed")
    if sensors:
        return frames,json.loads(zlib.decompress(record[2])) if record[2] else {}
    return frames


def collect(profile,root,reserved):
    kind="event" if profile["family"]=="temporal" else "box"
    label=profile["label"]
    samples={}
    for item in feedback.latest(root,kind=kind):
        if not item["payload"] or item["label"]!=label:
            continue
        row=dict(item["payload"])
        key=row["sha256"]
        if key in reserved:
            continue
        if kind=="box":
            directory=root/item["source"]
            if not (directory/"config.json").is_file():
                continue
            cfg=read_json(directory/"config.json")
            if cfg.get("validation_only") or cfg.get("paint_trial"):
                continue
            truth=row.pop("boxes")
        else:
            frames=clip_window(root,row)
            if any(f["source_sha256"] in reserved for f in frames):
                continue
            truth=row.pop("answer")
            row["event"]=row["uid"]
        if key in samples and samples[key]["truth"][label]!=truth:
            raise ValueError("conflicting human annotations")
        samples[key]=dict(row,split="train",truth={label:truth},reviewer="human",revision=item["revision"])
    return list(samples.values())


def example(row,root,temporal):
    if temporal:
        if temporal=="sensors":
            return feedback.sequence(*clip_window(root,row,sensors=True))
        return feedback.sequence(clip_window(root,row))
    from perception_objects import read_image
    raw,im,_=read_image(row["path"])
    if hashlib.sha256(raw).hexdigest()!=row["sha256"]:
        raise ValueError("training image changed")
    return im


def fingerprint(profile):
    from perception_engine_release import checksum
    import torch
    import transformers
    import ultralytics
    names={"yolo":core.OBJECT_MODEL,"tsr":core.SIGN_MODEL,"world":core.WORLD,
           "dinov2":core.DINO,"grounding_dino":core.GROUND}
    paths=[]
    if profile["family"]!="temporal":
        paths=[p for p,size,_ in core.artifacts_for(names[profile["family"]]) if size]
        if not paths:
            raise ValueError("missing base model")
        if profile["family"]=="world":
            paths.append(core.checked_path("world_text"))
    return dict(version=VERSION,build=core.release_id(),profile=profile,
                training_code={name:checksum(Path(__file__).with_name(name+".py"))
                               for name in core.TRAINING_COMPONENTS},
                weights={p:checksum(p) for p in paths},torch=str(torch.__version__),
                ultralytics=ultralytics.__version__,transformers=transformers.__version__)


def validate(rows,profile,reserved):
    temporal=profile["family"]=="temporal"
    audit(rows,"event" if temporal else "box")
    for row in rows:
        if len(row["sha256"])!=64 or any(c not in "0123456789abcdef" for c in row["sha256"]):
            raise ValueError("invalid frame or sequence digest")
        if set(row["truth"])!={profile["label"]}:
            raise ValueError("review scope differs from training profile")
        if row["split"]=="train" and (row["sha256"] in reserved or not row.get("reviewer")):
            raise ValueError("reserved or unreviewed sample in training")
        if row["split"]=="test":
            raise ValueError("sealed tests must remain outside the update loop")
    if not 0<profile["threshold"]<1 or not 0<profile["lr"]<=.01 or not 1<=profile["epochs"]<=100:
        raise ValueError("invalid frozen training configuration")
    if profile.get("min_each",4)<4:
        raise ValueError("at least four positive and four negative examples are required")
    if not temporal and not (0<profile["nms"]<=1 and 128<=profile["size"]<=1536):
        raise ValueError("invalid detection configuration")


def freeze_splits(rows,path):
    """Withdrawals cannot transfer old train routes into validation or vice versa."""
    previous=read_json(path) if path.exists() else {}
    changed=False
    for r in rows:
        for field in ("sha256","group","video","event","near_duplicate","route"):
            if not r.get(field):
                continue
            k=digest([field,r[field]])
            if k in previous and previous[k]!=r["split"]:
                raise ValueError("historical split changed for "+field)
            if k not in previous:
                previous[k]=r["split"]
                changed=True
    if changed:
        atomic(path,previous)


def checkpoint(model,folder,summary):
    import torch
    from perception_engine_release import checksum
    path=folder/"delta.pt"
    if checksum(path)!=summary["checkpoint_sha256"]:
        raise ValueError("checkpoint hash mismatch")
    model.restore(torch.load(path,map_location="cpu",weights_only=True))


def train(profile,rows,root,out,identity,device="cpu",reserved=()):
    import torch
    import incremental_models as models
    from perception_engine_release import checksum
    if (profile!=identity["profile"] or os.getenv("PERCEPTION_CHANNEL")=="production"
            or os.getenv("PERCEPTION_SOCKET") or os.getenv("PERCEPTION_REQUIRE_SERVICE")=="1"):
        raise ValueError("training requires an isolated profile")
    validate(rows,profile,reserved)
    key=profile["label"]
    temporal=profile["family"]=="temporal"
    if temporal and profile.get("sensors"):
        temporal="sensors"
    scope=digest(identity)
    dest=out/scope
    dest.mkdir(parents=True,exist_ok=True)
    freeze_splits(rows,out/("splits-"+("event" if temporal else "box")+".json"))
    pointer=dest/"latest.json"
    prior=read_json(pointer) if pointer.exists() else {}
    signature=digest(sorted(rows,key=lambda r:r["sha256"]))
    if prior and prior["scope"]!=scope:
        raise ValueError("wrong training lineage")
    if prior.get("inputs")==signature:
        if prior.get("checkpoint_sha256") and checksum(dest/prior["id"]/"delta.pt")!=prior["checkpoint_sha256"]:
            raise ValueError("published training artifact changed")
        return prior
    training=[r for r in rows if r["split"]=="train"]
    members={r["sha256"]:digest(r) for r in training}
    counts=Counter(int(bool(r["truth"][key])) for r in training)
    session=digest([scope,signature,prior.get("id")])
    summary=dict(id=session,scope=scope,inputs=signature,counts=[counts[0],counts[1]],
                 family=profile["family"],label=key,parent=prior.get("id"),mode="shadow",eligible=False)
    if min(counts[0],counts[1])<profile.get("min_each",4) or len({r["group"] for r in training})<2:
        summary.update(status="waiting_for_labels")
        atomic(pointer,summary)
        return summary
    warm=bool(prior.get("members")) and all(members.get(k)==v for k,v in prior["members"].items())
    fresh=[r for r in training if not warm or r["sha256"] not in prior["members"]]
    old=[r for r in training if warm and r["sha256"] in prior["members"]]
    rng=random.Random(profile.get("seed",53))
    replay=rng.sample(old,min(len(old),max(8,len(fresh)))) if fresh else []
    torch.manual_seed(profile.get("seed",53))
    model=models.create(profile,device)
    evaluation=[r for r in rows if r["split"] in ("dev","regression")]
    def infer():
        return {r["sha256"]:{key:models.predict(model,example(r,root,temporal),profile)} for r in evaluation}
    # Evaluate the frozen reference before loading any previous candidate.
    if temporal or profile["family"]=="dinov2":
        baseline={r["sha256"]:{key:r["baseline"]} for r in evaluation if "baseline" in r}
    else:
        baseline=infer()
    if warm:
        checkpoint(model,dest/prior["id"],prior)
    optimizer=torch.optim.AdamW(model.parameters().values(),lr=profile["lr"],weight_decay=0)
    history=[]
    batch=fresh+replay
    for _ in range(profile["epochs"]):
        rng.shuffle(batch)
        for row in batch:
            history.append(model.step(example(row,root,temporal),row["truth"][key],optimizer))
    if batch and not any(norm>0 for _,norm in history):
        raise ValueError("no trainable signal")
    with tempfile.TemporaryDirectory(dir=dest) as temp:
        staged=Path(temp)
        torch.save(model.snapshot(),staged/"delta.pt")
        summary.update(checkpoint_sha256=checksum(staged/"delta.pt"),members=members,
                       update="incremental" if warm else "rebuild",added=len(fresh),
                       replayed=len(replay),steps=len(history))
        checkpoint(model,staged,summary)
        predictions=infer()
        report={}
        for split in ("dev","regression"):
            ids={r["sha256"] for r in evaluation if r["split"]==split}
            if not ids or not ids.issubset(baseline):
                report[split]={"blocked":["missing_reference_or_data"]}
                continue
            policy=dict(classes=[key],unit="event" if temporal else "box")
            report[split]=score(rows,{i:baseline[i] for i in ids},{i:predictions[i] for i in ids},policy,split)
        issues=[issue for result in report.values() for item in result.get("by_label",{}).values()
                for bucket in item.values() for issue in bucket["issues"]]
        if any(i.endswith("_regression") for i in issues):
            summary["status"]="regression_blocked"
        elif any(not result.get("by_label") for result in report.values()) or issues:
            summary["status"]="insufficient_evidence"
        else:
            summary["status"]="awaiting_acceptance"
        summary["issues"]=sorted(set(issues))
        summary["artifact_id"]=digest([scope,session,summary["checkpoint_sha256"]])
        inventory=[{k:r[k] for k in ("sha256","split","group","route","video","event",
                                    "near_duplicate","reviewer","revision","truth") if k in r} for r in rows]
        summary["inventory_sha256"]=digest(inventory)
        for name,content in (("identity",identity),("training",history),("baseline",baseline),
                             ("candidate",predictions),("report",report),("inventory",inventory),
                             ("summary",summary)):
            atomic(staged/(name+".json"),content)
        if fingerprint(profile)!=identity:
            raise ValueError("base weights or trainer changed during training")
        os.replace(staged,dest/session)
    atomic(pointer,summary)
    return summary


def scene_profiles(plan):
    """Opt-in discovery for event features represented in the existing GRU input."""
    if not plan.get("scene_language"):
        return []
    from scene_language import plan_scene,VERSION
    from scene_search import label_for
    template=plan["scene_language"]
    if not isinstance(template,dict) or set(template)!={"threshold","lr","epochs","min_each"}:
        raise ValueError("invalid shadow profile")
    explicit={p["label"] for p in plan["profiles"]}
    labels=set()
    for record in feedback.latest(Path(plan["clips"]),kind="event"):
        label=record["label"]
        entry=record["payload"]
        if not entry or label in explicit or not label.startswith("nl:") or entry.get("scene_version")!=VERSION:
            continue
        query=plan_scene(entry["scene_query"])
        if label_for(query)!=label or query["plan_id"]!=entry["plan_id"]:
            raise ValueError("feedback query mismatch")
        if all(b["targets"] and set(b["targets"])<={"person","car","truck","bus","bicycle","motorcycle"}
               and not b["exclude"] and not b["tags"] and not set(b["rule"])&{"min_m","max_m","ttc_s"}
               for b in query["branches"]):
            labels.add(label)
    return [dict(template,label=label,family="temporal",scene_version=VERSION) for label in sorted(labels)]


def main():
    import fcntl
    import torch
    p=argparse.ArgumentParser()
    p.add_argument("--plan",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--watch",type=int,default=0)
    p.add_argument("--device",choices=("cpu","cuda"),default="cpu")
    args=p.parse_args()
    if (args.watch<0 or os.getenv("PERCEPTION_SOCKET") or os.getenv("PERCEPTION_CHANNEL")=="production"
            or os.getenv("PERCEPTION_REQUIRE_SERVICE")=="1"):
        p.error("run training in an isolated process, outside the production service")
    args.out.mkdir(parents=True,exist_ok=True)
    lock=open(args.out/"trainer.lock","a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    torch.set_num_threads(2)
    plan=read_json(args.plan)
    if args.device=="cuda":
        # Cooperate with the existing scheduler and never grab a GPU mid-scan.
        gpu=open("/data/render_hybrid/.objtask.lock","a")
        if args.watch:
            p.error("continuous monitoring is CPU only")
        fcntl.flock(gpu,fcntl.LOCK_EX|fcntl.LOCK_NB)
    frozen=[(p,fingerprint(p)) for p in plan["profiles"]]
    if not frozen and not plan.get("scene_language"):
        raise ValueError("empty training plan")
    while True:
        reserved=set(read_json(plan["reserve"]))
        discovered=scene_profiles(plan)
        if discovered:
            from scene_search import reserved as held_out
            protected=reserved|held_out(Path(plan["clips"]))[2]
        for profile,identity in frozen+[(p,fingerprint(p)) for p in discovered]:
            try:
                root=Path(plan["clips" if profile["family"]=="temporal" else "screens"])
                excluded=protected if profile in discovered else reserved
                rows=collect(profile,root,excluded)
                if profile.get("manifest"):
                    rows.extend(read_json(profile["manifest"]))
                result=train(profile,rows,root,args.out,identity,args.device,excluded)
                print(json.dumps({k:v for k,v in result.items() if k!="members"},ensure_ascii=False),flush=True)
            except Exception as exc:
                if not args.watch:
                    raise
                print(json.dumps(dict(family=profile["family"],status="blocked",error=str(exc)[:300])),flush=True)
        if not args.watch:
            break
        time.sleep(args.watch)


if __name__=="__main__":
    main()
