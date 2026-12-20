"""Populate an isolated PostgreSQL benchmark, with transactional checkpoints."""
import os
import shutil
import time
import psycopg

ROOT='/data/avsynth/state/clip_scale_benchmark'
DSN='host='+ROOT+'/socket port=55438 user=postgres dbname=postgres'
BATCH=1000000
TARGET=1000000000
MIN_FREE=500*1024**3

with psycopg.connect(DSN) as connection:
    connection.execute("CREATE TABLE IF NOT EXISTS bench_progress(name text PRIMARY KEY, last_id bigint NOT NULL)")
    connection.execute("INSERT INTO bench_progress VALUES('billion',10000000) ON CONFLICT DO NOTHING")
    connection.commit()
    while True:
        free=shutil.disk_usage(ROOT).free
        if free<MIN_FREE:
            print('HALTED_LOW_SPACE',free,flush=True)
            break
        last=connection.execute("SELECT last_id FROM bench_progress WHERE name='billion' FOR UPDATE").fetchone()[0]
        if last>=TARGET:
            connection.rollback()
            print('LOAD_COMPLETE',last,flush=True)
            break
        end=min(last+BATCH,TARGET)
        start=time.monotonic()
        connection.execute('''INSERT INTO bench_clip(project_id,clip_id,source_name,state)
            SELECT (n %% 5)::int,n,'drive_'||(n%%20000)::text||'_clip_'||n::text,(n%%4)::smallint
            FROM generate_series(%s,%s) n''',(last+1,end))
        connection.execute("UPDATE bench_progress SET last_id=%s WHERE name='billion'",(end,))
        connection.commit()
        print('loaded',end,'seconds',round(time.monotonic()-start,2),'free_gib',round(free/1024**3),flush=True)
        time.sleep(.2)
