from cycle import *
import numpy as np,random,hashlib
from sample import embed,connect,VER,queries,stamp,checkpath,sf
def build_queries():
    f=Path('prompts.npz')
    if not f.exists():
        t=f.with_suffix('.tmp')
        with open(t,'wb') as fp:np.savez(fp,model=VER,prompts=key(queries),text=embed(list(queries.values())))
        t.replace(f)
    with np.load(f) as z:
        if str(z['model'])!=VER or str(z['prompts'])!=key(queries):raise ValueError('query identity')
        return z['text']
def candidates(db,text,blocked):
    best=[None]*len(text);after=0
    while True:
        rows=db.execute('select id,path,stamp,sha,segment,road,vector from frames where vector is not null and id>? order by id limit 512',(after,)).fetchall()
        if not rows:break
        after=rows[-1][0]
        candidates=[x for x in rows if x[4] not in blocked]
        if not candidates:continue
        scores=text@np.stack([np.frombuffer(x[-1],'<f2') for x in candidates]).astype('f').T
        for j,s in enumerate(scores):
            idx=int(np.argmax(s))
            if np.isfinite(s[idx]) and (not best[j] or s[idx]>best[j][0]):best[j]=(float(s[idx]),candidates[idx][1:6])
        time.sleep(.02)
    return best
def new_pass():
    ensure()
    if Path('pause').exists():return
    panels=pool()
    used={r['segment'] for r in panels.values()}
    shas=set(panels)
    text=build_queries()
    for file in sorted(Path('batches').glob('*.json')):
        if not all((Path('results')/(r['sha']+'-960.json')).exists() for r in read(file)['rows']):return file
    for shard in sorted((INDEX/'db').glob('??.sqlite')):
        cc=shard.stem
        with contextlib.closing(connect(cc)) as db:
            db.execute('begin')
            n=db.execute('select count(*) from frames where vector is not null').fetchone()[0]
            thresholds=[r['sources'][cc]['indexed'] for r in [read('panel.json')] if cc in r['sources']]
            thresholds.extend(read(f)['indexed'] for f in Path('batches').glob(cc+'-*.json'))
            if n<((max(thresholds)+5000) if thresholds else 128):continue
            # Random draw is independent of successful vector generation and detection.
            rng=random.Random(cc+str(n));random_pick=None;k=0
            for row in db.execute('select path,stamp,sha,segment,road from frames order by id'):
                if row[3] in used:continue
                k+=1
                if rng.randrange(k)==0:random_pick=row
            if not random_pick:continue
            picks=[('full_random',random_pick)]
            ranks=candidates(db,text,used|{random_pick[3]})
            for cat,item in zip(queries,ranks):
                if item:picks.append((cat,item[1]))
        rows=[]
        for arm,(path,rev,h,seg,road) in picks:
            if seg in used:continue
            st=stamp(checkpath(path))
            if rev and rev!=st:continue
            raw=sf.read_bytes(path)
            sha=hashlib.sha256(raw).hexdigest()
            if stamp(path)!=st or (h and sha!=h) or sha in shas:continue
            f=Path('images')/(sha+'.jpg')
            if not f.exists():
                t=f.with_suffix('.part');t.write_bytes(raw);t.replace(f)
            if digest(f)!=sha:raise ValueError('image drift')
            rows.append(dict(id=len(panels)+len(rows),arm=arm,country=cc,segment=seg,sha=sha,revision=st,path=path,road=road))
            used.add(seg);shas.add(sha)
        if rows:
            p=Path('batches')/(cc+'-'+str(n)+'.json')
            save(p,dict(rows=rows,indexed=n,model=VER,query_hash=digest('prompts.npz'),run=VERS,code=digest(__file__)))
            return p
if __name__=='__main__':
    lease=open('batch.lock','a');fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=new_pass()
    if p:
        subprocess.run([sys.executable,'-Bu','detect.py',str(p)],check=True)
        print('completed',p)
