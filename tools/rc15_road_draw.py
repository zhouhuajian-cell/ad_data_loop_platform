"""Maximize blind separation from earlier timestamps. Keep Czech diagnostics labeled."""
from collections import Counter
from pathlib import Path
import json, random, re, os, sys, io
from rc15_road import (EU,OUT,SEED,distance,history,require,digest,environment)


def verify_path(path):
    require(EU in path.parents and path.resolve()==path and os.statvfs(path).f_flag & os.ST_RDONLY,'source')


def times_in_clip(clip,stamps):
    path=Path(clip['path'])
    verify_path(path)
    best=(0,None,None)
    for name in sorted(os.listdir(path)):
        m=re.fullmatch(r'[0-9]+_(\d{13})_13_[0-9]+\.jpg',name)
        if not m:continue
        ts=int(m[1])/1000
        if abs(ts-clip['start'])>180:continue
        gap=distance(stamps,ts)
        if gap>best[0]:best=(gap,ts,path/name)
    if best[0]>0:
        gap,t,p=best
        return dict(country=clip['country'],source=str(p),time=t,margin_s=round(gap,6),
                    group=clip['group'],known_recording=clip['used'],clip=path.name)


def preview():
    stamps,_,_,_=history()
    inv=json.loads((OUT/'inventory.json').read_bytes())
    cand=[v for v in inv if (v['country']=='AT' and not v['used'] and v['gap']>119) or
                              (v['country']=='CZ' and v['gap']>73)]
    with (OUT/'candidates.jsonl').open('x') as stream:
        for i,clip in enumerate(cand):
            row=times_in_clip(clip,stamps)
            if row:print(json.dumps(row,sort_keys=True),file=stream,flush=True)
            if i%30==0:print('index',i,len(cand),flush=True)
    print('ready',len(cand),flush=True)


def pick(rows,n,cc,rng):
    eligible=[r for r in rows if r['country']==cc and
              ((cc=='AT' and not r['known_recording'] and r['margin_s']>120) or
               (cc=='CZ' and r['margin_s']>60))]
    rng.shuffle(eligible)
    if cc=='AT':
        # Earliest finishing clips maximize the number separated by at least 120 s.
        independent=[]
        for row in sorted(eligible,key=lambda z:z['time']):
            if not independent or row['time']-independent[-1]['time']>120:independent.append(row)
        if len(independent)<=n:return independent
        while len(independent)>n:
            counts=Counter(v['group'] for v in independent)
            common=counts.most_common(1)[0][0]
            independent.remove(min((r for r in independent if r['group']==common),key=lambda r:r['margin_s']))
        return independent
    chosen=[]
    for margin in ([120] if cc=='AT' else [120,95,85,75,60]):
        groups=Counter(r['group'] for r in chosen)
        while len(chosen)<n:
            times=sorted(r['time'] for r in chosen)
            options=[r for r in eligible if r['margin_s']>margin and distance(times,r['time'])>120]
            if not options:break
            best=min(options,key=lambda r:(groups[r['group']],-r['margin_s']))
            chosen.append(best)
            groups[best['group']]+=1
    return chosen


def draw():
    from PIL import Image
    stamps,seen,blocked,recorded=history()
    rows=list(map(json.loads,(OUT/'candidates.jsonl').read_bytes().splitlines()))
    rng=random.Random(SEED)
    stack=[]
    for cc in ['AT','CZ']:
        picks=pick(rows,60,cc,rng)
        print(cc,len(picks),len({r['group'] for r in picks}),Counter(r['margin_s']>120 for r in picks),flush=True)
        for r in picks:
            path=Path(r['source'])
            verify_path(path)
            require(path.parent.name.lower() not in blocked and path.suffix=='.jpg','source reuse')
            require(r['known_recording']==(r['group'] in recorded),'recording drift')
            require(round(distance(stamps,r['time']),6)==r['margin_s'],'clock drift')
            data=path.read_bytes()
            sid=digest(data)
            with Image.open(io.BytesIO(data)) as im:
                require(im.format=='JPEG' and im.size==(1920,1080) and im.getexif().get(274,1)==1,'image')
                pix=digest(im.convert('RGB').tobytes())
            require(not {sid,pix,digest(str(path).encode())}&seen,'duplicate image')
            seen.update((sid,pix))
            strict=(not r['known_recording'] and r['margin_s']>120)
            stack.append((dict(r,sha=sid,pixel_sha=pix,size=[1920,1080],independent_recording=strict,
                               temporal_guard_120=r['margin_s']>120,role='blind_review' if strict else 'same_recording_diagnostic',
                               training=False),data))
    require(len(stack)==120,'need more examples')
    rng.shuffle(stack)
    (OUT/'frames').mkdir()
    with (OUT/'manifest.jsonl').open('x') as f:
        for i,(row,data) in enumerate(stack):
            p=OUT/'frames'/('%03d.jpg'%i)
            with p.open('xb') as stream:stream.write(data)
            require(digest(p.read_bytes())==row['sha'],'copy mismatch')
            print(json.dumps(dict(row,path=str(p)),sort_keys=True),file=f)
    print('done',digest((OUT/'manifest.jsonl').read_bytes()))


if __name__=='__main__':
    environment()
    {'preview':preview,'draw':draw}[sys.argv[1]]()
