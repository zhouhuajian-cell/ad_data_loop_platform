"""Read-only feedback inputs, append-only event history and replaceable review queue."""
from evaluate import key,read,digest,INDEX,CATS
from pathlib import Path
import sqlite3,contextlib,json,os,re,time,collections,csv
PLATFORM=Path('/data/avsynth/state/frame_screen')
ALIASES={'行人':'pedestrian','person':'pedestrian','骑行人':'rider','骑行者':'rider','骑车人':'rider','摩托车':'motorcycle','小车':'car','汽车':'car','轿车':'car','卡车':'truck','货车':'truck',**{k:k for k in CATS}}
def init(db):
    db.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS events(id text primary key,source text,logical text,version text,country text,category text,kind text,sha text,payload text,created integer);
    CREATE TABLE IF NOT EXISTS head(source text,logical text,id text,primary key(source,logical));
    CREATE TABLE IF NOT EXISTS cursors(source text primary key,rev integer);
    CREATE VIEW IF NOT EXISTS current_feedback AS SELECT e.* FROM events e JOIN head h ON e.id=h.id WHERE e.kind!='withdrawn';
    """)
def record(db,source,logical,version,event):
    if event['category'] not in CATS or not re.fullmatch('[A-Z]{2}',event['country']):raise ValueError('invalid taxonomy')
    if not re.fullmatch('[0-9a-f]{64}',event['sha']):raise ValueError('invalid sha')
    payload=json.dumps(dict(event,training_eligible=False),sort_keys=True,allow_nan=False)
    uid=key([source,logical,version,payload])
    db.execute('insert or ignore into events values(?,?,?,?,?,?,?,?,?,?)',(uid,source,logical,str(version),event['country'],event['category'],event['kind'],event['sha'],payload,int(time.time())))
    db.execute('insert or replace into head values(?,?,?)',(source,logical,uid))
def snapshot(db,folder):
    for filename,sig in read(folder/'checksums.json').items():
        if Path(filename).name!=filename or digest(folder/filename)!=sig:raise ValueError('snapshot changed')
    if key(read(folder/'manifest.json'))[:16]!=folder.name:raise ValueError('version mismatch')
    selected=read(folder/'choice.json')['selected']
    for ident,e in read(folder/'errors.local'):
        if key(e)!=ident or e['run']!=folder.name:raise ValueError('feedback drift')
        if e['arm']==selected:record(db,'audit',ident,folder.name,e)
def delta(db,kind,source):
    rev=(db.execute('select rev from cursors where source=?',(kind,)).fetchone() or (0,))[0]
    if kind=='tags':
        sql="""select t.id,e.job,e.slot,e.label,t.decision,f.sha,f.path,e.hit,e.model from tag_reviews t
        join tag_evidence e on t.evidence=e.id join frames f on f.id=e.frame where t.id>? order by t.id"""
    else:
        sql="select revision,job,-1,label,answer,sha,path,'{}','frame-review' from decisions where revision>? order by revision"
    for r,job,slot,label,answer,sha,path,hit,model in source.execute(sql,(rev,)):
        rev=r;c=ALIASES.get(label.strip())
        if not c or not path.startswith('/mnt/logs_new/') or '..' in Path(path).parts:continue
        codes=[x for x in Path(path).parts if re.fullmatch('[A-Z]{2}',x)]
        if not codes:continue
        op={'no':'suspected_fp','yes':'positive' if kind=='manual' or slot>=0 else 'check_missing','':'withdrawn'}.get(answer)
        if not op:continue
        logical=key([job,sha,path,slot,label])
        record(db,kind,logical,r,dict(country=codes[-1],category=c,sha=sha,job=job,slot=slot,
                kind=op,path=path,detector=model,box=json.loads(hit).get('box'),state='pending_review'))
    db.execute('insert or replace into cursors values(?,?)',(kind,rev))
def refresh(db,root=PLATFORM,versions=Path('versions')):
    init(db)
    for f in sorted(versions.glob('*/checksums.json')):
        with db:snapshot(db,f.parent)
    for kind,f in [('tags','frame-tags.sqlite3'),('manual','learning.sqlite3')]:
        p=root/f
        if not p.exists():continue
        with contextlib.closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=.15)) as src,db:
            src.execute('pragma query_only=on')
            delta(db,kind,src)
    return list(db.execute('select country,category,kind,count(*) from current_feedback group by 1,2,3 order by 1,2,3'))
if __name__=='__main__':
    with contextlib.closing(sqlite3.connect('feedback.sqlite')) as db:
        print(refresh(db))
