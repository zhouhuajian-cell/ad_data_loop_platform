from pathlib import Path
import json,hashlib,os,collections,fcntl,shutil,sys,csv
job=Path("road-job.id").read_text()
assert job=="3d2f185c949c4ea8ad69532dc166a2a1"
d=Path("/data/avsynth/state/frame_screen")/job
assert d.resolve()==d and Path.cwd()==Path("/opt/ue5_releases/frame-time-20261231/repair")
assert hashlib.sha256(Path("roads/classes.json").read_bytes()).hexdigest()=="6bb373f4edf6b0b44098fc96d18a2fa71ec9f0ffba44607a234343848a2f4da3"
audit=json.load(open("roads/classes.json"))
index={x["path"]:x for x in audit}
labels=["城市道路","非城市道路","高速"]
with open(d/"review.lock","a") as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    assert json.load(open(d/"approved.json"))==[]
    assert not any((d/name).exists() for name in ("excluded.json","review-corrections-v1.json","tsr-human.sqlite3"))
    s=json.load(open(d/"status.json"))
    cfg=json.load(open(d/"config.json"))
    rows=json.load(open(d/"rows.json"))
    assert s["state"]=="review" and s["scanned"]==s["matched"]==len(rows)==len(index)==71
    assert set(index)=={r["path"] for r in rows}
    assert not Path("road-raw").exists()
    result=[]
    for r in rows:
        a=index[r["path"]]
        assert r["sha256"]==a["sha256"]
        label=a["kind"]
        if label not in labels:
            assert label=="不计入道路分类"
            a["kind"]="非道路"
            continue
        hit=r["hits"][0]
        r["raw_label"]=hit["label"]
        r["review_basis"]=a["note"]
        score=round(r["road_scores"][labels.index(label)],6)
        r["score"]=score
        hit.update(label=label,score=score,classification_source="visual_context_review")
        result.append(r)
    counts=collections.Counter(r["hits"][0]["label"] for r in result)
    assert len(result)==57 and set(counts)==set(labels)
    cfg.update(labels=labels,policy="road-scene-siglip-v1+visual-review",nonroad_count=71-len(result))
    s.update(config=cfg,candidate_counts=counts,matched=len(result),published=len(result),nonroad_count=71-len(result))
    Path('road-types.json').write_text(json.dumps(audit,ensure_ascii=False))
    with open("ES-road-types.csv","w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);w.writerow(["序号","类型","目录","时间","依据","原图路径","SHA256"])
        for a in audit:w.writerow([a[k] for k in ("i","kind","date","time","note","path","sha256")])
    if "save" in sys.argv:
        backup=Path("road-raw")
        backup.mkdir()
        data={"rows.json":result,"config.json":cfg,"status.json":s}
        for n in data:shutil.copy2(d/n,backup/n)
        try:
            for n,v in data.items():
                tmp=d/(n+".road-tmp")
                with tmp.open("x") as f:
                    json.dump(v,f,ensure_ascii=False,allow_nan=False)
                    f.flush();os.fsync(f.fileno())
                os.replace(tmp,d/n)
        except BaseException:
            for n in data:
                tmp=d/(n+".restore")
                shutil.copy2(backup/n,tmp)
                os.replace(tmp,d/n)
            raise
    print("counts",counts,"non-road",s["nonroad_count"])
