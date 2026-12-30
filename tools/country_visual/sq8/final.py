from migrate import *
import sqlite3
def main():
    saved=json.loads((D/'reports/release.json').read_text())
    for file,hashes in saved.items():
        actual=hashlib.sha256(Path(file).read_bytes()).hexdigest()
        if actual!=hashes['new']:
            assert Path(file).name=='status.py' and Path(file).read_bytes()==(D/'code/status.py').read_bytes()
            hashes['pre_fix']=hashes['new'];hashes['new']=actual
    dst=D/'reports/release.verified'
    if not dst.exists():
        dst.write_text(json.dumps(saved,indent=2,sort_keys=True))
        (D/'reports/release.json').replace(D/'reports/release.initial.json')
        dst.replace(D/'reports/release.json')
    total=retained=fresh=0;drop=0
    for src in sorted(DST.glob('??.sqlite')):
        with contextlib.closing(sqlite3.connect(src.as_uri()+'?mode=ro',uri=True)) as old,contextlib.closing(sqlite3.connect((SRC/src.name).as_uri()+'?mode=ro',uri=True)) as new:
            new.execute('begin');c=sq.get(new)
            originals={h:sq.training_vector(new,h) for h, in new.execute('select sha from fp16')}
            retained+=len(originals)
            n=old.execute('select count(*) from frames where vector is not null').fetchone()[0]
            cur=old.execute('select * from frames order by id')
            cand=new.execute('select * from frames order by id')
            while True:
                a=cur.fetchmany(512)
                if not a:break
                b=cand.fetchmany(len(a));assert len(b)==len(a)
                for r,v in zip(a,b):
                    assert r[:5]==v[:5]
                    if r[7] is not None:
                        assert r[5:7]==v[5:7] and v[7] is not None
                        if r[6] in originals:assert originals[r[6]]==r[7]
                z=[r[7] for r in a if r[7] is not None]
                if z:
                    y=np.frombuffer(b''.join(z),'<f2').reshape(-1,1152)
                    assert c.pack(y).tobytes()==b''.join(v[7] for r,v in zip(a,b) if r[7] is not None)
            total+=n
            fresh+=new.execute("select count(*) from frames where vector is not null").fetchone()[0]-n
            drop+=new.execute("select count(*) from frames where error is not null").fetchone()[0]
    assert fresh>0 and retained>=694
    res=dict(before=total,fp16=retained,incremental=fresh,errors=drop,codec=sq.FMT,calibration=sq.PIN)
    print(res);(D/'reports/after.json').write_text(json.dumps(res))
if __name__=='__main__':main()