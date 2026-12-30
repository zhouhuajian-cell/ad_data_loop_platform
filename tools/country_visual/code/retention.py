"""Explicit retention, never implicit training approval."""
import json,hashlib,re
from pathlib import Path
E=Path('/data/avsynth/experiments')
def read(p):return json.loads(p.read_bytes())
def choices(root):
    out={}
    def add(h,reason):
        if not re.fullmatch('[0-9a-f]{64}',h):raise ValueError('invalid selection')
        out.setdefault(h,set()).add(reason)
    old=E/'obstacle-loop-20261230'
    head=E/'obstacle-heads-20261230/private'
    for f in [old/'panel.json',old/'supp.json',*sorted((old/'batches').glob('*.json'))]:
        for r in read(f)['rows']:add(r['sha'],'obstacle-review')
    for r in read(head/'samples.json')['rows']+read(head/'extra.json'):
        add(r['h'],'head-'+r['split'])
    for h in read(head/'new.json')['blind']:add(h,'head-blind')
    d=E/'vru-heads-20261231/private'
    ids=read(d/'picks.json')
    for part in sorted({r[0] for r in ids}):
        rows=read(d/(part+'.json'))
        for k,i,_ in ids:
            if k==part:add(rows[i][4],'vru-'+k)
    for f in (Path(root)/'selections').glob('*.json'):
        for h in read(f)['sha256']:add(h,'selected:'+f.stem)
    return out

def fingerprint(root):
    paths=[E/'obstacle-loop-20261230/batches',Path(root)/'selections']
    return tuple((str(p),p.stat().st_size,p.stat().st_mtime_ns) for folder in paths for p in sorted(folder.glob('*.json')))
def refresh(db,policy):
    with db:
        db.executemany('insert or ignore into keep values(?,?)',[(h,r) for h in policy for r in policy[h]])
def backfill(db,api,load_one,vector,retain):
    # Never expand an SQ8 code and call it an original. Re-embed only the small late-selected set.
    row=db.execute("""select f.id,f.path,f.sha,f.stamp from keep k join frames f indexed by hashed on k.sha=f.sha
      where f.vector is not null and not exists(select 1 from fp16 t where t.sha=k.sha) limit 1""").fetchone()
    if row is None:return False
    result=load_one(row)
    if len(result)!=5 or result[2]!=row[2] or result[1]!=row[3]:
        raise ValueError('late sample needs matching source '+row[2])
    raw=vector(api,[result[3]])[0].astype('<f2').tobytes()
    with db:retain(db,row[2],raw,'hub-reencoded-verified-sha')
    return True
