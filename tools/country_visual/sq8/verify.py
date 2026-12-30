from migrate import *
def verify(old,new,deep):
    check()
    # Match paths, hashes, job ownership and FP16 byte identity. During the initial Online copy,
    # only rows not yet encoded can advance in the source.
    totals=[0]*4;report={}
    q=np.load('/data/avsynth/experiments/vru-heads-20261231/private/prompts.npy').astype('f')
    q/=np.linalg.norm(q,axis=1,keepdims=True)
    base=[];trial=[]
    for p in sorted(old.glob('??.sqlite')):
        with contextlib.closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)) as a,contextlib.closing(sqlite3.connect((new/p.name).as_uri()+'?mode=ro',uri=True)) as b:
            a.execute('begin');b.execute('begin')
            c=sq.get(b); assert c is not None
            assert b.execute("pragma quick_check").fetchone()==('ok',)
            assert not b.execute('select 1 from origins o left join frames f on o.frame=f.id where f.id is null limit 1').fetchone()
            assert not b.execute('select 1 from frames where vector is not null and length(vector)<>1152 limit 1').fetchone()
            originals={h:sq.training_vector(b,h) for h, in b.execute('select sha from fp16')}
            n,encoded,high=b.execute("select count(*),count(vector),coalesce(max(id),0) from frames").fetchone()
            cur=a.execute('select * from frames where id<=? order by id',(high,))
            result=b.execute('select * from frames order by id')
            verified=0
            while True:
                l=cur.fetchmany(1024);r=result.fetchmany(1024)
                if not l and not r:break
                assert len(l)==len(r)
                z=[];y=[]
                for u,v in zip(l,r):
                    assert u[:5]==v[:5]
                    if v[7] is None:continue
                    assert u[:7]==v[:7] and u[8:]==v[8:]
                    if u[6] in originals:assert originals[u[6]]==u[7]
                    z.append(u[7]);y.append(v[7])
                if not z:continue
                x=np.frombuffer(b''.join(z),'<f2').reshape(-1,sq.D).astype('f')
                code=np.frombuffer(b''.join(y),'u1').reshape(-1,sq.D)
                assert np.array_equal(c.pack(x),code)
                verified+=len(x)
                if deep:
                    base.append(q@(x/np.linalg.norm(x,axis=1,keepdims=True)).T)
                    trial.append(q@c.unpack(code).T)
            assert verified==encoded
            assert len(originals)==b.execute('select count(distinct f.sha) from frames f join keep k on f.sha=k.sha where f.vector is not null').fetchone()[0]
            report[p.stem]=[n,encoded,len(originals)]
            for i,v in enumerate([n,encoded,len(originals),new.joinpath(p.name).stat().st_size]):totals[i]+=v
    out={'totals':totals,'countries':report}
    if deep:
        l,r=[np.argsort(-np.hstack(v),axis=1)[:,:100] for v in (base,trial)]
        recalls=[len(set(u)&set(v)) for u,v in zip(l,r)]
        out.update(hits=recalls,mean=sum(recalls)/len(recalls))
    print(out,flush=True)
    (D/'reports'/('precheck.json' if deep else 'recheck.json')).write_text(json.dumps(out))
if __name__=='__main__':verify(SRC,DST,True)
