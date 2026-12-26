"""Discover per-country materials for human review. No filename ever grants release approval."""
from pathlib import Path
import json
import re
import shutil

from tsr_country import COUNTRIES,digest,taxonomy

FILE_CODES = {
    "prohibition_no_entry":"Ban_NoEntry",
    "prohibition_no_left":"Ban_TurnLeft",
    "prohibition_no_right":"Ban_TurnRight",
    "prohibition_no_u_turn":"Ban_Turn",
    "prohibition_no_overtaking":"Ban_Overtaking",
    "prohibition_stop":"Ban_Stop",
    "warning_children":"Warning_Child",
    "warning_pedestrian":"Warning_SideWalk",
    "warning_roadwork":"Warning_ConstructionSign",
    "warning_turn_left":"WARNING_TURNLEFT",
    "warning_turn_right":"WARNING_TURNRIGHT",
    "warning_winding_road":"WARNING_WINDINGROAD",
}


def identify(file):
    stem=re.sub(r"_(tri|circ|oct|rect|sq|dia)$","",file.stem)
    stem=re.sub(r"_(v|x)\d+$","",stem)
    speed=re.fullmatch("speed_limit_([0-9]{1,3})",stem)
    if speed and 5<=int(speed[1])<=130:
        return "max_speed",int(speed[1])
    return FILE_CODES.get(stem),None


def collect(country, libraries):
    import cv2
    import numpy as np
    from tsr_shape_guard import allowed_material,asset_geometry
    seen=set()
    for lib in libraries:
        for file in sorted((lib/country).glob("*.png")):
            code,speed=identify(file)
            if not code or not allowed_material(file):
                continue
            file.resolve().relative_to((lib/country).resolve())
            sha=digest(file)
            if sha in seen:
                continue
            seen.add(sha)
            shape,direction=asset_geometry(str(file))
            if not shape or (shape=="triangle" and direction!="up"):
                continue
            if code=="Ban_Stop" and shape!="octagon":
                continue
            if code in ("Ban_NoEntry","Ban_TurnLeft","Ban_TurnRight","Ban_Turn","Ban_Overtaking","max_speed") and shape!="circle":
                continue
            im=cv2.imread(str(file),-1)
            if code=="Ban_NoEntry":
                bar=cv2.resize(im,(64,64))[29:35,13:51,:3]
                if np.mean(np.min(bar,axis=2)>180)<.80:
                    continue
            yield file,dict(code=code,speed=speed,shape=shape,sha256=sha,reviewed=False)


def build(libraries,out):
    out.mkdir(exist_ok=False,parents=True)
    report={}
    for cc in COUNTRIES:
        d=out/cc
        d.mkdir()
        records=[]
        for file,item in collect(cc,libraries):
            name=item["sha256"]+".png"
            shutil.copyfile(file,d/name)
            records.append(dict(item,file=name,origin=str(file)))
        report[cc]=dict(candidates=records,unresolved=sorted(set(taxonomy())-{"Other"}-{r["code"] for r in records}))
    (out/"inventory.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    return report
