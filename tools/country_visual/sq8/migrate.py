from pathlib import Path
import sys,os,json,hashlib,sqlite3,time,collections,contextlib,shutil,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'code'))
import visual_sq8 as sq
import retention
import numpy as np
ROOT=D.parents[1]
SRC=ROOT/'db';DST=D/'dbstage'
def check():
    assert __debug__ and D==Path('/data/avsynth/state/visual-country-v1/versions')/sq.REV
    for p in (SRC,DST,D):
        assert not p.is_symlink() and p.resolve()==p and p.is_dir()
        assert subprocess.check_output(['findmnt','-T',str(p),'-no','FSTYPE']).strip()==b'ext4'
    assert shutil.disk_usage(ROOT).free>100*1024**3
def sample(src,dst,choose,tail):
    assert not src.is_symlink() and not dst.is_symlink()
    with contextlib.closing(sqlite3.connect(src.as_uri()+'?mode=ro',uri=True)) as a, contextlib.closing(sq.opening(dst,True,ROOT)) as b:
        a.execute('begin')
        if sq.get(a) is not None:raise ValueError("wrong source")
        codec=sq.get(b)
        n,m=a.execute("select count(*),count(vector) from frames").fetchone()
        high=b.execute("select coalesce(max(id),0) from frames").fetchone()[0]
        bound=0;copied=0;minimum=1.;total=0.;num=0
        if not tail and high:raise ValueError("stage not empty")
        with b:
            b.executemany('insert or ignore into keep values(?,?)',[(h,r) for h in choose for r in choose[h]])
        query="select * from frames"
        if tail:
            missing=[str(r[0]) for r in b.execute('select id from frames where vector is null')]
            query+=" where id>"+str(high)+" or id in ("+','.join(missing or ['0'])+")"
        cur=a.execute(query+' order by id')
        while True:
            rows=cur.fetchmany(512)
            if not rows:break
            valid=[r for r in rows if r[7]!=None]
            if valid:
                z=np.frombuffer(b''.join(r[7] for r in valid),'<f2').reshape(len(valid),sq.D).astype('f')
                codes=codec.pack(z);q=codec.unpack(codes)
                sims=(z*q).sum(1)/np.linalg.norm(z,axis=1)
                minimum=min(minimum,float(sims.min()));total+=float(sims.sum());num+=len(valid)
                if minimum<.995:raise ValueError(('quantization outlier',minimum))
                packed={r[0]:v.tobytes() for r,v in zip(valid,codes)}
            else:packed={}
            with b:
                b.executemany('insert or replace into frames values(?,?,?,?,?,?,?,?,?,?,?)',
                    [r[:7]+(packed.get(r[0]),)+r[8:] for r in rows])
                for r in valid:
                    if r[6] in choose:sq.retain(b,r[6],r[7],'v1-byte-copy')
            copied+=len(rows)
        with b:
            b.executemany("insert or ignore into origins values(?,?)",a.execute('select job,frame from origins'))
            b.executemany('insert or replace into offsets values(?,?)',a.execute('select * from offsets'))
        assert b.execute('select count(*),count(vector) from frames').fetchone()==(n,m)
        for table in ['origins','offsets']:
            assert b.execute('select count(*) from '+table).fetchone()==a.execute('select count(*) from '+table).fetchone()
        selected=b.execute('select count(*) from fp16').fetchone()[0]
        b.execute('pragma wal_checkpoint(TRUNCATE)')
        return dict(rows=n,encoded=m,selected=selected,copied=copied,min_cosine=minimum,mean_cosine=total/num if num else None,bytes=dst.stat().st_size)
def migrate(tail):
    check();choose=retention.choices(ROOT)
    out={}
    for p in sorted(SRC.glob('??.sqlite')):
        out[p.stem]=sample(p,DST/p.name,choose,tail)
        if out[p.stem]['rows']:print(p.stem,out[p.stem],flush=True)
    assert set(p.name for p in DST.glob('??.sqlite'))==set(p.name for p in SRC.glob('??.sqlite'))
    print(len(out),'shards',sum(r['selected'] for r in out.values()),'retained of',len(choose))
    (D/'reports'/('tail.json' if tail else 'initial.json')).write_text(json.dumps(out,indent=2))
if __name__=='__main__':migrate(False)
