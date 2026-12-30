from pathlib import Path
import json, sqlite3, time, psycopg
import clip_pg_shadow as mirror
BASE=Path("/data/avsynth/state/clip_flow_shadow")
DSN="host="+str(BASE)+"/socket port=55439 user=postgres dbname="
DB="clip_20261230"
def log(*args):
    print(time.strftime("%T"),*args,flush=True)
def snapshot():
    return sqlite3.connect("file:snapshot.db?mode=ro&immutable=1",uri=True)
def marking(s):
    low,high,n=s.execute("SELECT min(seq),max(seq),count(*) FROM _mirror_outbox").fetchone()
    assert high==s.execute("SELECT seq FROM sqlite_sequence WHERE name='_mirror_outbox'").fetchone()[0]
    assert n==high-low+1
    return low,high,n
def rows(s,name,keys):
    columns='rowid AS _mirror_rowid,*' if keys==['rowid'] else '*'
    cur=s.execute('SELECT '+columns+' FROM '+mirror.ident(name))
    fields=[d[0] for d in cur.description]
    for row in cur:
        payload=dict(zip(fields,row))
        key=[payload.pop('_mirror_rowid')] if keys==['rowid'] else [payload[k] for k in keys]
        yield name,mirror.json_text(key),mirror.json_text(payload)

def build():
    assert Path("source.json").exists() and "snapshot complete" in Path("snapshot.log").read_text()
    identity=Path("source.json").read_text()
    info=json.loads(identity)
    s=snapshot()
    assert mirror.source_tables(s)==info["tables"]
    first,high,n=marking(s)
    log("cut",first,high,n)
    with psycopg.connect(DSN+"postgres",autocommit=True) as admin:
        assert int(admin.execute("SELECT value FROM mirror_meta WHERE key='last_seq'").fetchone()[0])==first-1
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname=%s",(DB,)).fetchone():
            admin.execute("CREATE DATABASE "+DB+" TEMPLATE template0")
    with psycopg.connect(DSN+DB) as pg:
        mirror.initialize_target(pg)
        pg.execute("SET work_mem='48MB'")
        pg.execute("SET max_parallel_workers_per_gather=1")
        pg.execute("CREATE TABLE IF NOT EXISTS build_progress(source_identity text,cut bigint,relation text PRIMARY KEY,n bigint)")
        for table,keys in info['tables'].items():
            done=pg.execute("SELECT source_identity,cut FROM build_progress WHERE relation=%s",(table,)).fetchone()
            if done:
                assert done==(identity,high)
                continue
            count=0
            with pg.cursor().copy("COPY mirror_rows(table_name,row_key,payload) FROM STDIN") as copy:
                for line in rows(s,table,keys):
                    copy.write_row(line)
                    count+=1
                    if count%100000==0:log(table,count)
            pg.execute("INSERT INTO build_progress VALUES(%s,%s,%s,%s)",(identity,high,table,count))
            pg.commit()
            log("loaded",table,count)
        pg.execute("ANALYZE mirror_rows")
        pg.commit()
        log("raw complete")
if __name__=="__main__":
    build()
