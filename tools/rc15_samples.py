"""Review sheets from the previously scored development archive only."""
from rc15_freeze import *
from PIL import ImageDraw
import gzip

WEAK={'E_SIGN_CITY_LIMIT','E_SIGN_BICYCLE_STREET_END','E_SIGN_PEDESTRIAN_ZONE_END'}


def patch(p,box,side,wide=.34):
    x,y,u,v=box
    im=Image.open(p).convert('RGB')
    d=max(u-x,v-y)*wide
    x0=max(0,int(x-d));y0=max(0,int(y-d))
    a=im.crop((x0,y0,min(im.width,math.ceil(u+d)),min(im.height,math.ceil(v+d))))
    a=a.resize((round(side*a.width/max(a.size)),round(side*a.height/max(a.size))))
    return a


def nine():
    base=SIGN/'joint14'
    selected={z[0] for z in map(json.loads,gzip.open(base/'inputs.gz'))}
    fixes=json.loads(gzip.decompress((base/'val-geometry.gz').read_bytes()))['rows']
    rows=[]
    for t in map(json.loads,(SIGN/'sign-data/val.jsonl').read_bytes().splitlines()):
        if t['sha'] in selected and t['code'] in WEAK:
            x,y,u,v=t['box']
            if min(u-x,v-y)>=24:
                check([t['box'],t['code'],t['number']] in fixes[t['sha']],'reference')
                rows.append(t)
    check(len(rows)==9,'expected nine')
    rows.sort(key=lambda t:(t['code'],t['country'],t['sha']))
    page=Image.new('RGB',(900,900),'#0c2032')
    draw=ImageDraw.Draw(page)
    paths=[]
    for i,t in enumerate(rows):
        b=t['box'];x=300*(i%3);y=300*(i//3)
        p=Path(t['path'])
        check(sha(p.read_bytes())==t['sha'],'raw')
        xml=ET.parse(p.with_suffix('.xml'))
        obj=next(o for o in xml.findall('.//TrafficSign/Object') if list(sign_bounds(o.attrib))==b)
        label=obj.get('definition')+' / '+obj.get('isCovered')
        draw.text((x+9,y+4),'%d %s  %s'%(i+1,t['country'],t['code']),fill='white')
        draw.text((x+9,y+24),'%d x %d   %s'%(round(b[2]-b[0]),round(b[3]-b[1]),label),fill='#96d5ff')
        a=patch(p,b,235)
        page.paste(a,(x+(300-a.width)//2,y+49+(235-a.height)//2))
        paths.append(dict(sha=t['sha'],box=b,country=t['country'],code=t['code'],quality=label,group=t['group']))
    save(ROOT/'weak-nine.json',paths)
    with (ROOT/'weak-nine.jpg').open('xb') as f:page.save(f,'JPEG',quality=96)


def transfer():
    source=read(ROOT/'locked/transfer.json')
    out=Image.new('RGB',(1440,6*300),'#122437')
    for i,t in enumerate(source[::100]):
        im=Image.open(t['path']).convert('RGB')
        draw=ImageDraw.Draw(im)
        for b,code,*_ in t['gt']:draw.rectangle(b,outline='cyan',width=4)
        draw.text((42,32),t['country'],fill='white')
        out.paste(im.resize((720,293)),(720*(i%2),300*(i//2)))
    with (ROOT/'transfer-audit.jpg').open('xb') as f:out.save(f,'JPEG',quality=89)


if __name__=='__main__':
    local();nine();transfer()
