"""Check that read routing really opens the aligned shadow, including label and text queries."""
from clip_mirror_build import *
from clip_pg_business_read import aligned, distribution, search_page
from statistics import median
import sys

def live():
    info=json.loads(Path('source.json').read_bytes())
    source=sqlite3.connect(Path(info['source']).as_uri()+'?mode=ro',uri=True)
    source.execute("BEGIN")
    latest=source.execute("select seq from sqlite_sequence where name='_mirror_outbox'").fetchone()[0]
    assert source.execute("select count(*) from _mirror_outbox").fetchone()==(0,)
    with aligned(source) as pg:
        assert pg is not None
        assert dict(pg.execute("select key,value from mirror_meta"))["source_identity"]==Path("source.json").read_text()
        assert int(pg.execute("select value from mirror_meta where key='last_seq'").fetchone()[0])==latest
        log("aligned",latest)
    business={}
    for scope in ("accepted_facet","verified_facet","review_facet"):
        timings=[]
        times=[]
        for project, in source.execute("select project from snapshots order by project"):
            dims={r[0]:[r[0]] for r in source.execute("select distinct dim from "+scope+" where project=?",(project,))}
            start=time.monotonic()
            result=distribution(source,project,scope,dims)
            assert result is not None
            timings.append(round(1000*(time.monotonic()-start),2))
            labels,coverage=result
            valid=" WHERE project=? AND id NOT IN (SELECT id FROM clips WHERE project=? AND active=0)"
            expected=dict(source.execute("select dim,count(distinct id) from "+scope+valid+" GROUP BY dim",(project,project)))
            assert all(coverage[k]==expected.get(k,0) for k in dims)
            values=source.execute("select dim,val,count(distinct id) from "+scope+valid+" group by dim,val",(project,project)).fetchall()
            for k in dims:
                top=sorted([(v,n) for d,v,n in values if d==k],key=lambda z:(-z[1],z[0]))[:80]
                assert top==[(r["val"],r["n"]) for r in labels[k]],(scope,project,k)
            sample=source.execute("select name from clips where project=? and active=1 and length(name)>12 order by id limit 1",(project,)).fetchone()
            if not sample:continue
            text=sample[0][:12]
            start=time.monotonic()
            res=search_page(source,project,scope,["time"],"","",text,1,"")
            times.append(round(1000*(time.monotonic()-start),2))
            assert res is not None
            ids=[r[0] for r in source.execute("select id from clips where project=? and active=1 and (instr(name,?) or instr(video,?)) order by id",(project,text,text))]
            assert (len(ids),1,ids[:15])==res
        business[scope]=dict(distribution_ms=timings,search_ms=times)
        log(scope,business[scope])
    source.close()
    Path("aligned.json").write_text(json.dumps(business,indent=2))
    log("real PG reads PASS")

if __name__=="__main__":
    live()
