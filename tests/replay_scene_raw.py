"""Isolated fresh-frame replay; no projected class labels are read by this program."""
import os
import sys
import json
import sqlite3
from pathlib import Path
from collections import Counter
from contextlib import closing,ExitStack
import argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from scene_adapter import bound_models
import scene_raw,scene_mining,scene_quality,scene_language,scene_search
from perception_validation import digest


def main():
    parser=argparse.ArgumentParser()
    for field in ("root","manifest","out"):
        parser.add_argument(field,type=Path)
    args=parser.parse_args()
    os.nice(10)
    args.out.mkdir(exist_ok=True)
    plans={q:scene_language.plan_scene(q) for q in ("行人","货车","公交车","小车","骑行者")}
    batch=scene_language.plan_scene("行人或货车或小车或公交车")
    ids,videos,held=scene_search.reserved(args.root)
    manifest=json.loads(args.manifest.read_bytes())
    with closing(sqlite3.connect((args.root/"clips.db").resolve().as_uri()+"?mode=ro",uri=True)) as source,ExitStack() as lease:
        source.row_factory=sqlite3.Row
        model=None
        for i,x in enumerate(manifest):
            uid=x["uid"]
            if set(x)!={"uid","video","frames"} or uid in ids or x["video"] in videos:
                raise ValueError("bad source")
            path=args.out/(digest(x)+".json")
            if path.exists():
                continue
            row=source.execute("""SELECT c.id,c.project,c.src_hash,c.video,d.payload
               FROM clips c JOIN detail d USING(id) WHERE c.id=? AND c.active=1""",(uid,)).fetchone()
            if not row or digest(row["video"])!=x["video"]:
                raise ValueError("missing source")
            media=scene_mining._unpack(row["payload"])
            stripped={k:media[k] for k in ("frame_paths","frame_timestamps") if k in media}
            counts=Counter()
            if model is None or i%6==0:
                lease.close()
                model=lease.enter_context(bound_models("raw"))
            clip=scene_raw.build(dict(row,payload=scene_mining._pack(stripped)),batch,model,held,counts)
            identity=model.identity
            if clip is None or digest([f["source_sha256"] for f in clip["frames"]])!=x["frames"]:
                raise ValueError("frame mismatch")
            answers={}
            for query,plan in plans.items():
                events=scene_language.language_events(clip,plan)
                if events:
                    best=scene_quality.choose(clip,events,plan)
                    answers[query]=dict(frame=best["focus"].get("frame",best["keyframe"]),grade=best["focus"]["grade"])
            temp=path.with_suffix(".tmp")
            temp.write_text(json.dumps(dict(uid=uid,version=scene_quality.VERSION,raw_version=scene_raw.VERSION,
                                            model=identity,answers=answers,counts=counts)))
            os.replace(temp,path)
            if (i+1)%5==0:print(i+1,flush=True)


if __name__=="__main__":
    main()
