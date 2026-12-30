import sys
from train import *
from rank_heads import retrieve
from shared import sf
from PIL import Image,ImageDraw
import random
def run(version):
    p=V/version
    assert (p/'evaluation.json').exists()
    panel,_,_=data()
    used={group(r['seg']) for r in panel['rows']}
    prev=Path('/data/avsynth/experiments/obstacle-loop-20261230')
    for name in ('panel.json','supp.json'):
        used.update(group(r['segment']) for r in load(prev/name)['rows'])
    hits=[];sizes={}
    for cc in ['AT','RO']:
        sizes[cc],top=retrieve(version,cc,5,used,('text','selected'))
        hits+=top
    unique=sorted({r['sha'] for r in hits})
    random.Random(3021).shuffle(unique)
    assert not {r['h'] for r in panel['rows']}.intersection(unique)
    save(D/'new.json',dict(version=version,covered=sizes,rank_sha=digest('rank_heads.py'),hits=hits,blind=unique))
    print(sizes,len(unique),len(hits))
    for off in range(0,len(unique),20):
        page=Image.new('RGB',(1600,880))
        for j,h in enumerate(unique[off:off+20]):
            f=D/f'n{j+off}.jpg'
            if not f.exists():
                source=next(r['path'] for r in hits if r['sha']==h)
                raw=sf.read_bytes(source)
                if sha(raw)!=h:raise ValueError('drift')
                im=Image.open(io.BytesIO(raw)).convert('RGB')
                im.thumbnail((1024,576));im.save(f,quality=92);time.sleep(.18)
            im=Image.open(f).resize((400,225)).crop((0,28,400,204))
            d=ImageDraw.Draw(im);d.rectangle((0,0,40,18),fill='black');d.text((4,1),str(off+j),fill='white')
            page.paste(im,((j%4)*400,(j//4)*176))
        page.save(f'preview/n{off}.jpg',quality=93)
if __name__=='__main__':run(sys.argv[1])
