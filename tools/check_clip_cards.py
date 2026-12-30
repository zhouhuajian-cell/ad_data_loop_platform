"""Compare canonical results and lightweight page queries on a read-only snapshot."""
import sqlite3
import contextlib
import time
import sys
import importlib.util
from pathlib import Path
sys.path.insert(0,"/opt/ue5_synth/tools")
import clip_flow
spec=importlib.util.spec_from_file_location("candidate", "live.py")
candidate=importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)


@contextlib.contextmanager
def snapshot():
    with contextlib.closing(sqlite3.connect((clip_flow.ROOT/"clips.db").as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        yield db


clip_flow.db=candidate.db=snapshot
with snapshot() as db:
    projects=[r[0] for r in db.execute("select project from snapshots order by project")]
for i,p in enumerate(projects):
    q=dict(project=p,scope="accepted",page="1",dim="time",tag_filters="[]")
    start=time.monotonic()
    fast=candidate._browse_uncached(dict(q,view="cards"))
    mid=time.monotonic()
    old=clip_flow._browse_uncached(q)
    print(p,old["total"],"cards",round(mid-start,3),"old",round(time.monotonic()-mid,3),flush=True)
    for k in ("items","project","projects","scope","total","page","page_size"):
        assert old[k]==fast[k],k
    assert all(bool(old["jobs"].get(k))==fast["jobs"][k] for k in fast["jobs"])
    if i==0:
        q.update(all_dims="1")
        assert clip_flow._browse_uncached(q)["dimensions"]==candidate._browse_uncached(dict(q,view="options"))["dimensions"]
        q.pop("all_dims")
        for case in (dict(page="2"),dict(scope="verified"),dict(scope="review"),dict(after=fast["items"][-1]["id"],page="2")):
            a=clip_flow._browse_uncached(dict(q,**case))
            b=candidate._browse_uncached(dict(q,view="cards",**case))
            assert a["total"]==b["total"] and a["items"]==b["items"]
print("PASS")
