from scan import *
import scan
existing=used()
scan.existing=existing
records=[]
for pack in B.iterdir():
 if '_CZ_' not in pack.name and '_AT_' not in pack.name:continue
 cc=pack.name.split('_')[3]; local=M/'v3-ro-20261226/raw'/pack.name/cc
 if not local.exists():continue
 catalog={p.stem:p for p in local.rglob('*.xml')}
 hits=collections.Counter()
 for tag in ('E_SIGN_REGULATED_ZONE_START','E_SIGN_REGULATED_ZONE_END'):
  for sub in (pack/'annotation_txt'/cc/'img_txt_1').glob('*/'+tag):
   for f in sub.glob('*.txt'):
    t=f.name.split('_')[2]
    p=catalog.get(t)
    if not p:continue
    hits['paths']+=1
    if not p.with_suffix('.jpg').exists():continue
    sha=h(p.with_suffix('.jpg').read_bytes())
    if sha in existing:continue
    gt,_=labels(p)
    if not any(z[1]==tag for z in gt):continue
    hits[tag]+=1
    records.append((str(p),cc))
 print(pack.name,hits,flush=True)
Path('cz-candidates.json').write_text(json.dumps(records))
