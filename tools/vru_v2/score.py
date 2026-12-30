from common import *
import csv,io
def main():
 v=Path('versions')/read(Path('candidate.json'))['version']
 outcomes=read(v/'outcomes.json')
 blind=read(P/'blind.json');hand=read(P/'toplabels.json')
 assert len(blind)==len(hand)==71 and len(set(blind))==71
 top=read(v/'top.local');labels=dict(zip(blind,hand));assert len(top)==120
 def write(name,rows):
  buf=io.StringIO();csv.writer(buf).writerows(rows);raw=buf.getvalue().encode('utf-8-sig')
  f=v/name
  if not f.exists():
   with f.open('xb') as s:s.write(raw)
  assert f.read_bytes()==raw
 fields=['part','category','variant','n','positives','tp','fp','fn','precision','recall','f1','ap','budget','hits','recall_at_budget']
 write('test.csv',[fields]+[[r[k] for k in fields] for r in outcomes])
 result=[['date','class','ranker','k','positive','unclear','hit_rate']]
 for a in ['v1','v1-review','v2-index','v2-review']:
  for day in ['test03','test05','both']:
   for j,cat in enumerate(classes):
    sub=[r for r in top if r['variant']==a and r['cls']==j and day in (r['day'],'both')]
    pos=sum('prm'[j] in labels[r['h']].partition('?')[0] for r in sub)
    amb=sum('prm'[j] in labels[r['h']].partition('?')[2] for r in sub)
    assert len(sub)==(10 if day=='both' else 5)
    result.append([day,cat,a,len(sub),pos,amb,pos/len(sub)])
  print(a,[(r[4],r[5]) for r in result[-3:]])
 write('ranking.csv',result)
 for a in ['v1','v2-index','v2-review']:
  for c in ['all']+classes:
   sub=[r for r in outcomes if r['variant']==a and c in ('all',r['category'])]
   t,f,n,h,b=[sum(r[k] for r in sub) for k in ('tp','fp','fn','hits','budget')]
   print(a,c,t,f,n,h,b,round(t/(t+f),3),round(t/(t+n),3))
 manifest={str(f):hashfile(f) for f in [Path(x) for x in ['score.py','evaluate2.py','train2.py','screen.py','common.py','freeze.py','plan.json','private/picks.json','private/blind.json','private/toplabels.json','private/vru-labels.json','private/snapshot.json']]+[v/n for n in ['ranking.csv','test.csv','model.json','model.npy','outcomes.json','top.local','discrepancies.local']]}
 dump(v/'checksums.json',manifest)
if __name__=='__main__':main()
