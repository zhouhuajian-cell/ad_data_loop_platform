from pathlib import Path
import hashlib,io,json,sys,os,time,random,collections,contextlib,shutil
import numpy as np
from PIL import Image,ImageDraw
sys.path.insert(0,'/data/avsynth/state/visual-country-v1/code')
from shared import connect,checkpath,stamp,sf,VER,countries
prior=Path('/data/avsynth/experiments/obstacle-loop-20261230')
D=Path('private')
classes=['pedestrian','rider','motorcycle','car','truck']
arms=['train','dev','test']
def digest(data):return hashlib.sha256(data).hexdigest()
def read(p):return json.loads(p.read_bytes())
def group(segment):
    trip,n=segment.rsplit('_',1)
    return trip+'_'+str(int(n)//3)
def split(seg,held):
    if group(seg) in held:return 'test'
    v=int(digest(('p1-head-1:'+group(seg)).encode())[:8],16)%7
    return ('test' if v==0 else 'dev' if v in (1,2) else 'train')
def fingerprint(image):
    return np.asarray(image.convert('L').resize((40,24)),dtype=np.float32)
def mine():
    if (D/'samples.json').exists():raise ValueError('snapshot exists')
    old=read(prior/'panel.json')['rows']+read(prior/'supp.json')['rows']
    held={group(r['segment']) for r in old if 'random' in r['arm']}
    used={r['sha'] for r in old};exclude={r['path'] for r in old}
    vecfile=prior/'prompts.npz'
    assert digest(vecfile.read_bytes())=='7f2e8a950e7d637f216d207973c2821ae5e0087596b2aa1c44a5bfa193ec1f32'
    prompt=np.load(vecfile)
    assert str(prompt['model'])==VER
    texts=prompt['text'].astype('f')
    assert list(read(prior/'panel.json')['queries'].keys())==sorted(classes)
    # The previous bank was serialized in query insertion order, verified by its ordered text identity.
    assert texts.shape==(5,1152)
    picked=[];features=[];sources={};signatures=[]
    for cc in countries():
        with contextlib.closing(connect(cc)) as db:
            db.execute('begin')
            rows=db.execute('select path,stamp,sha,segment,pos,road,vector from frames where vector is not null order by id').fetchall()
        sources[cc]=len(rows)
        if not rows:continue
        x=np.stack([np.frombuffer(r[-1],dtype='<f2') for r in rows]).astype('f')
        assert np.max(abs(np.linalg.norm(x,axis=1)-1))<.002
        scores=x@texts.T
        for arm in arms:
            pool=[j for j,r in enumerate(rows) if r[2] not in used and r[0] not in exclude and split(r[3],held)==arm]
            order=[sorted(pool,key=lambda j:-scores[j,i]) for i in range(5)]
            rand=pool.copy();random.Random('v1:'+cc+arm).shuffle(rand);order.append(rand)
            quotas=[10,10,9,5,5,9] if arm=='train' else [3,3,3,2,2,3]
            iterators=[iter(seq) for seq in order];spots=collections.defaultdict(list);counts=collections.Counter()
            for turn in range(max(quotas)):
                for i,it in enumerate(iterators):
                    if turn>=quotas[i]:continue
                    for j in it:
                        path,st,h,seg,pos,road,v=rows[j]
                        if h in used or len(spots[seg])>=3 or any(abs(pos-t)<160 for t in spots[seg]):continue
                        checkpath(path)
                        if stamp(path)!=st:continue
                        raw=sf.read_bytes(path);time.sleep(.18)
                        if digest(raw)!=h:raise ValueError('source drift')
                        im=Image.open(io.BytesIO(raw)).convert('RGB')
                        sig=fingerprint(im)
                        if signatures and np.min(np.abs(np.stack(signatures)-sig).mean(axis=(1,2)))<9:continue
                        signatures.append(sig);used.add(h);spots[seg].append(pos)
                        source=(classes+['random'])[i];counts[source]+=1
                        idx=len(picked)
                        item=dict(idx=idx,cc=cc,h=h,seg=seg,pos=pos,path=path,rev=st,source=source,split=arm,road=road)
                        picked.append(item);features.append(x[j])
                        im.thumbnail((1024,576));im.save(D/f'{idx:03}.jpg',quality=92)
                        break
            print(cc,arm,len(pool),counts,flush=True)
    np.savez(D/'bank.npz',x=np.stack(features),text=texts)
    (D/'samples.json').write_text(json.dumps(dict(version=VER,sources=sources,classes=classes,rows=picked,held=sorted(held)),sort_keys=True))
    preview(picked)
def preview(picked):
    for off in range(0,len(picked),20):
        a=Image.new('RGB',(1600,5*176),'#182032')
        for j,r in enumerate(picked[off:off+20]):
            im=Image.open(D/('%03d.jpg'%r['idx'])).resize((400,225)).crop((0,28,400,204))
            d=ImageDraw.Draw(im);d.rectangle((0,0,40,18),fill='black');d.text((4,1),str(r['idx']),fill='white')
            a.paste(im,((j%4)*400,(j//4)*176))
        a.save('preview/s%d.jpg'%off,quality=92)
if __name__=='__main__':mine()
