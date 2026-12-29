"""Local, attributed Panoramax training archive. Do not mix third-party crops into holdouts."""
from rc15_freeze import *
from rc15_samples import WEAK
import zipfile
import numpy as np
from PIL import ImageDraw

SRC=Path('/opt/datasets/tsr_more')
MAPPING={'city:start':'E_SIGN_CITY_LIMIT','zone:pedestrian:end':'E_SIGN_PEDESTRIAN_ZONE_END',
         'bicycle:end':'E_SIGN_BICYCLE_STREET_END'}


def load():
    local()
    check(SRC.resolve()==SRC and SRC.stat().st_dev==ROOT.stat().st_dev,'expected local dataset')
    out=ROOT/'extra';out.mkdir(exist_ok=True)
    check(out.resolve()==out,'private storage')
    archives=sorted(SRC.glob('Panoramax*/train.zip'))
    records=[];seen=set();skip=Counter();licenses={}
    for p in archives:
        check(p.resolve()==p and p.stat().st_dev==ROOT.stat().st_dev,'unexpected mount')
        meta=(p.parent/'README.md').read_bytes()
        check(b'license: cc-by-sa-4.0' in meta,'license')
        licenses[p.parent.name]=dict(path=str(p.parent),notice=sha(meta),terms='CC BY-SA 4.0')
        with zipfile.ZipFile(p) as z:
            for name in sorted(z.namelist()):
                if name.endswith('/') or len(name.split('/'))!=3:continue
                s,k,f=name.split('/')
                if s!='train' or k not in MAPPING or not f.lower().endswith(('.jpg','.jpeg','.png')):continue
                raw=z.read(name)
                sid=sha(raw)
                with Image.open(io.BytesIO(raw)) as src:
                    im=src.convert('RGB')
                    pix=sha(im.tobytes())
                if sid in seen or pix in seen:skip['duplicate']+=1;continue
                if min(im.size)<24:skip['small']+=1;continue
                seen.update([sid,pix])
                records.append(dict(source=p.parent.name,name=name,sha=sid,pixel=pix,size=im.size,
                         code=MAPPING[k],cc=f.split('_')[0],patch=im))
    for start in range(0,len(records),100):
        page=Image.new('RGB',(1020,1040),'#0b2135');d=ImageDraw.Draw(page)
        for j,item in enumerate(records[start:start+100]):
            x=j%10*102;y=j//10*104
            page.paste(item['patch'].resize((98,82)),(x,y+18))
            d.text((x,y),'%03d %s %s'%(j+start,item['cc'],item['code'][7:10]),fill='white')
        with (out/('inspect-%03d.jpg'%start)).open('xb') as f:page.save(f,'JPEG',quality=89)
    with (out/'x.npy').open('xb') as f:
        np.save(f,np.stack([np.asarray(t.pop('patch').resize((64,64)))[:,:,::-1] for t in records]))
    save(out/'source.json',dict(licenses=licenses,samples=records,excluded=skip))
    print('candidates',len(records),Counter(r['code']for r in records),skip,sha((out/'source.json').read_bytes()))


if __name__=='__main__':load()
