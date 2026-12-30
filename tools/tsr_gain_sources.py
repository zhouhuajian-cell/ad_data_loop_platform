"""Offline study on hand-labelled, real, 2M training images. No live job approvals."""
import cv2, numpy as np, json, hashlib, random
from pathlib import Path
from collections import Counter,defaultdict
RUN=Path("/data/models/tsr_sign_global/runs")
ROOT=RUN/"rc15-20261229"
S=RUN/"rc12_small_20261229"
LIB=Path("/data/tsr_library_v2")
CC=("AT","CZ","DE")
def read(f):
    return json.loads(f.read_bytes())
def digest(data):
    return hashlib.sha256(data).hexdigest()
def grid(pairs,cols,side,file):
    canvas=np.full((((len(pairs)+cols-1)//cols)*(side+19),cols*side,3),26,np.uint8)
    for i,(im,label) in enumerate(pairs):
        y,x=divmod(i,cols)
        y*=side+19
        x*=side
        canvas[y:y+side,x:x+side]=cv2.resize(im[:,:,:3],(side,side))
        cv2.putText(canvas,label,(x+3,y+side+14),0,.40,(210,215,220),1,cv2.LINE_AA)
    assert cv2.imwrite(file,canvas,[cv2.IMWRITE_JPEG_QUALITY,93])
def assets():
    names=[]
    pairs=[]
    for c in CC:
        for f in sorted((LIB/c).glob("*.png")):
            if f.stem.startswith(("prohibition_no_entry","prohibition_no_overtaking","speed_limit","warning_children","warning_pedestrian","warning_construction","warning_roadwork","prohibition_no_left","prohibition_no_right","prohibition_no_u_turn")):
                im=cv2.imread(str(f),-1)
                if im is None or im.ndim!=3 or im.shape[2]!=4:continue
                names.append(str(f.relative_to(LIB)))
                pairs.append((im,"%d %s"%(len(pairs),c)))
    Path("assets.json").write_text(json.dumps(names))
    grid(pairs,10,85,"assets.jpg")
def select():
    blocked={r["sha"] for s in ("hold","site","auxiliary","extended","cal","transfer","road") for r in read(ROOT/"cache"/s/"index.json")}
    protected={r["sha"] for r in read(S/"sign/cache/val.json")}
    data=(S/"sign-data/train.jsonl").read_bytes()
    assert digest(data)==read(S/"sign/cache/ready.json")["sha"]["train"]
    groups=defaultdict(list)
    kinds={"max_speed","Ban_NoEntry","Ban_Overtaking","Ban_NoPass","Ban_TurnLeft","Ban_TurnRight","Warning_ConstructionSign","Warning_SideWalk","Warning_Child","WARNING_TURNLEFT","WARNING_TURNRIGHT"}
    for line in data.splitlines():
        row=json.loads(line)
        if row["country"] in CC and row["sha"] not in blocked and row["sha"] not in protected and "2M" in row["group"] and "8M" not in row["group"]:
            groups[row["sha"]].append(row)
    picks=defaultdict(list)
    for sha,labels in groups.items():
        for r in labels:
            x,y,u,v=r["box"]
            w,h=u-x,v-y
            if r["code"] not in kinds or min(w,h)<48 or not .87<=w/h<=1.18:continue
            if any(min(u,b[2])>max(x,b[0]) and min(v,b[3])>max(y,b[1]) for b in (t["box"] for t in labels if t!=r)):continue
            picks[r["country"],r["code"]].append(r)
    print([(k,len(v)) for k,v in picks.items()])
    rng=random.Random(1230)
    chosen=[]
    seen=set()
    for (cc,code),lst in sorted(picks.items()):
        rng.shuffle(lst)
        n=0
        for r in lst:
            if r["sha"] in seen:continue
            seen.add(r["sha"]);chosen.append(r);n+=1
            if n>=(24 if code in ("max_speed","Ban_NoEntry","Ban_Overtaking","Warning_ConstructionSign","Warning_SideWalk") else 10):break
    print("selected",len(chosen))
    crops=[]
    for i,r in enumerate(chosen):
        p=Path(r["path"])
        assert p.resolve()==p and RUN in p.parents
        data=p.read_bytes()
        assert digest(data)==r["sha"]
        im=cv2.imdecode(np.frombuffer(data,np.uint8),1)
        x,y,u,v=map(round,r["box"])
        crops.append((im[max(0,y-5):v+5,max(0,x-5):u+5],str(i)))
    Path("sources.json").write_text(json.dumps(chosen))
    for i in range(0,len(crops),120):
        grid(crops[i:i+120],12,72,"sources-%03d.jpg"%i)
if __name__=="__main__":
    cv2.setNumThreads(1)
    assets()
    select()
