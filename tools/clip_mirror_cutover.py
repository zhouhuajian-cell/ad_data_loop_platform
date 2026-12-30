"""Switch only after verified snapshot + projections. Keep the old database and captured journal.
A retry resumes at the first unacknowledged seq; never discard post-snapshot events.
"""
import fcntl
import hashlib
import subprocess
import os
import sys
from clip_mirror_build import *

OLD="clip_before_20261230"
info=Path("source.json").read_text()
meta=json.loads(info)
src=Path(meta["source"])
snap=snapshot()
low,cut,total=marking(snap)


def schema(s):
    assert s.execute("pragma schema_version").fetchone()[0]==meta["schema_version"]
    assert mirror.source_tables(s)==meta["tables"]
    ddl="SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY 1,2"
    assert s.execute(ddl).fetchall()==snap.execute(ddl).fetchall()
    check=sqlite3.connect(":memory:")
    for name in meta["tables"]:
        sql=s.execute("select sql from sqlite_master where name=? and type='table'",(name,)).fetchone()[0]
        check.execute(sql)
    mirror.install_capture(check,meta["tables"])
    def hooks(db):
        return {n:v for n,v in db.execute("select name,sql from sqlite_master where type='trigger'") if n.startswith("_mirror_")}
    assert len(hooks(s))==3*len(meta["tables"]) and hooks(s)==hooks(check)
    check.close()


def preflight(s):
    schema(s)
    assert str(src.resolve())==str(src) and src.stat().st_dev==Path.cwd().stat().st_dev
    assert s.execute("pragma journal_mode").fetchone()[0]=="wal"
    assert shutil.disk_usage(".").free>60*1024**3
    if not Path("queue-verified.json").exists():
        s.execute("ATTACH DATABASE ? AS ref",(Path("snapshot.db").resolve().as_uri()+"?mode=ro&immutable=1",))
        n=s.execute("""SELECT count(*) FROM ref._mirror_outbox a
              JOIN main._mirror_outbox b ON a.seq=b.seq
              WHERE a.table_name=b.table_name AND a.row_key=b.row_key""").fetchone()[0]
        s.execute("DETACH DATABASE ref")
        assert n==total
        Path("queue-verified.json").write_text(json.dumps([low,cut,n]))
    assert json.loads(Path("queue-verified.json").read_text())==[low,cut,total]
    log("source and captured sequence range verified",low,cut,total)


def prepare():
    counts=json.loads(Path("verified.json").read_bytes())
    groups=json.loads(Path("business.json").read_bytes())
    assert set(counts)==set(meta["tables"]) and "accepted_facet" in groups
    assert "incremental transitions PASS" in Path("audit.log").read_text()
    with psycopg.connect(DSN+DB) as target:
        assert dict(target.execute("select relation,n from build_progress where cut=%s and source_identity=%s",(cut,info)))==counts
        assert dict(target.execute("select scope,count(*) from business_facet group by scope"))=={k:v["facets"] for k,v in groups.items()}
        assert target.execute("show fsync").fetchone()[0]=="on"
        for k,v in [("source_identity",info),("last_seq",str(cut)),("bootstrap","complete")]:
            target.execute("insert into mirror_meta values(%s,%s) on conflict do nothing",(k,v))
            assert target.execute("select value from mirror_meta where key=%s",(k,)).fetchone()==(v,)


def switch():
    with psycopg.connect(DSN+"template1") as admin:
        admin.execute("set local lock_timeout='2s'")
        assert not admin.execute("select 1 from pg_stat_activity where datname in ('postgres',%s) and backend_type='client backend'",(DB,)).fetchone()
        admin.execute("ALTER DATABASE postgres RENAME TO "+OLD)
        admin.execute("ALTER DATABASE "+DB+" RENAME TO postgres")
    log("atomic name switch committed")


def acknowledge(s):
    with psycopg.connect(DSN+"postgres") as pg:
        assert dict(pg.execute("SELECT key,value FROM mirror_meta WHERE key IN ('bootstrap','source_identity','last_seq')"))==dict(bootstrap="complete",source_identity=info,last_seq=str(cut))
        assert pg.execute("select to_regclass('business_accepted_source')").fetchone()[0]
    schema(s)
    s.execute("pragma busy_timeout=20")
    s.execute("pragma wal_autocheckpoint=2000")
    cursor=s.execute("select min(seq) from _mirror_outbox").fetchone()[0]
    cursor=min(cut+1,cursor or cut+1)
    assert low<=cursor<=cut+1
    batch=3000
    tick=time.monotonic()
    peak=0
    while cursor<=cut:
        end=min(cursor+batch-1,cut)
        start=time.monotonic()
        try:
            s.execute("BEGIN IMMEDIATE")
            assert s.execute("pragma schema_version").fetchone()[0]==meta["schema_version"]
            n=s.execute("DELETE FROM _mirror_outbox WHERE seq BETWEEN ? AND ?",(cursor,end)).rowcount
            if n!=end-cursor+1:raise RuntimeError("journal gap")
            s.commit()
        except sqlite3.OperationalError as exc:
            s.rollback()
            if "locked" not in str(exc):raise
            time.sleep(.15)
            continue
        cursor=end+1
        duration=time.monotonic()-start
        peak=max(peak,duration)
        if duration>.030:batch=max(500,batch//2)
        elif duration<.006:batch=min(batch+100,4000)
        if time.monotonic()-tick>=6 or cursor>cut:
            log("confirmed",cursor-low,"remaining",cut+1-cursor,"max batch elapsed ms",round(peak*1000,2))
            tick=time.monotonic()
            peak=0
        time.sleep(max(.008,min(.075,duration*2)))
    assert s.execute("select seq from _mirror_outbox where seq<=? limit 1",(cut,)).fetchone() is None
    log("snapshot events accounted",total,"tail",s.execute("select count(*) from _mirror_outbox").fetchone()[0])


if __name__=="__main__":
    import shutil
    assert sys.flags.optimize==0 and Path.cwd().resolve()==Path(__file__).resolve().parent
    with open(str(src)+".mirror.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        s=sqlite3.connect(src.as_uri()+"?mode=rw",uri=True,timeout=3)
        preflight(s)
        if sys.argv[1]=="check":sys.exit(0)
        assert sys.argv[1]=="activate"
        with psycopg.connect(DSN+"template1") as pg:
            existing={r[0] for r in pg.execute("select datname from pg_database")}
        if DB in existing and OLD not in existing:
            prepare()
            subprocess.run(["systemctl","stop","clip-shadow-health"],check=True)
            try:switch()
            except BaseException:
                subprocess.run(["systemctl","start","clip-shadow-health"],check=True)
                raise
        else:assert DB not in existing and OLD in existing
        acknowledge(s)
        s.close()
    subprocess.run(["systemctl","start","clip-shadow-sync","clip-shadow-health"],check=True)
    log("incremental services started")
