from geometry import *
from validate_panel import read_raw, valid
from core35 import *
from rc11_metrics import rank,match

def pairs(g,det):
    ordered,_=rank(dict(front=[x[0] for x in g['gt']],ignore=g['ignore']),[dict(box=b,score=float(q)) for b,q in det])
    for (_,b,_),j in zip(ordered,match(ordered,.5)):
        if j is not None:
            t=g['gt'][j]
            yield b,t[0],t[1]
def learn(split):
    data=load(ROOT/'locked'/(split+'.json'))
    index0={z['sha']:z for z in index(split)}
    return [(b,t) for row in data for b,t,c in pairs(row,index0[row['sha']]['M'])]
def compare(group,beta):
    for k,fn in [('raw',lambda x:x),('adjusted',lambda x:adjust(x,beta,10000,10000))]:
        a=np.array([metrics(fn(b),t) for b,t in group])
        print(k,len(a),np.round(np.mean(a,axis=0),4),round(float(np.mean(a[:,0]>=.85)),3))
if __name__=='__main__':
 train=learn('transfer')
 beta=fit(train)
 print('fit',len(train))
 Path('geometry.json').write_text(json.dumps(beta.tolist()))
 for s in ['cal','hold','auxiliary']:
    print(s);compare(learn(s),beta)
 test=[]
 for row in read_raw():
    boxes=load('det/'+row['sha']+'.json')
    for b,t,cls in pairs(valid(row),[(z['box'],z['q']) for z in boxes if z['q']>=(.85 if row['country']=='DE' else .89)]):
        test.append([row['sha'],row['country'],b,t,cls])
 Path('geo.local').write_text(json.dumps(test))
 for name,cond in [('all',lambda c,t:True),('ID',lambda c,t:c=='ID'),('small',lambda c,t:short_side(t)<24),('large',lambda c,t:short_side(t)>=24)]:
    print(name);compare([(b,t) for _,cc,b,t,_ in test if cond(cc,t)],beta)
