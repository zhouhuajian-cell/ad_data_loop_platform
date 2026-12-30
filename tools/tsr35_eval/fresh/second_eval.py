from fewshot import recommend
from weakcheck import *
from validate_panel import get_scores,ev,valid
import os
def score_r2():
 os.chdir('r2')
 base=get_scores()
 model=dict(np.load('../expert3.npz'))
 out={}
 for num in range(0,128,12):
  items=load('sem/'+str(num)+'.json')
  x=np.load('sem/'+str(num)+'.npz')['features']
  for (sha,j),label in zip(items,recommend(x,model)):
   if label:
    b=load('det/'+sha+'.json')[j]['box']
    out[sha,tuple(b)]=label
 for sha,rows in base.items():
  for rec in rows:
   label=out.get((sha,tuple(rec[0])))
   if label and rec[2]=='Other':rec[3]=label;rec[4]='expert3'
 scores,audit=ev(load('test.json'),base)
 Path('full.json').write_text(json.dumps(scores))
 Path('full.local').write_text(json.dumps(audit))
 for k,d in scores.items():
  print(k,d['all']['all']['BUSINESS'],d['all']['small']['BUSINESS'])
  print([list(d['all']['all'][w].values()) for w in WEAK])
score_r2()
