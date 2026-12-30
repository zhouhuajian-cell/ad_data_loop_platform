"""Compare every row key and field in the isolated shadow against the pinned SQLite snapshot."""
from clip_mirror_build import *
import hashlib


def fingerprint(payload):
    data=json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(',',':'),
                    allow_nan=False,default=mirror.json_default)
    return hashlib.sha256(data.encode()).digest()


def main():
    s=snapshot()
    results={}
    identity=Path("source.json").read_text()
    with psycopg.connect(DSN+DB,autocommit=True) as pg:
        pg.execute("SET default_transaction_read_only=on")
        pg.execute("SET max_parallel_workers_per_gather=0")
        for name,keys in json.loads(identity)["tables"].items():
            expected={}
            cur=s.execute("SELECT "+("rowid AS _mirror_rowid,*" if keys==["rowid"] else "*")+" FROM "+mirror.ident(name))
            fields=[c[0] for c in cur.description]
            for record in cur:
                payload=dict(zip(fields,record))
                key=mirror.json_text([payload.pop("_mirror_rowid")] if keys==["rowid"] else [payload[k] for k in keys])
                if key in expected:raise ValueError("duplicate "+name)
                expected[key]=fingerprint(payload)
            count=len(expected)
            for _ in range(600):
                n=pg.execute("SELECT n FROM build_progress WHERE relation=%s AND source_identity=%s",(name,identity)).fetchone()
                if n:break
                time.sleep(2)
            assert n==(count,), (name,n,count)
            with pg.transaction():
                with pg.cursor(name="check_rows") as cursor:
                    cursor.itersize=64 if name.startswith("evidence") else 2000
                    cursor.execute("SELECT row_key,payload::text FROM mirror_rows WHERE table_name=%s",(name,))
                    for key,raw in cursor:
                        if expected.pop(key,None)!=fingerprint(json.loads(raw)):
                            raise ValueError("key or payload mismatch "+name+" "+hashlib.sha256(key.encode()).hexdigest())
            assert not expected,name
            results[name]=count
            log("matched",name,count)
        assert dict(pg.execute("select table_name,count(*) from mirror_rows group by 1"))=={k:v for k,v in results.items() if v}
    Path("verified.json").write_text(json.dumps(results,indent=2))
    log("payload verification complete",len(results),sum(results.values()))


if __name__=="__main__":
    main()
