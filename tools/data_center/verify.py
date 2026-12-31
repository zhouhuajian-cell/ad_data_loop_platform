from pathlib import Path
import sys,json,statistics,time,urllib.request
from publish import generate
sys.path.insert(0,'/opt/ue5_releases/adloop-catalog-20261231')
from catalog import pg
url='http://127.0.0.1:8010/v2/'
def get(path):
    with urllib.request.urlopen(url+path,timeout=10) as r:return r.read()
times=[]
for _ in range(15):
    start=time.monotonic()
    data=get('data-management/catalog.json')
    times.append((time.monotonic()-start)*1000)
d=json.loads(data)
src=Path('/opt/ue5_releases/adloop-catalog-20261231/data/overview.html').read_text()
assert generate(src,d)==d
assert len({(r['cc'],r['vehicle'],r['day']) for r in d['days']})==len(d['days'])
totals=[sum(r[k] for r in d['days']) for k in ('n','ready','kept','errors')]
expected=json.loads(pg('select json_build_array(count(*),sum(ready),sum(keep),sum(error)) from inventory.frames;'))
assert totals==expected,(totals,expected)
assert totals[0]==sum(sum(r[k] for k in ('ready','errors','external_only','pending')) for r in d['days'])
assert d['trend'][-1]['ready']==totals[1]
assert len(d['jobs'])==int(pg('select count(*) from inventory.jobs;'))
print('matched',totals,'bytes',len(data),'median ms',round(statistics.median(times),2),'max ms',round(max(times),2))
if 'live' in sys.argv:
    assert get('warehouse')==Path('entry.html').read_bytes()
    assert b'/warehouse?tab=assets' in get('data-management/index.html')
    assert b'nav-v1.js' not in get('tasks')
    print('entry and redirect OK')
