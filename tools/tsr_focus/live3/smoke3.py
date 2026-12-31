from stage3 import *
sys.path.extend([str(T),str(P/'dashboard')])
import candidate,torch,cv2,rc3_live,sqlite3
import collections
torch.set_num_threads(2);cv2.setNumThreads(1)
torch.cuda.set_per_process_memory_fraction(.52)
rows=json.load(open(D/RO/'rows.json'))
data=json.load(open(A/'audit.local'))['data']
chosen=set()
for code in (34,9,19,29):
 chosen.update([item[0] for item in data if item[4]==code][:5])
chosen.update([0,9,16,34,63,931,1883,2240])
def when(row):return rc3_live.stamp(row)
times={when(rows[i]) for i in chosen}
subset=[r for r in rows if any(abs(when(r)-t)<5500 for t in times)]
state=json.load(open(D/RO/'status.json'))
mode=sys.argv[1]
if mode=='full':subset=subset[:2]
path=W/('verified-'+mode)/RO
path.mkdir(parents=True,exist_ok=True)
result=candidate.run_job(path,subset,state['config']['tsr_route']['sha256'],mode=mode)
print(result)
assert result['version']==rc3_live.version(mode) and result['completed']
def db(p):
 with sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True) as d:return dict(d.execute('select id,result from predictions'))
probe=db(path/DB);actual=db(W/RO/DB)
errors=[]
for key,data in probe.items():
 for p,q in zip(json.loads(data),json.loads(actual[key])):
  if p['semantic_code']!=q['semantic_code']:errors.append((p['semantic_code'],q['semantic_code']))
print('sample',len(subset),'diff',len(errors),errors[:6])
if mode=='lite':assert not errors
