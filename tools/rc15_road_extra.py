"""Supplemental camera diagnostics, nominal clocks may be remapped. Never infer negatives."""
from rc15_road import environment, history, require, OUT, SEED, digest
from pathlib import Path
import io,json,re,random,os,sys
from collections import Counter

SHARE=Path('/mnt/done_data')
EU=SHARE/'28_overseas/Europe'


def fingerprint(body):
    from PIL import Image
    with Image.open(io.BytesIO(body)) as im:
        require(im.size==(1920,1080) and im.format=='JPEG' and im.getexif().get(274,1)==1,'unexpected format')
        pix=digest(im.convert('RGB').tobytes())
        grid=im.convert('L').resize((17,16)).tobytes()
        difference=0
        for i in range(16):
            for j in range(16):
                ix=i*17+j
                difference=2*difference+int(grid[ix]<grid[ix+1])
        return pix,difference


def distinct(code,bank):
    return all(bin(x^code).count('1')>12 for x in bank)


def safe(path):
    require(path.resolve()==path and os.statvfs(path).f_flag&os.ST_RDONLY and EU in path.parents,'source alias')


def main(cc='CZ'):
    require(cc in ('AT','CZ'),'country')
    environment()
    require(SHARE.resolve()==SHARE and os.statvfs(SHARE).f_flag&os.ST_RDONLY,'ro mount')
    _,blocked,_,_=history()
    first=(OUT/'manifest.jsonl').read_bytes()
    require(digest(first)=='020e73c0510d89d9e4f88bcf7e10e72deff064e79239557ba3d8454f33c50f5d','initial set')
    bank=[]
    sources=list(map(json.loads,first.splitlines()))
    if cc=='AT':
        cz=(OUT/'supplement/manifest.jsonl').read_bytes()
        require(digest(cz)=='8c0245a8e0911ad1004ba3ec0ce0a37290e2eaf9ed3de5c7b8587e098927660d','CZ archive')
        sources.extend(map(json.loads,cz.splitlines()))
    for r in sources:
        p=Path(r['path'])
        require(p.parent in (OUT/'frames',OUT/'supplement') and p.resolve()==p,'initial path')
        body=p.read_bytes()
        require(digest(body)==r['sha'],'input mismatch')
        blocked.update([r['sha'],r['pixel_sha']])
        bank.append(fingerprint(body)[1])
    rng=random.Random(SEED+1)
    samples=[];stats=Counter()
    batches=('chunk_0182','chunk_1226') if cc=='CZ' else ('chunk_0170','chunk_0171','chunk_0172')
    for batch in batches:
        root=EU/cc/batch
        safe(root)
        choices=sorted(root.iterdir())
        rng.shuffle(choices)
        for uuid in choices:
            if stats[batch]>=60//len(batches):break
            if not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',uuid.name):
                stats['noncanonical']+=1
                continue
            safe(uuid)
            path=uuid/'img_ori/camera_front_wide_120fov'
            if not path.is_dir():
                stats['no_camera']+=1
                continue
            safe(path)
            names=sorted(n for n in os.listdir(path) if re.fullmatch(r'\d{19}\.jpg',n))
            if not names:
                stats['empty']+=1
                continue
            p=path/rng.choice(names)
            safe(p)
            body=p.read_bytes()
            sid=digest(body)
            try:pix,dh=fingerprint(body)
            except (ValueError,OSError):
                stats['format']+=1
                continue
            if {pix,sid,digest(str(p).encode())}&blocked or not distinct(dh,bank):
                stats['duplicate']+=1
                continue
            row=dict(country=cc,group=uuid.name,batch=batch,source=str(p),sha=sid,pixel_sha=pix,
                     size=[1920,1080],time=int(p.stem)/1e9,time_ns=p.stem,clock='unverified_possible_reset',
                     dhash256='%064x'%dh,role='alternate_sensor_diagnostic',training=False,
                     independent_recording=False,temporal_guard_120=None)
            samples.append((row,body))
            blocked.update([pix,sid])
            bank.append(dh)
            stats[batch]+=1
            if len(samples)%25==0:print(len(samples),stats,flush=True)
    require(len(samples)==60 and len({r['group'] for r,_ in samples})==len(samples),'group reuse')
    rng.shuffle(samples)
    folder=OUT/('supplement' if cc=='CZ' else 'supplement-at')
    folder.mkdir()
    with (folder/'manifest.jsonl').open('x')as stream:
        for i,(row,body) in enumerate(samples):
            p=folder/('%03d.jpg'%i)
            with p.open('xb')as f:f.write(body)
            require(digest(p.read_bytes())==row['sha'],'copy mismatch')
            print(json.dumps(dict(row,path=str(p)),sort_keys=True),file=stream)
    print('verified',stats,digest((folder/'manifest.jsonl').read_bytes()))


if __name__=='__main__':main(*sys.argv[1:])
