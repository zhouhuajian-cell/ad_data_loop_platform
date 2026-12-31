from catalog import *
def build():
 def query(s):
  return json.loads(pg("set search_path=inventory;select coalesce(json_agg(t),'[]') from ("+s+") t;"))
 obj={}
 for k,s in {
 'days':"select * from country_summary where vehicle<>'' or cc not in (select cc from country_summary where vehicle<>'') order by cc,vehicle,day",
 'links':"select family,status,count(*) as n from reconciled group by family,status order by family,status",
 'samples':"select l.id,left(f.sha,16) as content,cc,day,vehicle,string_agg(distinct family,', ' order by family) as roles from links l join frames f using(id) where f.sha=l.sha group by l.id,cc,day,vehicle,f.sha having count(distinct family)>=2 order by count(distinct family) desc,l.id limit 30",
 'jobs':"select * from jobs order by state,name",
 'versions':"select family,version,manifest,report,coalesce(detail->>'parent',detail->>'previous',detail->>'binding',detail->>'weight',detail->>'sha256','') as depends from versions order by family",
 'feedback':"select * from feedback order by country,category",
 'files':"select business,path,bytes,action from lifecycle order by bytes desc limit 50",
 'sizes':"""select business,bytes,case when d=day-1 then bytes-prior end as growth from
 (select *,lag(bytes) over(partition by business order by day) prior,lag(day) over(partition by business order by day) d from daily) q
 where day=(select max(day) from daily) order by bytes desc""",
 'history':"select day,bytes from daily where business='free' order by day desc limit 8",
 'timestamp':"select to_char(max(at),'YYYY-MM-DD HH24:MI:SS TZ') as t from usage_log",
 'duplicates':"select count(*) as groups,sum(n-1) as extra from (select sha,count(*) n from frames where sha<>'' group by sha having count(*)>1) a"
 }.items():obj[k]=query(s)
 raw=json.dumps(obj,ensure_ascii=False).replace('<','\\u003c')
 page=(BASE/'template.html').read_text().replace('__CATALOG__',raw)
 file=D/'overview.tmp';file.write_text(page);file.replace(D/'overview.html')
 print(obj['timestamp'],len(obj['jobs']),len(obj['samples']),obj['duplicates'])
if __name__=='__main__':build()