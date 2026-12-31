import hashlib, io, json, os, sqlite3, threading, time, zlib, shutil
from pathlib import Path
from contextlib import closing
ROOT=Path('/data/avsynth/state/frame-speed-v1')
ROOT.mkdir(mode=0o700,exist_ok=True)
build_lock=threading.RLock()
locks=[threading.Lock() for _ in range(32)]
def token(d,label,order):
    parts=[d.name,label,order,'1']
    for name in ('rows.json','fine35-2.sqlite3','tsr-human.sqlite3','face-review.json'):
        for suffix in (('','-wal') if name.endswith('sqlite3') else ('',)):
            try:
                st=(d/(name+suffix)).stat()
                parts.append((st.st_ino,st.st_size,st.st_mtime_ns))
            except FileNotFoundError: parts.append(None)
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()

def trim():
    files=sorted(ROOT.glob('*.view'),key=lambda p:p.stat().st_mtime,reverse=True)
    total=0
    for f in files:
        total+=f.stat().st_size
        if total>6*1024**3:f.unlink()

def page(screen,d,page,label,order,state,prepare):
    key=token(d,label,order)
    path=ROOT/(key+'.view')
    n=max(1,int(page))
    if not path.exists():
        with build_lock:
            if not path.exists():
                if shutil.disk_usage(ROOT).free<10*1024**3: return None
                tmp=ROOT/'building.tmp'
                if tmp.exists():tmp.unlink()
                snapshot=dict(state)
                items=prepare(screen,d,label,order,snapshot)
                if snapshot.get('pending_clocks'):return None
                meta={k:snapshot[k] for k in ('label_counts','filtered','filter_label','sort','pending_clocks','faces','fine35') if k in snapshot}
                with closing(sqlite3.connect(str(tmp))) as db:
                    db.executescript('pragma journal_mode=off;create table pages(n integer primary key,data blob);create table meta(value text);')
                    db.execute('insert into meta values(?)',(json.dumps(meta),))
                    for i in range(0,len(items),15):
                        packet=[items[i-1]['sha256'] if i else None,items[i:i+15],[x['sha256'] for x in items[i+15:i+45]]]
                        db.execute('insert into pages values(?,?)',(1+i//15,zlib.compress(json.dumps(packet,ensure_ascii=False).encode(),1)))
                    db.commit()
                if key!=token(d,label,order):return None
                tmp.replace(path)
                trim()
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        meta=json.loads(db.execute('select value from meta').fetchone()[0])
        row=db.execute('select data from pages where n=?',(n,)).fetchone()
    if time.time()-path.stat().st_mtime>120:os.utime(path,None)
    prev,batch,nxt=json.loads(zlib.decompress(row[0])) if row else (None,[],[])
    if not row and (n-1)*15==meta['filtered'] and n>1:return None
    if key!=token(d,label,order):return None
    state.update(meta,previous_image=prev,next_images=nxt)
    return batch

def locate(d,key,rows=None,original=None):
    src=d/'rows.json'
    stat=src.stat()
    if original is not None and (original.st_ino,original.st_mtime_ns)!=(stat.st_ino,stat.st_mtime_ns):return None
    stamp=str((stat.st_ino,stat.st_mtime_ns,stat.st_size))
    file=ROOT/(d.name+'.paths.view')
    def lookup():
        if not file.is_file():return None
        with closing(sqlite3.connect(file.as_uri()+'?immutable=1&mode=ro',uri=True)) as db:
            if db.execute('select stamp from meta').fetchone()[0]!=stamp:return None
            return db.execute('select path from sources where sha=?',(key,)).fetchone() or (None,)
    result=lookup()
    if not result:
        with build_lock:
            result=lookup()
            if not result:
                if shutil.disk_usage(ROOT).free<10*1024**3:return None
                tmp=ROOT/'paths.tmp'
                if tmp.exists():tmp.unlink()
                with closing(sqlite3.connect(str(tmp))) as db:
                    db.executescript('pragma journal_mode=off;create table sources(sha text primary key,path text) without rowid;create table meta(stamp text);')
                    db.execute('insert into meta values(?)',(stamp,))
                    db.executemany('insert or ignore into sources values(?,?)',((r['sha256'],r['path']) for r in (rows if rows is not None else json.loads(src.read_bytes()))))
                    db.commit()
                after=src.stat()
                if (after.st_ino,after.st_mtime_ns)!=(stat.st_ino,stat.st_mtime_ns):return None
                tmp.replace(file)
                trim()
                result=lookup()
    return result[0] if result else None

def thumb(screen,q):
    d=screen.job(q['id'][0])
    key=q['image'][0]
    if len(key)!=64:return None
    with locks[hash(key)%len(locks)]:
        path=locate(d,key)
        if not path:return None
        with closing(sqlite3.connect(str(ROOT/'thumbs.sqlite'),timeout=3)) as db:
            db.execute('create table if not exists thumbs(sha text primary key,at integer,body blob)')
            db.execute('create index if not exists recent on thumbs(at)')
            now=int(time.time())
            row=db.execute('select body,at from thumbs where sha=?',(key,)).fetchone()
            if row:
                if now-row[1]>600:
                    db.execute('update thumbs set at=? where sha=?',(now,key))
                    db.commit()
                return row[0]
            raw,im,_=screen.read_image(path)
            if screen.sha(raw)!=key:return None
            im.thumbnail((480,320))
            out=io.BytesIO()
            im.save(out,format='JPEG',quality=88)
            data=out.getvalue()
            if shutil.disk_usage(ROOT).free>10*1024**3:
                db.execute('insert or replace into thumbs values(?,?,?)',(key,now,data))
                if db.execute('pragma page_count').fetchone()[0]-db.execute('pragma freelist_count').fetchone()[0]>1048576:
                    db.execute('delete from thumbs where rowid in (select rowid from thumbs order by at limit 1500)')
                db.commit()
            return data

def serve(handler,screen,q):
    try:data=thumb(screen,q)
    except Exception:return False
    if not data:return False
    handler.send_response(200)
    handler.send_header('Content-Type','image/jpeg')
    handler.send_header('Content-Length',str(len(data)))
    handler.send_header('Cache-Control','private, max-age=86400')
    handler.end_headers()
    handler.wfile.write(data)
    return True
