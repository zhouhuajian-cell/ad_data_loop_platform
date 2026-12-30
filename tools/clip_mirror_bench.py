"""Measure full HTTP requests, including deserialization. Verify IDs and all label counts."""
from clip_mirror_build import *
from urllib.parse import urlencode
from urllib.request import urlopen
import sys,hashlib
mode=sys.argv[1]
assert mode in ("before","after")
s=snapshot()
samples={}
for project, in s.execute("select project from snapshots order by project"):
    for category in ("labels","text","filter","cards"):
        q=dict(project=project,scope="accepted",dim="time",page="1",view="cards")
        if category=="labels":
            q.update(view="options",all_dims="1")
        elif category=="text":
            value=s.execute("select name from clips where active=1 and project=? and length(name)>12 order by id limit 1",(project,)).fetchone()
            if not value:continue
            q["q"]=value[0][:12]
        elif category=="filter":
            picks=[]
            for dim in ("time","weather"):
                hit=s.execute("select val from accepted_facet where project=? and dim=? limit 1",(project,dim)).fetchone()
                if hit:picks.append([dim,hit[0]])
            if not picks:continue
            q["tag_filters"]=json.dumps(picks)
        start=time.monotonic()
        with urlopen("http://localhost:8010/api/clip-flow?"+urlencode(q),timeout=90) as r:
            answer=json.load(r)
        elapsed=round(1000*(time.monotonic()-start),1)
        assert answer["ok"] and answer["project"]==project
        if category=="labels":
            detail={k:sorted((r["val"],int(r["n"])) for r in v) for k,v in answer["dimensions"].items()}
            n=sum(map(len,detail.values()))
        else:
            detail=[row["id"] for row in answer["items"]]
            n=answer["total"]
        key=project+"/"+category
        samples[key]=[n,hashlib.sha256(json.dumps(detail,sort_keys=True).encode()).hexdigest(),elapsed]
        log(key,n,elapsed)
        time.sleep(.25)
Path(mode+".json").write_text(json.dumps(samples,indent=2))
if mode=="after":
    old=json.loads(Path("before.json").read_bytes())
    for k in old:
        if samples[k][:2]!=old[k][:2]:print("changed",k)
    for c in ("labels","text","filter","cards"):
        import statistics
        log(c,[round(statistics.median(v[2] for k,v in items.items() if k.endswith("/"+c)),1) for items in (old,samples)])
