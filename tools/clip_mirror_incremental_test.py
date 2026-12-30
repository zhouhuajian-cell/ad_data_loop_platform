"""Exercise the real capture and replay logic using only in-memory and session-local tables."""
from clip_mirror_build import *
import clip_pg_shadow as sync
from psycopg.pq import TransactionStatus
s=sqlite3.connect(":memory:")
s.execute("create table weak_facet(id text, project text, dim text, val text, src text, primary key(id,dim,val)) without rowid")
tables=sync.source_tables(s)
sync.install_capture(s,tables)
with psycopg.connect(DSN+"postgres") as pg:
    pg.execute("create temporary table mirror_rows(table_name text,row_key text,payload jsonb,primary key(table_name,row_key))")
    pg.execute("create temporary table mirror_meta(key text primary key,value text)")
    pg.execute("set search_path=pg_temp")
    pg.execute("insert into mirror_meta values('bootstrap','complete')")
    pg.commit()
    sync.bootstrap(s,pg,tables)
    assert pg.info.transaction_status==TransactionStatus.IDLE
    def check(n,expected):
        s.commit()
        assert sync.replay(s,pg,tables)==n
        assert s.execute("select count(*) from _mirror_outbox").fetchone()==(0,)
        assert pg.execute("select payload->>'val',payload->>'src' from mirror_rows").fetchall()==expected
        assert int(pg.execute("select value from mirror_meta where key='last_seq'").fetchone()[0])==s.execute("select seq from sqlite_sequence where name='_mirror_outbox'").fetchone()[0]
        pg.commit()
    s.execute("insert into weak_facet values('one','p','time','a','s')")
    check(1,[("a","s")])
    s.execute("update weak_facet set src='v2'")
    check(2,[("a","v2")])
    s.execute("update weak_facet set val='b'")
    check(2,[("b","v2")])
    s.execute("delete from weak_facet")
    check(1,[])
    log("PASS insert, repeated-key update, changed-key update, delete, sequence and idle transaction")
