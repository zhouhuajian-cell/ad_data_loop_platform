"""Audit all train and held-out XML against the frozen source ledger; rebuild only changed crops."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip,json,hashlib
from rc12_sign_data import LEDGER,RAW,checked,parse_objects
from rc14_infer import D,S,config,sha,read,check,crop


def main():
    config()
    import cv2,numpy as np
    cv2.setNumThreads(1)
    check(D.resolve()==D and sha(LEDGER)=='a3dfc7cfc47bc7e64c9a0b5d9394008a32c814d912015bb817ffee581f0c19c8','ledger')
    codes=set(read(S/'run/done.json')['codes'])
    ledger={r['sha']:r for r in map(json.loads,LEDGER.read_bytes().splitlines()) if r['status'] in ('train','val')}
    def parse(sid):
        r=ledger[sid]
        blob=checked((RAW/r['path']).with_suffix('.xml'),r['xml_sha'])
        if 'size' not in r:
            from PIL import Image
            import io
            with Image.open(io.BytesIO(checked(RAW/r['path'],sid))) as im:r['size']=im.size
        import xml.etree.ElementTree as ET
        from rc12_sign_data import sign_bounds
        mapping={}
        for obj in ET.fromstring(blob).findall('.//TrafficSign/Object'):
            a=obj.attrib
            if a.get('labelType')!='POS' or a.get('isVirtualScene')!='false' or a.get('shape')!='TRIANGLE':continue
            oldbox=tuple(float(a[f'edgePts0{p}{axis}']) for p in (0,1) for axis in 'XY')
            try:mapping[oldbox]=sign_bounds(a)
            except (ValueError,KeyError):continue
        return parse_objects(blob,r['size'],codes),mapping
    def sample(item):
        sid,changes=item
        raw=checked(RAW/ledger[sid]['path'],sid)
        im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
        return [(i,crop(im,b)) for i,b in changes]
    for split in ('val','train'):
        dest=D/(split+'-geometry.gz')
        if dest.exists():continue
        meta=S/'cache'/(split+'.json')
        check(sha(meta)==read(S/'cache/ready.json')['inputs'][split]['boxes'],'metadata')
        old=defaultdict(list)
        for i,t in enumerate(read(meta)):
            old[t['sha']].append((i,t))
        ids=list(old)
        check(all(ledger[sid]['status']==split for sid in ids),'split')
        corrected={};delta=Counter();changed=defaultdict(list);rejected=Counter()
        with ThreadPoolExecutor(5) as pool:
            for start in range(0,len(ids),256):
                group=ids[start:start+256]
                for sid,((rows,excluded),mapping) in zip(group,pool.map(parse,group)):
                    rejected.update(excluded)
                    before=old[sid]
                    rejected['difference']+=len(rows)-len(before)
                    for i,t in before:
                        b=mapping.get(tuple(t['box']))
                        if b and list(b)!=t['box'] and (b,t['code'],t['number']) in rows:
                            delta[t['code']]+=1
                            changed[sid].append((i,b))
                    if split=='val':corrected[sid]=rows
                if start%8192==0:print(split,start,len(ids),sum(delta.values()))
            print(split,'reparsed',len(ids),delta,rejected)
            if split=='train':
                views=[];indices=[]
                for bunch in pool.map(sample,changed.items()):
                    for i,img in bunch:indices.append(i);views.append(img)
                np.savez(D/'corrections.npz',ids=np.array(indices),pixels=np.stack(views))
            with gzip.open(dest,'xt') as f:json.dump(dict(changes=delta,rows=corrected),f)
            print('done',split,sha(dest))


if __name__=='__main__':main()
