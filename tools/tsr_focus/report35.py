from taxonomy import *
from classify35 import Head
import csv,collections
model=Head('.')
pool=np.load('pool35.npz');X=pool['X'];keys=pool['keys'];old=pool['old'];folders=pool['folder']
db=json.load(open('dataset35.local'));inv=json.load(open('inventory.local'))
aliases=['其他标牌','最大限速','解除限速','快速路起点','快速路终点','区域限速','解除区域限速','高速公路起点','高速公路终点','禁止超车','解除禁止超车','禁止驶入','禁止通行','禁止左转','禁止右转','禁止直行','禁止掉头','居住区起点','居住区终点','注意人行道','注意儿童','注意施工','步行区起点','步行区终点','自行车道起点','自行车道终点','管制区起点','管制区终点','城市起点','城市终点','停车让行','所有限制解除','注意左转','注意右转','注意连续急转','注意落石','非交通牌']
lookup={v:i for i,v in enumerate(codes)}
out=model.infer(X,old,files=['crop/'+s+'.png' for s in keys])
standalone=model.infer(X)
pred=np.array([r['code'] for r in out])
direct=np.array([r['code'] for r in standalone])
fold=np.array([db['hold'].get(k,-1) for k in keys]);valid=fold>=0
counts=collections.Counter(db['train'].values());fc=collections.Counter(Path(p).parts[0] for p in inv)
def stat(y,c):
 return [int(np.sum((y==c)&(fold==lookup[c]))),int(np.sum((y==c)&valid&(fold!=lookup[c])))]
print('frames',len(inv),'unique',len(set(inv.values())),'crops',len(keys),'reviewed',len(db['checked']),'hold',sum(valid),'trained',len(db['train']))
print('hold hits',[(y[valid]==np.array(codes)[fold[valid]]).sum() for y in (old,pred,direct)])
print('mappings',[(i,counts[i]) for i in range(35) if not counts[i]])
with open('taxonomy.csv','w',encoding='utf-8-sig') as f:
 w=csv.writer(f)
 w.writerow(['兼容编码','语义编码','中文含义','历史目录名','目录图片数','本轮目录入训框','复核留出框','原命中','融合命中','融合误报','独立头命中','候选结果数'])
 for i,c in enumerate(codes):
  w.writerow([c if i<35 else 'Other',c,aliases[i],names[i],fc[names[i]],counts[i],int(sum(fold==i)),stat(old,c)[0],*stat(pred,c),stat(direct,c)[0],sum(v['semantic']==c for v in out)])
with open('classified.local','w') as f:
 for k,v in zip(keys,out):
  frame,z=k.rsplit('_',1)
  v.update(frame=frame,candidate=int(z),name=aliases[lookup[v['semantic']]])
  f.write(json.dumps(v,ensure_ascii=False)+'\n')
print('extra attributes',collections.Counter(v['semantic'] for v in out if v['semantic']!=v['code']))
print('screenshots',model.infer(np.stack([np.load('scores/user_'+q+'.npz')['x'] for q in ('ad','rock','cona')])))
print('changed',sum(old!=pred),'review',sum(v['review'] for v in out))
print('left-right',[(j,int(sum(fold==j)),stat(old,codes[j]),stat(pred,codes[j]),stat(direct,codes[j])) for j in [13,14,22,23,24,25]])
print('weights',hashlib.sha256(Path('semantic35.npz').read_bytes()).hexdigest())
