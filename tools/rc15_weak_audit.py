"""Audit historical TRAIN XML against the old SignNet crop ledger; never touch validation labels."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import math
import hashlib

from rc15_weak_data import OUT,RAW,LABELS,load_rows,check,check_host,digest,edge


def semantic(a):
    """Upstream overseas TLTS rules for the relevant flags; keep review flags separate."""
    if a.get('firstAttribute')!='LIMIT' or a.get('LimitType')!='SPEED' or a.get('type')=='MINSPEED':
        return None
    kind=a.get('LimitTypeOverseas')
    release=a.get('type')=='RELEASE'
    if kind=='CityLimit':
        return LABELS[6 if release else 5]
    if kind=='TrafficReduce':
        sub=a.get('trafficReduceSubType')
        if sub=='NonMotorizedArea':
            return LABELS[8 if release else 7]
        if sub=='PedestrianOrChild':
            return LABELS[10 if release else 9]
    if kind=='Zone':
        return LABELS[4 if release else 3]
    if kind=='Motorway':
        return LABELS[12 if release else 11]
    if kind in ('',None,'no') and release:
        return LABELS[2]
    return None


def audit():
    check_host()
    rows=load_rows('train')
    catalog=defaultdict(set)
    for r in rows:
        catalog[Path(r['path'])].add((tuple(r['box']),r['code']))
    ledger=RAW.parents[1]/'tsr-recovery-rc8-20261227/gt02/ledger.jsonl'
    check(ledger.resolve()==ledger and ledger.stat().st_dev==OUT.stat().st_dev,'source ledger')
    check(digest(ledger)=='a3dfc7cfc47bc7e64c9a0b5d9394008a32c814d912015bb817ffee581f0c19c8','ledger hash')
    source={RAW/r['path']:r for r in map(json.loads,ledger.read_bytes().splitlines()) if r['status']=='train'}
    check(set(catalog)<=source.keys(),'unregistered image')
    source_counts=Counter()
    selected_by_country=defaultdict(Counter)
    stats=defaultdict(Counter)
    vtags=Counter()
    overview=Counter()
    for i,(image,record) in enumerate(source.items()):
        expected=catalog.get(image,set())
        path=image.with_suffix('.xml')
        check(path.resolve()==path and RAW in path.parents and path.stat().st_dev==OUT.stat().st_dev,'raw XML')
        seen=set()
        blob=path.read_bytes()
        check(hashlib.sha256(blob).hexdigest()==record['xml_sha'],'input drift')
        for obj in ET.fromstring(blob).findall('.//TrafficSign/Object'):
            a=obj.attrib
            k=semantic(a)
            if k is None:
                continue
            vtags[(a.get('labelType',''),a.get('isVirtualScene',''))]+=1
            g=stats[k]
            g['all']+=1
            if a.get('labelType')!='POS':
                g['not_pos']+=1
                continue
            if a.get('isVirtualScene')!='false':
                g['virtual_or_unspecified']+=1
                continue
            try:
                b=tuple(float(a['edgePts0%d%s'%(p,z)]) for p in (0,1) for z in 'XY')
            except (ValueError,KeyError):
                g['bad_geometry']+=1
                continue
            if not all(math.isfinite(v)for v in b) or edge(b)<=0 or min(b)<0:
                g['invalid_two_point']+=1
            if (b,k) in seen:
                g['duplicate']+=1
                continue
            seen.add((b,k))
            if (b,k) in expected:
                g['exact']+=1
                selected_by_country[k][record['country']]+=1
                if a.get('definition')=='fuzzy' or a.get('isCovered')=='Level2':
                    g['review_flag']+=1
                if edge(b)>=17:
                    g['ge17']+=1
                if edge(b)>=24:
                    g['ge24']+=1
            elif any(b==other[0] for other in expected):
                g['different_class']+=1
            else:
                g['unindexed']+=1
                source_counts[(k,'whole_frame' if image not in catalog else 'partial_frame')]+=1
                overview[(k,a.get('shape'),a.get('type'))]+=1
        if i%12000==0:print(i,len(source),flush=True)
    rnd=json.loads((OUT/'train.json').read_bytes())
    for r in rnd:
        if r['code']in stats:
            stats[r['code']]['sampled']+=1
    result=dict(full_ledger_frames=len(source),by_country=selected_by_country,losses=str(source_counts),frames=len(catalog),source_count=len(rows),by_code=stats,review=str(vtags),
                unmatched_shapes=str(overview))
    with (OUT/'train-audit.json').open('x')as f:
        json.dump(result,f)
    print('done',json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':
    audit()
