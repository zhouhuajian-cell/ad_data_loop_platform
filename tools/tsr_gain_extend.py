"""Collect extra non-overlapping labelled training sources for manual visual review."""
from tsr_gain_sources import *
import xml.etree.ElementTree as ET
import os

def main():
    old=read(Path("sources.json"))
    blocked={r["sha"] for s in ("hold","site","auxiliary","extended","cal","transfer","road") for r in read(ROOT/"cache"/s/"index.json")}
    blocked.update(r["sha"] for r in read(S/"sign/cache/val.json")+old)
    groups=defaultdict(list)
    def near(row):
        return str(Path(row["path"]).parent),int(float(Path(row["path"]).stem)//4)
    taken={near(r) for r in old if r["country"] in ("AT","CZ")}
    for line in (S/"sign-data/train.jsonl").open():
        r=json.loads(line)
        if r["country"] not in ("AT","CZ") or "2M" not in r["group"] or "8M" in r["group"] or r["sha"] in blocked:continue
        groups[r["sha"]].append(r)
    rng=random.Random(20261230)
    choices=list(groups.keys())
    rng.shuffle(choices)
    selected=[]
    gridrows=[]
    limit=Counter()
    for sha in choices:
        if len(selected)>=360:break
        for r in groups[sha]:
            if r["code"] not in ("Ban_NoEntry","Ban_NoPass","Ban_Overtaking","max_speed","Ban_TurnLeft","Ban_TurnRight"):continue
            x,y,u,v=r["box"]
            if (min(x,y)<8 or min(u-x,v-y)<48 or not .89<=(u-x)/(v-y)<=1.14 or
                limit[r["country"]]>=180 or near(r) in taken):continue
            if any(min(u,b[2])>max(x,b[0]) and min(v,b[3])>max(y,b[1]) for b in (t["box"] for t in groups[sha] if t!=r)):continue
            p=Path(r["path"])
            assert p.resolve()==p and RUN in p.parents
            xml=p.with_suffix(".xml").read_bytes()
            obj=[o for o in ET.fromstring(xml).findall(".//TrafficSign/Object") if all(
                abs(a-float(o.get(k,"-1")))<.05 for a,k in zip(r["box"],["edgePts00X","edgePts00Y","edgePts01X","edgePts01Y"]))]
            if len(obj)!=1 or any(obj[0].get(k)!=v for k,v in dict(shape="CIRCLE",isCovered="Level0",definition="obvious",isVirtualScene="false",labelType="POS").items()):continue
            raw=p.read_bytes();assert digest(raw)==sha
            im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
            x,y,u,v=map(round,r["box"])
            if min(im.shape[1]-u,im.shape[0]-v)<8:continue
            gridrows.append((im[y-5:v+5,x-5:u+5],str(len(selected))))
            selected.append(r);taken.add(near(r));limit[r["country"]]+=1
            break
    print(len(selected),limit)
    Path("extra").mkdir()
    os.chdir("extra")
    Path("sources.json").write_text(json.dumps(selected))
    Path("assets.json").write_bytes(Path("../assets.json").read_bytes())
    for i in range(0,len(selected),120):
        grid(gridrows[i:i+120],12,70,"screen%d.jpg"%i)

if __name__=="__main__":
    cv2.setNumThreads(1);main()
