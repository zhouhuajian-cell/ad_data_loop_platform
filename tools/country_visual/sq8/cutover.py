from migrate import *
import ctypes,fcntl
def check_idle():
    prefixes=(str(SRC)+'/',str(DST)+'/')
    for f in Path('/proc').glob('[0-9]*/fd/*'):
        try:path=os.readlink(f)
        except OSError:continue
        if path.startswith(prefixes):raise RuntimeError('database client still active')
def exchange():
    check_idle()
    result=ctypes.CDLL(None,use_errno=True).renameat2(-100,os.fsencode(SRC),-100,os.fsencode(DST),2)
    if result:raise OSError(ctypes.get_errno(),'exchange')
    for p in (ROOT,D):
        fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
def fmt(p):
    with contextlib.closing(sqlite3.connect((p/'AT.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        return sq.get(db) is not None
def start(action):
    check()
    assert action in ('upgrade','revert')
    locks=[]
    for name in ['encode','follow']:
        f=(ROOT/(name+'.lock')).open('a')
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        locks.append(f)
    if action=='upgrade':
        assert not fmt(SRC) and fmt(DST)
        report=json.loads((D/'reports/precheck.json').read_text())
        assert report['mean']>=98 and min(report['hits'])>=95 and report['totals'][2]>=694
        migrate(True)
        # SQLite compares metadata without rewriting or modifying the previous generation.
        for p in sorted(DST.glob('??.sqlite')):
            with contextlib.closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)) as db:
                db.execute('attach database ? as prev',((SRC/p.name).as_uri()+'?mode=ro',))
                for table,cols in [('frames','id,path,segment,pos,road,stamp,sha,vector is null,attempts,retry,error'),('origins','job,frame'),('offsets','job,offset')]:
                    if table=='frames':
                        assert db.execute('select count(*) from frames').fetchone()==db.execute('select count(*) from prev.frames').fetchone()
                        assert not db.execute("""select 1 from frames f left join prev.frames p on f.id=p.id
                        where p.id is null or (f.path,f.segment,f.pos,f.road,f.stamp,f.sha,f.vector is null,f.attempts,f.retry,f.error)
                        is not (p.path,p.segment,p.pos,p.road,p.stamp,p.sha,p.vector is null,p.attempts,p.retry,p.error) limit 1""").fetchone()
                    else:
                        assert not db.execute(f'select {cols} from {table} except select {cols} from prev.{table} limit 1').fetchone()
    else:
        assert fmt(SRC) and not fmt(DST)
    for trial in range(8):
        try:check_idle();break
        except RuntimeError:time.sleep(.25)
    exchange()
    if fmt(SRC)!=(action=='upgrade'):
        exchange();raise RuntimeError('postcondition')
    receipt=dict(action=action,time=time.strftime('%F %T'),active='sq8' if fmt(SRC) else 'fp16',
                 active_bytes=sum(p.stat().st_size for p in SRC.glob('??.sqlite')),
                 backup_bytes=sum(p.stat().st_size for p in DST.glob('??.sqlite')))
    (D/'reports'/(action+'.json')).write_text(json.dumps(receipt))
    print(receipt)
if __name__=='__main__':start(sys.argv[1])
