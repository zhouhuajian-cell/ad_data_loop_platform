"""Versioned XML geometry for archival TSR validation. No predictions used."""
import json,re,math
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET
from rc15_freeze import check,ROOT,SIGN,read,save,local,sha,map_xml_object_to_class,reading
PINS={'hold':'89c9f7323d06b86c64c4834380495e56d759c029539e6cbd7bdf9c619524d657',
      'transfer':'9bd35c9627e5d14886d041725630e8e7d717ce746396280ca13d068592b89107'}
RESERVE={'RO','NL','SE'}
CAL={'BE','FI','HR','PT'}


def polygon(a,size):
    ids=sorted({m[1] for k in a if (m:=re.fullmatch(r'edgePts(\d+)[XY]',k))})
    if len(ids)<2 or (a.get('shape')=='TRIANGLE' and len(ids)!=3):
        raise ValueError('points')
    pts=[(float(a['edgePts'+i+'X']),float(a['edgePts'+i+'Y'])) for i in ids]
    if not all(math.isfinite(v) for pt in pts for v in pt):raise ValueError('non-finite')
    if len(ids)>2 and not any((x-pts[0][0])*(v-pts[0][1])!=(y-pts[0][1])*(u-pts[0][0])
                              for x,y in pts for u,v in pts):raise ValueError('collinear')
    xs,ys=zip(*pts)
    raw=[min(xs),min(ys),max(xs),max(ys)]
    b=[max(0,raw[0]),max(0,raw[1]),min(size[0],raw[2]),min(size[1],raw[3])]
    if b[2]<=b[0] or b[3]<=b[1]:raise ValueError('empty')
    return b,b!=raw


def reparse(row):
    xml=Path(row['path']).with_suffix('.xml').read_bytes()
    check(sha(xml)==row['xml_sha'],'xml')
    out=dict(row,gt=[],ignore=[],bad=Counter())
    for obj in ET.fromstring(xml).findall('.//TrafficSign/Object'):
        a=obj.attrib
        try:box,clipped=polygon(a,row['size'])
        except (ValueError,KeyError):
            out['bad']['invalid']+=1
            continue
        if clipped:out['bad']['clipped']+=1
        if a.get('labelType')!='POS' or a.get('isVirtualScene')!='false':
            out['ignore'].append(box);continue
        code=map_xml_object_to_class(a)
        out['gt'].append([box,code,reading(a,code),a.get('definition'),a.get('isCovered'),a.get('shape')])
    return out


def freeze():
    local()
    dest=ROOT/'locked';dest.mkdir(exist_ok=True)
    sets={'hold':[],'transfer':[],'cal':[],'auxiliary':[]}
    for name,pin in PINS.items():
        a=(ROOT/'archive'/(name+'.json')).read_bytes()
        check(sha(a)==pin,'source drift')
        for r in json.loads(a):
            cc=r['country']
            group='auxiliary' if cc in RESERVE else 'cal' if cc in CAL else name
            sets[group].append(reparse(r))
    meta={}
    for k,rs in sets.items():
        gt=dest/(k+'.json')
        images=dest/(k+'.inputs')
        save(gt,rs)
        save(images,[{f:r[f] for f in ('sha','path','country')} for r in rs])
        meta[k]=dict(n=len(rs),gt=sha(gt.read_bytes()),images=sha(images.read_bytes()),
                     annotations=sum(len(r['gt']) for r in rs),
                     bad=sum((r['bad'] for r in rs),Counter()))
        print(k,meta[k])
    save(dest/'manifest.json',meta)


if __name__=='__main__':freeze()
