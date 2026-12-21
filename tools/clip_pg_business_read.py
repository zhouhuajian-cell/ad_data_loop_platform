"""Snapshot-aligned optional reads from the Clip PostgreSQL shadow."""
import json
import sqlite3
import sys
import time
from contextlib import contextmanager
from pathlib import Path

SITE='/opt/ue5_synth/.venvs/clip_shadow/lib/python3.8/site-packages'
DSN='host=/data/avsynth/state/clip_flow_shadow/socket port=55439 user=postgres dbname=postgres connect_timeout=1'


def prepare():
    if SITE not in sys.path:
        sys.path.append(SITE)
    import psycopg
    return psycopg


@contextmanager
def aligned(source):
    """Only expose a shadow snapshot aligned to the current SQLite transaction."""
    target=None
    try:
        health=json.loads(Path('/data/avsynth/state/clip_flow_shadow/health.json').read_text(encoding='utf-8'))
        age=time.time()-float(health['checked_at'])
        if health.get('state')!='consistent' or not health.get('sync_running') or health.get('aggregate_mismatches')!=0 or not -30<=age<=180:
            yield None
            return
        driver=prepare()
        if source.execute('SELECT 1 FROM _mirror_outbox LIMIT 1').fetchone():
            yield None
            return
        sequence=source.execute("SELECT seq FROM sqlite_sequence WHERE name='_mirror_outbox'").fetchone()
        source_seq=sequence[0] if sequence else 0
        source_schema=source.execute('PRAGMA schema_version').fetchone()[0]
        target=driver.connect(DSN)
        target.execute('BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        target.execute("SET LOCAL statement_timeout='2000ms'")
        meta=dict(target.execute("SELECT key,value FROM mirror_meta WHERE key IN ('bootstrap','source_identity','last_seq')").fetchall())
        if meta.get('bootstrap')!='complete' or int(meta.get('last_seq','-1'))!=source_seq or json.loads(meta['source_identity'])['schema_version']!=source_schema:
            yield None
            return
        yield target
    finally:
        if target is not None:target.close()


def fallback(exc):
    if isinstance(exc,(ImportError,OSError,ValueError,KeyError,sqlite3.Error)):
        return True
    return 'psycopg' in sys.modules and isinstance(exc,sys.modules['psycopg'].Error)


def distribution(source, project, scope, dimensions):
    if any(len(members)!=1 for members in dimensions.values()):return None
    try:
        with aligned(source) as target:
            if target is None:return None
            rows=target.execute('''WITH totals AS (
                SELECT dimension,label,sum(amount)::bigint AS n FROM business_label_counts
                WHERE scope=%s AND project=%s GROUP BY dimension,label HAVING sum(amount)>0
                ), ranked AS (
                SELECT dimension,label,n,row_number() OVER(PARTITION BY dimension ORDER BY n DESC,label COLLATE "C") AS rank
                FROM totals) SELECT dimension,label,n FROM ranked WHERE rank<=80 ORDER BY dimension,rank''',(scope,project)).fetchall()
            coverage_rows=target.execute('''SELECT dimension,sum(amount)::bigint FROM business_coverage_counts
                WHERE scope=%s AND project=%s GROUP BY dimension HAVING sum(amount)>0''',(scope,project)).fetchall()
            dimension_keys={members[0]:key for key,members in dimensions.items()}
            result={key:[] for key in dimensions}
            coverage={key:0 for key in dimensions}
            for dim,label,n in rows:
                if dim in dimension_keys:result[dimension_keys[dim]].append(dict(val=label,n=n))
            for dim,n in coverage_rows:
                if dim in dimension_keys:coverage[dimension_keys[dim]]=n
            return result,coverage
    except Exception as exc:
        if fallback(exc):return None
        raise


def search_page(source,project,scope,members,value,status,query,page,after,page_size=15):
    """Use the trigram index for literal substring search with matching filters."""
    if len(query)<3:return None
    try:
        with aligned(source) as target:
            if target is None:return None
            literal=query.replace('!','!!').replace('%','!%').replace('_','!_')
            where=" WHERE c.active AND c.project=%s AND (c.name LIKE %s ESCAPE '!' OR c.video LIKE %s ESCAPE '!')"
            args=[project,'%'+literal+'%','%'+literal+'%']
            if status:
                where+=' AND c.status=%s'
                args.append(status)
            if value:
                where+=' AND EXISTS (SELECT 1 FROM business_facet f WHERE f.id=c.id AND f.project=%s AND f.scope=%s AND f.dimension=ANY(%s) AND f.label=%s)'
                args.extend([project,scope,members,value])
            total=target.execute('SELECT count(*) FROM business_clip c'+where,args).fetchone()[0]
            page=max(1,min(int(page),(total+page_size-1)//page_size))
            if after:
                where+=' AND c.id>%s'
                args.append(after)
            rows=target.execute('SELECT c.id FROM business_clip c'+where+' ORDER BY c.id LIMIT %s OFFSET %s',args+[page_size,0 if after else (page-1)*page_size]).fetchall()
            return total,page,[row[0] for row in rows]
    except Exception as exc:
        if fallback(exc):return None
        raise
