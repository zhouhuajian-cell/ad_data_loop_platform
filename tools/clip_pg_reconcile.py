"""Check a live Clip shadow without blocking source writers."""
import json
import os
import sqlite3
import subprocess
import time
from pathlib import Path
import psycopg

SOURCE='/data/avsynth/state/clip_flow/clips.db'
ROOT=Path('/data/avsynth/state/clip_flow_shadow')
DSN='host='+str(ROOT)+'/socket port=55439 user=postgres dbname=postgres'


def counts(connection):
    names=[r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_mirror_%'")]
    result={}
    for name in names:
        quoted='"'+name.replace('"','""')+'"'
        result[name]=connection.execute('SELECT count(*) FROM '+quoted).fetchone()[0]
    return result


def check():
    with sqlite3.connect('file:'+SOURCE+'?mode=ro',uri=True,timeout=20) as source,psycopg.connect(DSN,connect_timeout=5) as target:
        source.execute('BEGIN')
        outbox_before=source.execute('SELECT count(*) FROM _mirror_outbox').fetchone()[0]
        row=source.execute("SELECT seq FROM sqlite_sequence WHERE name='_mirror_outbox'").fetchone()
        source_seq=row[0] if row else 0
        target.execute('BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        row=target.execute("SELECT value FROM mirror_meta WHERE key='last_seq'").fetchone()
        target_seq=int(row[0]) if row else -1
        service=subprocess.run(['systemctl','is-active','--quiet','clip-shadow-sync.service'],check=False).returncode==0
        if not service or outbox_before or source_seq!=target_seq:
            return dict(checked_at=time.time(),state='pending' if service else 'error',sync_running=service,
                        outbox=outbox_before,source_seq=source_seq,shadow_seq=target_seq)
        source_before=counts(source)
        rows=target.execute('SELECT table_name,count(*) FROM mirror_rows GROUP BY table_name').fetchall()
        remote=dict(rows)
        aggregate_mismatches=target.execute('''WITH eligible AS (
            SELECT f.scope,f.project,f.dimension,f.label,f.id FROM business_facet f
            WHERE NOT EXISTS(SELECT 1 FROM business_clip c WHERE c.id=f.id AND c.project=f.project AND NOT c.active)
            ), labels AS (SELECT scope,project,dimension,label,count(*) n FROM eligible GROUP BY 1,2,3,4),
            counters AS (SELECT scope,project,dimension,label,sum(amount) n FROM business_label_counts GROUP BY 1,2,3,4 HAVING sum(amount)>0),
            coverage AS (SELECT scope,project,dimension,count(DISTINCT id) n FROM eligible GROUP BY 1,2,3),
            totals AS (SELECT scope,project,dimension,sum(amount) n FROM business_coverage_counts GROUP BY 1,2,3 HAVING sum(amount)>0)
            SELECT (SELECT count(*) FROM labels a FULL JOIN counters b USING(scope,project,dimension,label) WHERE a.n IS DISTINCT FROM b.n)
                + (SELECT count(*) FROM coverage a FULL JOIN totals b USING(scope,project,dimension) WHERE a.n IS DISTINCT FROM b.n)''').fetchone()[0]
        differences={name:dict(source=number,shadow=remote.get(name,0)) for name,number in source_before.items()
                     if number!=remote.get(name,0)}
        for name,number in remote.items():
            if name not in source_before:differences[name]=dict(source=None,shadow=number)
        synced=not differences and aggregate_mismatches==0
        return dict(checked_at=time.time(),state='consistent' if synced else 'error',sync_running=service,
                    outbox=0,source_seq=source_seq,shadow_seq=target_seq,aggregate_mismatches=aggregate_mismatches,
                    differences=differences,tables=len(source_before),source_rows=sum(source_before.values()),shadow_rows=sum(remote.values()))


def save(result):
    temp=ROOT/'health.json.tmp'
    temp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    os.replace(str(temp),str(ROOT/'health.json'))


while True:
    try:
        result=check()
    except Exception as exc:
        result=dict(checked_at=time.time(),state='error',error=str(exc))
    save(result)
    print(json.dumps(result,ensure_ascii=False),flush=True)
    time.sleep(2 if result["state"]=="pending" else 60)
