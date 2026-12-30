from mine import *
def more():
    orig=read(D/'samples.json');cfg=read(Path('protocol.json'));held=set(orig['held'])
    old=read(prior/'panel.json')['rows']+read(prior/'supp.json')['rows']
    bank=np.load(D/'bank.npz')
    x=bank['x']
    # Query by text plus the visual centroid of the initial training positives.
    positives=[r['index'] for r in read(D/'train.json') if r['y'][2]==1]
    w=bank['text'][2];p=x[positives].mean(0);p/=np.linalg.norm(p)
    blocked={r['sha'] for r in old}|{r['h'] for r in orig['rows']}
    recent=collections.defaultdict(list)
    for r in orig['rows']:recent[r['seg']].append(r['pos'])
    sigs=[fingerprint(Image.open(D/('%03d.jpg'%r['idx']))) for r in orig['rows']]
    extras=[];feats=[]
    for cc in ['AT','RO']:
        with contextlib.closing(connect(cc)) as db:
            rows=db.execute('select path,stamp,sha,segment,pos,road,vector from frames where vector is not null order by id').fetchall()
        indices=[i for i,r in enumerate(rows) if r[2] not in blocked and split(r[3],held)=='train' and '20260916_193633' not in r[3]]
        z=np.stack([np.frombuffer(rows[i][-1],'<f2') for i in indices]).astype('f')
        scores=z@w+.12*(z@p)
        tried=collections.defaultdict(list);count=0;attempts=0
        for ii in np.argsort(-scores):
            path,st,h,seg,pos,road,v=rows[indices[ii]]
            if any(abs(pos-j)<80 for j in recent[seg]+tried[seg]) or len(tried[seg])>=2:continue
            if h in blocked or stamp(checkpath(path))!=st:continue
            tried[seg].append(pos);attempts+=1
            if attempts>44:break
            raw=sf.read_bytes(path);time.sleep(.18)
            assert digest(raw)==h
            im=Image.open(io.BytesIO(raw)).convert('RGB')
            sig=fingerprint(im)
            if np.min(np.abs(np.stack(sigs)-sig).mean((1,2)))<10:continue
            sigs.append(sig);blocked.add(h)
            idx=len(orig['rows'])+len(extras)
            extras.append(dict(idx=idx,cc=cc,h=h,seg=seg,pos=pos,path=path,rev=st,source='bike-hard',split='train',road=road))
            feats.append(z[ii]);count+=1
            im.thumbnail((1024,576));im.save(D/f'{idx:03}.jpg',quality=92)
            if count==10:break
        print(cc,count,attempts)
    with open(D/'extra.json','x') as f:json.dump(extras,f,sort_keys=True)
    np.save(D/'extra.npy',np.stack(feats))
    a=Image.new('RGB',(1600,5*176))
    for j,r in enumerate(extras):
        im=Image.open(D/('%03d.jpg'%r['idx'])).resize((400,225)).crop((0,28,400,204))
        d=ImageDraw.Draw(im);d.rectangle((0,0,40,18),fill='black');d.text((4,1),str(r['idx']),fill='white')
        a.paste(im,((j%4)*400,(j//4)*176))
    a.save('preview/s160.jpg',quality=94)
if __name__=='__main__':more()
