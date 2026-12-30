from scan import *
import scan
scan.existing=used()
rec=[]
for sub in sorted((B.parent/'仿真无用').glob('*REGULATED_ZONE*')):
 options=sorted(sub.glob('*.xml'),key=lambda p:h(p.name.encode()))
 for p in options[:12]:
  r=fetch((str(p),'DE'))
  if isinstance(r,dict):rec.append(r)
print(len(rec),collections.Counter(g[1] for x in rec for g in x['gt']))
Path('de.json').write_text(json.dumps(rec))
