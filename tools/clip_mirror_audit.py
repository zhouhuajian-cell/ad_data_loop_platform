"""Validate all projected keys, searchable columns, counts and updates before activation."""
from clip_mirror_build import *
from collections import Counter
import hashlib

SCOPES=("facet","verified_facet","review_facet","accepted_facet")
def audit(s,p):
    p.execute("SET max_parallel_workers_per_gather=1")
    p.execute("SET work_mem='64MB'")
    clips={r[0]:r[1:] for r in s.execute("SELECT id,project,name,video,start,end,n,status,tags,active,src_hash FROM clips")}
    assert p.execute("select count(*) from business_clip").fetchone()[0]==len(clips)
    for row in p.execute("select id,project,name,video,start_time,end_time,frames,status,tags,active,source_hash from business_clip"):
        v=list(clips[row[0]])
        if v[7] is not None:v[7]=json.loads(v[7])
        if tuple(v)!=row[1:]:raise ValueError("clip projection mismatch")
    log("all searchable clips matched",len(clips))
    inactive={(uid,c[0]) for uid,c in clips.items() if not c[8]}
    totals={}
    for scope in SCOPES:
        expected=set(s.execute("select distinct id,project,dim,val from "+scope))
        labels=Counter()
        members=Counter()
        for uid,project,dim,label in expected:
            if (uid,project) not in inactive:
                labels[project,dim,label]+=1
                members[uid,project,dim]+=1
        totals[scope]=dict(facets=len(expected),labels=len(labels),members=len(members))
        with p.cursor(name="all_facets") as cur:
            cur.itersize=5000
            cur.execute("select id,project,dimension,label from business_facet where scope=%s",(scope,))
            for row in cur:expected.remove(row)
        assert not expected
        coverage=Counter((project,dim) for uid,project,dim in members)
        with p.cursor(name="members") as cur:
            cur.itersize=5000
            cur.execute("select id,project,dimension,refs from business_facet_members where scope=%s",(scope,))
            for row in cur:assert members.pop(row[:3])==row[3]
        assert not members
        for table,counter,group in [("business_label_counts",labels,"project,dimension,label"),
                                   ("business_coverage_counts",coverage,"project,dimension")]:
            values={r[:-1]:r[-1] for r in p.execute("select "+group+",sum(amount) from "+table+
                           " where scope=%s group by "+group+" having sum(amount)>0",(scope,))}
            assert values==counter,(scope,table,len(values),len(counter))
        log("scope matched",scope,totals[scope])
    return totals

def exercise(p):
    # Test the projected trigger transitions in a rolled back transaction on staging.
    uid="reconcile-probe"
    project="reconcile-probe"
    def put(t,**payload):
        p.execute("""insert into mirror_rows values(%s,%s,%s::jsonb)
                     on conflict(table_name,row_key) do update set payload=excluded.payload""",
                  (t,uid,json.dumps(dict(id=uid,project=project,**payload))))
    def check(expected):
        value=p.execute("""select coalesce(sum(amount),0) from business_label_counts
                         where scope='accepted_facet' and project=%s""",(project,)).fetchone()[0]
        assert value==expected,(value,expected)
    assert not p.execute("select 1 from business_clip where id=%s",(uid,)).fetchone()
    put("clips",active=1,src_hash="a",tags="{}")
    put("weak_facet",dim="time",val="one",src="a")
    check(0)
    put("evidence_records",source_hash="a",context={"$binary":"YQ=="})
    check(1)
    put("verified_facet",dim="time",val="one")
    check(1)
    put("none_facet",dim="weather",val="none",src="a")
    check(2)
    put("clips",active=0,src_hash="a",tags="{}")
    check(0)
    put("clips",active=1,src_hash="b",tags="{}")
    check(1)
    p.execute("delete from mirror_rows where row_key=%s and table_name='verified_facet'",(uid,))
    check(0)
    put("clips",active=1,src_hash="a",tags="{}")
    check(2)
    put("evidence_records",source_hash="a",context=None)
    check(0)
    p.rollback()
    log("incremental transitions PASS")

if __name__=="__main__":
    for _ in range(600):
        if "projections ready" in Path("project.log").read_text():break
        time.sleep(2)
    else:raise RuntimeError("projection not ready")
    with psycopg.connect(DSN+DB) as p:
        exercise(p)
        totals=audit(snapshot(),p)
    Path("business.json").write_text(json.dumps(totals,indent=2))
    log("business validation complete")
