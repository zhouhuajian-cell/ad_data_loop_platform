from shared import *
import csv,collections
def report(details=False):
 out=[];fp16=0;size=0;formats=set()
 for c in countries():
  with contextlib.closing(connect(c)) as db:
   import visual_sq8 as sq
   codec=sq.get(db);formats.add(sq.FMT if codec else 'fp16-v1')
   if codec:fp16+=db.execute('select count(*) from fp16').fetchone()[0]
   size+=db.execute('pragma page_count').fetchone()[0]*db.execute('pragma page_size').fetchone()[0]
   n=db.execute("select count(*) from frames").fetchone()[0]
   remaining=db.execute("select count(*) from frames where vector is null").fetchone()[0]
   errors=db.execute("select count(*) from frames where vector is null and retry>0").fetchone()[0]
   sources=db.execute("select count(distinct job) from origins").fetchone()[0]
   out.append([c,sources,n,n-remaining,remaining,errors,round(100*(n-remaining)/n,2) if n else None])
 return (out,fp16,size,formats) if details else out
def run():
 guard()
 out,fp16,size,formats=report(True)
 cols=['国家','已登记来源任务','已登记帧','已向量化','待向量化含重试','待重试','向量覆盖率%']
 path=ROOT/'status.csv'
 tmp=path.with_suffix('.csv.'+str(os.getpid()))
 with tmp.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(cols);w.writerows(out)
 os.replace(tmp,path)
 s=dict(date=time.strftime('%F %T'),model=VER,storage=sorted(formats),fp16_kept=fp16,db_bytes=size,countries=len(out),frames=sum(r[2] for r in out),vectors=sum(r[3] for r in out),errors=sum(r[5] for r in out),freeGiB=round(shutil.disk_usage(ROOT).free/2**30,2))
 temp=ROOT/('index-status.'+str(os.getpid()))
 temp.write_text(json.dumps(s));temp.replace(ROOT/'index-status.json')
 print(json.dumps(s),flush=True)
 return s
if __name__=='__main__':run()
