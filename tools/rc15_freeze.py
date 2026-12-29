"""Freeze archival ADLoop deliveries on the isolated local disk without consulting any detector."""
import os, sys, hashlib, json, math, io, re
from pathlib import Path
import xml.etree.ElementTree as ET
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from rc12_sign_data import map_xml_object_to_class,sign_bounds,reading

M=Path('/data/models/tsr_sign_global/runs')
ROOT=M/'rc15-20261229'
OLD=M/'tsr-recovery-rc8-20261227'
SIGN=M/'rc12_small_20261229'
SOURCE=Path('/mnt/done_data/05_tlts/oversea_tsr/交付')
PACKS=('overseas_tsr_20260527_800','overseas_tsr_20260616_2200')
TARGET=('AT','CZ')


def check(x,msg):
    if not x:raise ValueError(msg)


def local():
    check(ROOT==Path.cwd()==ROOT.resolve() and ROOT.stat().st_dev==Path('/data').stat().st_dev,'local only')
    check(os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize>80*2**30,'storage reserve')
    for name in ('HOME','TMPDIR','TORCH_HOME','YOLO_CONFIG_DIR','HF_HOME','MPLCONFIGDIR','XDG_CACHE_HOME','CUDA_CACHE_PATH'):
        os.environ[name]=str(ROOT/'runtime')
    os.umask(0o077)
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',YOLO_OFFLINE='true',
                      YOLO_AUTOINSTALL='false',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1')


def sha(blob):return hashlib.sha256(blob).hexdigest()


def write(p,blob):
    check(ROOT in p.parents and p.resolve()==p,'destination')
    if p.exists():
        check(p.read_bytes()==blob,'immutable output changed '+p.name)
        return
    with p.open('xb') as f:f.write(blob)


def save(p,obj):
    write(p,(json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode())


def read(p):return json.loads(p.read_bytes())


def safe_read(p):
    check(p.resolve(strict=True)==p and SOURCE in p.parents and
          os.statvfs(p).f_flag&os.ST_RDONLY,'network source is not isolated')
    return p.read_bytes()


def new_item(args):
    country,part,f=args
    img=safe_read(f)
    xml=safe_read(f.with_suffix('.xml'))
    with Image.open(io.BytesIO(img)) as im:
        w,h=im.size
        check(im.format=='JPEG' and im.getexif().get(274,1)==1,'image')
        im.verify()
    root=ET.fromstring(xml)
    signs=root.findall('.//TrafficSign')
    check(len(signs)==1 and int(signs[0].get('Amount'))==len(signs[0].findall('Object')),'frame contents')
    boxes=[];unknown=[];bad=Counter()
    for obj in signs[0].findall('Object'):
        a=obj.attrib
        try:x,y,u,v=sign_bounds(a)
        except (KeyError,ValueError):
            bad['malformed']+=1;continue
        if not all(math.isfinite(q) for q in (x,y,u,v)) or not(0<=x<u<=w and 0<=y<v<=h):
            bad['out_of_bounds']+=1;continue
        b=[x,y,u,v]
        if a.get('labelType')!='POS' or a.get('isVirtualScene')!='false':
            unknown.append(b);continue
        code=map_xml_object_to_class(a)
        boxes.append([b,code,reading(a,code),a.get('definition'),a.get('isCovered'),a.get('shape')])
    sid=sha(img)
    path=ROOT/'archive'/'images'/(sid+'.jpg')
    write(path,img)
    write(path.with_suffix('.xml'),xml)
    return dict(country=country,sha=sid,path=str(path),original=str(f.relative_to(SOURCE)),xml_sha=sha(xml),
                size=[w,h],part=part,gt=boxes,ignore=unknown,bad=bad,
                missing=sum(len(s.findall('Object')) for s in root.findall('.//MissedLabel')))


def existing():
    prev=defaultdict(set)
    for f in [OLD/'gt02/ledger.jsonl',M/'rc10_1228/data1/rows.jsonl',*sorted((OLD/'panels1').glob('*.jsonl')),
              OLD/'negcal1/negative.jsonl',SIGN/'sign-data/train.jsonl',SIGN/'sign-data/val.jsonl']:
        for line in f.read_bytes().splitlines():
            r=json.loads(line)
            for k in ['sha','image_sha','source_sha','pixel_sha']:
                if r.get(k):prev[r[k]].add(str(f.relative_to(M)))
    for sid in read(M/'v3-ro-20261226/sources.json')['selected']:prev[sid].add('v3')
    return prev


def freeze():
    local()
    check(os.statvfs(SOURCE).f_flag&os.ST_RDONLY,'bind the source read-only')
    dest=ROOT/'archive'
    check(dest.resolve()==dest,'unsafe destination')
    (dest/'images').mkdir(parents=True,exist_ok=True)
    prior=existing()
    tasks=[]
    for pack in PACKS:
        for c in sorted((SOURCE/pack).iterdir()):
            if not re.fullmatch('[A-Z]{2}',c.name):continue
            check(not c.is_symlink(),'country link')
            for folder in sorted(c.iterdir()):
                if not folder.is_dir():continue
                check(not folder.is_symlink(),'group link')
                imgs=sorted(p for p in folder.iterdir() if p.suffix.lower()=='.jpg')
                tasks.extend((c.name,folder.name,p) for p in imgs)
    print('inputs',Counter((cc,part) for cc,part,_ in tasks))
    results=[]
    with ThreadPoolExecutor(4) as pool:
        for i,item in enumerate(pool.map(new_item,tasks)):
            if i%200==0:print('copied',i)
            results.append(item)
    split=defaultdict(list);audit=Counter()
    seen=set()
    for item in sorted(results,key=lambda r:(r['country'] not in TARGET,r['original'])):
        sid=item['sha'];cc=item['country']
        if sid in seen:audit['duplicate_'+cc]+=1;continue
        if sid in prior:audit['overlap_'+cc]+=1;continue
        seen.add(sid)
        split['hold' if cc in TARGET else 'transfer'].append(item)
    pins={}
    for name,rows in split.items():
        f=dest/(name+'.json')
        save(f,rows)
        pins[name]=sha(f.read_bytes())
        print(name,len(rows),pins[name],Counter(r['country']for r in rows),
              Counter(tuple(r['size']) for r in rows),sum((Counter(r['bad'])for r in rows),Counter()),
              sum(r['missing'] for r in rows))
    save(dest/'ready.json',dict(pins=pins,inputs=len(tasks),ledger_count=len(prior),excluded=audit))
    print('complete',len(prior),audit)


if __name__=='__main__':freeze()
