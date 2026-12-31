create schema if not exists inventory;
set search_path=inventory;
create table if not exists frames(id text primary key,cc text,vehicle text,day text,row_id bigint,sha text,stamp text,segment text,pos bigint,road text,ready int,error int,keep int,version text);
create index if not exists country_day on frames(cc,day);
create index if not exists by_content on frames(sha);
create table if not exists jobs(job text primary key,kind text,name text,state text,scanned bigint,hits bigint,version text);
create table if not exists versions(family text,version text,manifest text,report text,detail jsonb,primary key(family,version));
create table if not exists links(family text,ref text,id text,sha text,primary key(family,ref,id,sha));
create table if not exists coverage(cc text,vehicle text,day text,primary key(cc,vehicle,day));
create table if not exists files(business text,path text,bytes bigint,modified bigint,digest text,primary key(business,path));
create table if not exists usage_log(at timestamptz default now(),business text,bytes bigint);
create or replace view daily as select distinct on (business,at::date) business,at::date as day,bytes from usage_log order by business,at::date,at desc;
create or replace view lifecycle as select *,case when digest<>'' and count(*) over(partition by digest)>1 then '重复内容待核对' when path ~ '[.](partial|tmp)$' and to_timestamp(modified)<now()-interval '7 days' then '临时文件超期' when path like 'versions/%' then '历史版本保留' else '归档候选' end as action from files;

create table if not exists feedback(source text,country text,category text,kind text,n bigint);
create or replace view country_summary as
with a as (select cc,vehicle,day,count(*) n,sum(ready) available,sum(keep) kept,sum(error) errors,count(*) filter(where version='not-indexed') external_only from frames group by cc,vehicle,day)
select cc,vehicle,day,coalesce(n,0) n,coalesce(available,0) ready,coalesce(kept,0) kept,coalesce(errors,0) errors,coalesce(external_only,0) external_only from a full join coverage using(cc,vehicle,day);
create or replace view reconciled as select family,ref,l.id,cc,case when f.id is null then 'missing' when l.sha='' then 'reference_only' when f.sha<>l.sha then 'drift' when f.version='not-indexed' then 'not_indexed' else 'matched' end as status from links l left join frames f on l.id=f.id;
