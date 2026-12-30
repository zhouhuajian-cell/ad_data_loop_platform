"""Build indexed read models in the inactive database only."""
from clip_mirror_build import *

def main():
    for _ in range(600):
        if "raw complete" in Path("build.log").read_text():break
        time.sleep(2)
    else:raise RuntimeError("build unfinished")
    with psycopg.connect(DSN+DB,autocommit=True) as p:
        assert not p.execute("select * from mirror_meta").fetchall()
        assert dict(p.execute("select relation,n from build_progress"))=={
            name:snapshot_db.execute('SELECT count(*) FROM '+mirror.ident(name)).fetchone()[0]
            for name in json.loads(Path("source.json").read_text())["tables"]}
        p.execute("SET max_parallel_workers_per_gather=1")
        p.execute("SET max_parallel_maintenance_workers=1")
        p.execute("SET work_mem='96MB'")
        p.execute("SET maintenance_work_mem='192MB'")
        p.execute("SET lock_timeout='30s'")
        for script,relation in [("clip_pg_business_projection.sql","business_clip"),
                                ("clip_pg_accepted.sql","business_context"),
                                ("clip_pg_business_counts.sql","business_label_counts")]:
            if p.execute("select to_regclass(%s)",(relation,)).fetchone()[0]:continue
            log("begin",script)
            p.execute(Path(script).read_text(),prepare=False)
            log("done",script)
        for name in ("business_label_counts","business_coverage_counts","business_facet_members"):
            p.execute("ANALYZE "+name)
        log("projections ready",p.execute("select scope,count(*) from business_facet group by scope").fetchall())

if __name__=="__main__":
    snapshot_db=snapshot()
    main()
