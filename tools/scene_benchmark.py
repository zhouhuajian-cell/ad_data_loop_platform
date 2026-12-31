"""Isolated, restartable scene regression. Never writes to clip-flow."""
import hashlib,json,os,sqlite3,time,random,re
from pathlib import Path


import numpy as np
from PIL import Image
import scene_adapter as adapter
import scene_review as review
import scene_search as search
import scene_language as language
import scene_mining as mining

ROOT=Path("/data/avsynth/state/clip_flow")
QUERIES=["有人打伞","路面积水反光","很多人集中在一起","有人过马路","道路拥堵很多车排队","路边停着很多摩托车"]
VERSION="sea-6-v1"


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def atomic(path,data):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False))
    os.replace(tmp,path)


def prepare():
    if Path.cwd()!=language.scene_lidar.local_experiment():
        raise RuntimeError("unverified experiment directory")
    cfg=json.load(open("/opt/ue5_synth/dashboard/scene_panel.json"))
    os.environ.update(SCENE_HUB_REGISTRY=cfg["registry"],SCENE_HUB_SHA256=cfg["pin"])
    db=sqlite3.connect((ROOT/"clips.db").as_uri()+"?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    return db


def candidate(c,p):
    events=language.language_events(c,p)
    return search.quality.choose(c,events,p,None) if events else None


def freeze(db):
    path=Path("sea6.json")
    if path.exists():
        return json.load(path.open())
    ids,videos,held=search.reserved(ROOT)
    plans=[language.plan_scene(q) for q in QUERIES]
    pools=[[] for _ in plans]
    for r in search._read(db,"Oversea_东南亚","",516):
        if r["id"] in ids or search.digest(r["video"]) in videos:
            continue
        c=mining._record(r)
        if any(f.get("source_sha256") in held for f in c["frames"]):
            continue
        n=len(c["frames"])
        for k,p in enumerate(plans):
            e=candidate(c,p)
            frames=sorted({round((n-1)*j/4) for j in range(5)}|set(review.keyframes(e) if e else []))
            pools[k].append(dict(uid=c["uid"],revision=c["revision"],frames=frames,
                                 group=digest(r["video"])[:20],candidate=bool(e)))
    output=[]
    for k,pool in enumerate(pools):
        random.Random(100+k).shuffle(pool)
        positive=[x for x in pool if x["candidate"]]
        negative=[x for x in pool if not x["candidate"]]
        sample=positive[:15]+negative[:35]
        sample.extend([x for x in pool if x not in sample][:50-len(sample)])
        assert len(sample)==50
        random.Random(200+k).shuffle(sample)
        for x in sample:
            x.update(category=k,key=digest([VERSION,k,x["uid"],x["revision"]])[:24])
        output.extend(sample)
        print(k,len(positive),sum(x['candidate'] for x in sample),flush=True)
    atomic(path,output)
    return output


def clip(db,x):
    r=db.execute("""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
        FROM clips c JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
        JOIN detail d ON c.id=d.id WHERE c.active=1 AND c.id=?""",(x["uid"],)).fetchone()
    if not r or mining._revision(r)!=x["revision"]:
        raise ValueError("source revision changed; freeze a new set")
    return mining._record(r)


def vector_index(db,items):
    cache=sqlite3.connect("sea6-vectors.db")
    cache.execute("create table if not exists vectors(k text primary key,v blob)")
    pin=os.environ["SCENE_HUB_SHA256"]
    vectors={}
    missing={}
    for x in items:
        if not x["candidate"] or x["category"]>1:
            continue
        c=clip(db,x)
        p=language.plan_scene(QUERIES[x["category"]])
        ids=candidate(c,p)["observed_frames"]
        keys=[]
        for i in (len(ids)//3,2*len(ids)//3):
            f=c["frames"][ids[i]]
            key=digest([pin,"rgb384-v1",f["source_sha256"]])
            keys.append(key)
            missing[key]=f
        text=next(g.split(" (")[0] for pat,g in language.SEMANTIC_GLOSS if re.search(pat,p["query"]))
        key=digest([pin,"text-v1",text])
        missing[key]=text
        vectors[x["key"]]=keys+[key]
    arr={}
    for key in list(missing):
        row=cache.execute("select v from vectors where k=?",(key,)).fetchone()
        if row:
            arr[key]=np.frombuffer(row[0],dtype=np.float32)
            del missing[key]
    print("vector reused",len(arr),"missing",len(missing),flush=True)
    for text in (True,False):
        keys=[k for k,v in missing.items() if isinstance(v,str)==text]
        for i in range(0,len(keys),8):
            batch=keys[i:i+8]
            inputs=[missing[k] for k in batch]
            if not text:
                inputs=[Image.fromarray(search.ce.read_matching_frame(f)[:,:,::-1]).resize((384,384)) for f in inputs]
            with adapter.bound_models("ground") as model:
                features=model.texts(inputs) if text else model.vectors(inputs)
            if len(features)!=len(batch) or not np.isfinite(features).all():
                raise ValueError("invalid vectors")
            with cache:
                for key,v in zip(batch,features):
                    arr[key]=np.asarray(v,dtype=np.float32)
                    cache.execute("insert or replace into vectors values(?,?)",(key,arr[key].tobytes()))
    scores={k:max(float(arr[a]@arr[text]),float(arr[b]@arr[text])) for k,(a,b,text) in vectors.items()}
    cache.close()
    atomic(Path("sea6-scores.json"),scores)
    return scores



def review_all(db,items,scores,available=None,update=None):
    cache=Path("sea6-votes.json")
    votes=json.load(cache.open()) if cache.exists() else {}
    skipped=set()
    for cat in (0,1):
        pool=[x["key"] for x in items if x["category"]==cat and x["candidate"]]
        skipped.update(pool[i] for i in search.low_similarity([scores[k] for k in pool]))
    for x in items:
        k=x["key"]
        cat=x["category"]
        if k in votes:
            continue
        if not x["candidate"]:
            votes[k]=dict(old=False,new=False,reviewed=False)
            continue
        if available and not available():
            raise adapter.GpuBusy('production queue busy')
        q=QUERIES[cat]
        c=clip(db,x)
        e=candidate(c,language.plan_scene(q))
        for attempt in range(30):
            try:
                with adapter.bound_models("vote") as judge:
                    base=review.review_event({c["uid"]:c},e,judge,q)
                    result=review.review_event({c["uid"]:c},e,judge,q,zoom=True) if cat in (0,2) else base
                break
            except (adapter.GpuBusy,RuntimeError) as exc:
                if not isinstance(exc,adapter.GpuBusy) and "busy" not in str(exc).lower():
                    raise
                if available:
                    raise adapter.GpuBusy(str(exc))
                print("defer",str(exc)[:70],flush=True)
                time.sleep(6)
        else:
            raise RuntimeError("GPU busy; rerun to resume")
        votes[k]=dict(old=base["vote"]=="support",new=k not in skipped and result["vote"]=="support",
            reviewed=True,skipped=k in skipped,zoomed=result["zoomed"],score=result["votes"][0],
            agree=result["order_agreement"],model=judge.identity,original=base["votes"][0],
            raw=result["vote"])
        atomic(cache,votes)
        if update:update()
        print(cat,len(votes),k,base["vote"],result["vote"],flush=True)
    atomic(cache,votes)
    return votes


if __name__=="__main__":
    db=prepare()
    items=freeze(db)
    scores=vector_index(db,items)
    review_all(db,items,scores)
