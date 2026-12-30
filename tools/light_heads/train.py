from pathlib import Path
import json,hashlib,os,time,io
import numpy as np
from heads import fit,predict
D=Path('private')
V=Path('versions')
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(Path(p).read_bytes())
def key(x):return sha(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def put(p,raw):
    if p.exists():
        if p.read_bytes()!=raw:raise ValueError('version collision: '+p.name)
        return
    with p.open('xb') as f:f.write(raw)
def save(p,x):put(p,json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False).encode())
def load(p):return json.loads(Path(p).read_bytes())
def group(s):
    t,n=s.rsplit('_',1)
    return t,int(n)//3
def validate(panel):
    seen=set();splits={}
    for i,r in enumerate(panel['rows']):
        if r['idx']!=i or r['h'] in seen:raise ValueError('duplicate or unordered image')
        seen.add(r['h'])
        if not r['path'].startswith('/mnt/logs_new/') or '..' in Path(r['path']).parts:raise ValueError('invalid source')
        t,g=group(r['seg'])
        if r['split']!='test' and t+'_'+str(g) in panel['held']:raise ValueError('audit group')
        if r['split']!=splits.setdefault((t,g),r['split']):raise ValueError('group leakage')
def labeled(panel,rows,split):
    idx=[];labels=[]
    for r in rows:
        i=r['index'];src=panel['rows'][i]
        if src['split']!=split or src['h']!=r['sha'] or i in idx:raise ValueError('label binding')
        if r['author']!='assistant_visual_experiment_only' or digest(D/f'{i:03d}.jpg')!=r['display']:raise ValueError('review drift')
        if len(r['y'])!=len(panel['classes']) or not set(r['y'])<={0,1,-1}:raise ValueError('label value')
        idx.append(i);labels.append(r['y'])
    return np.array(idx),np.asarray(labels,dtype=int)
def data():
    panel=load(D/'samples.json')
    panel['rows'].extend(load(D/'extra.json'))
    validate(panel)
    z=np.load(D/'bank.npz')
    x=np.vstack([z['x'],np.load(D/'extra.npy')])
    if x.shape!=(len(panel['rows']),1152):raise ValueError('shape')
    return panel,x,z['text']
def train():
    cfg=load('protocol.json')
    panel,x,text=data()
    if cfg['classes']!=panel['classes'] or cfg['promotion'] is not False:raise ValueError('not a shadow experiment')
    a,y=labeled(panel,load(D/'train.json')+load(D/'additional.json'),'train')
    b,z=labeled(panel,load(D/'dev.json'),'dev')
    other=[r['idx'] for r in panel['rows'] if r['split']!='train']
    sim=x[a]@x[other].T
    if sim.max()>.975:raise ValueError('cross-split near duplicate')
    manifest=dict(encoder=panel['version'],protocol=cfg,fit_count=len(a),dev_count=len(b),
                  input_dim=x.shape[1],max_other_cosine=float(sim.max()),numpy=np.__version__,
                  files={n:digest(n) for n in ['heads.py','train.py','protocol.json','review.py','extra.py','mine.py']},
                  inputs={n:digest(D/n) for n in ['samples.json','train.json','dev.json','bank.npz','additional.json','extra.json','extra.npy']})
    version=key(manifest)[:16];root=V/version;root.mkdir(exist_ok=True,parents=True)
    start=time.monotonic()
    model,summary=fit(x[a],y,x[b],z,text,cfg)
    elapsed=time.monotonic()-start
    raw=io.BytesIO();np.save(raw,model,allow_pickle=False)
    put(root/'weights.npy',raw.getvalue())
    save(root/'model.json',dict(version=version,sha256=digest(root/'weights.npy'),manifest=manifest,selection=summary,
          variants=['text','ridge','selected'],published=False))
    print(version,len(a),len(b),round(elapsed,5),len(raw.getvalue()),manifest['max_other_cosine'])
    for r in summary:print(r)
    return version
def restore(root,encoder):
    meta=load(root/'model.json')
    if meta['version']!=key(meta['manifest'])[:16] or meta['version']!=root.name:raise ValueError('model version')
    if meta['manifest']['encoder']!=encoder or digest(root/'weights.npy')!=meta['sha256']:raise ValueError('weights or encoder mismatch')
    if digest(Path(__file__).with_name('heads.py'))!=meta['manifest']['files']['heads.py']:raise ValueError('ranker changed')
    return meta,np.load(root/'weights.npy',allow_pickle=False)
if __name__=='__main__':train()
