"""SQLite-to-PostgreSQL shadow copy with transactional change capture.

The source remains authoritative and journal replay is idempotent.
Live capture requires an explicit flag and must run as a supervised service.
"""
import argparse
import base64
import fcntl
import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path

import psycopg


def ident(value):
    return '"' + value.replace('"', '""') + '"'


def json_default(value):
    if isinstance(value, bytes):
        return {"$binary": base64.b64encode(value).decode("ascii")}
    raise TypeError(type(value).__name__)


def json_text(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), default=json_default, allow_nan=False)


def source_tables(connection):
    result = {}
    for name, create_sql in connection.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_mirror_%' ORDER BY name"):
        if not create_sql or create_sql.upper().startswith('CREATE VIRTUAL TABLE'):
            raise ValueError('unsupported virtual table: ' + name)
        columns = list(connection.execute('PRAGMA table_info(' + ident(name) + ')'))
        keys = [r[1] for r in sorted((r for r in columns if r[5]), key=lambda r:r[5])]
        if not keys:
            if 'WITHOUT ROWID' in create_sql.upper():
                raise ValueError('missing row key: ' + name)
            keys = ['rowid']
        result[name] = keys
    return result


def install_capture(connection, tables):
    connection.execute('BEGIN IMMEDIATE')
    connection.execute('CREATE TABLE IF NOT EXISTS _mirror_outbox(seq INTEGER PRIMARY KEY AUTOINCREMENT, table_name TEXT NOT NULL, row_key TEXT NOT NULL)')
    for table, keys in tables.items():
        suffix = hashlib.sha256(table.encode()).hexdigest()[:16]
        def expression(alias):
            return 'json_array(' + ','.join(alias + '.' + ident(key) for key in keys) + ')'
        for op in ('INSERT', 'DELETE', 'UPDATE'):
            name = '_mirror_' + suffix + '_' + op.lower()
            entries = []
            if op in ('DELETE', 'UPDATE'):
                entries.append("INSERT INTO _mirror_outbox(table_name,row_key) VALUES(" + ("'" + table.replace("'", "''") + "'") + ',' + expression('OLD') + ');')
            if op in ('INSERT', 'UPDATE'):
                entries.append("INSERT INTO _mirror_outbox(table_name,row_key) VALUES(" + ("'" + table.replace("'", "''") + "'") + ',' + expression('NEW') + ');')
            connection.execute('CREATE TRIGGER IF NOT EXISTS ' + ident(name) + ' AFTER ' + op + ' ON ' + ident(table) + ' BEGIN ' + ' '.join(entries) + ' END')
    connection.commit()


def initialize_target(target):
    target.execute('''CREATE TABLE IF NOT EXISTS mirror_rows(
        table_name text NOT NULL, row_key text NOT NULL, payload jsonb NOT NULL,
        PRIMARY KEY(table_name,row_key)) PARTITION BY HASH(table_name)''')
    for i in range(16):
        target.execute('CREATE TABLE IF NOT EXISTS mirror_rows_p%d PARTITION OF mirror_rows FOR VALUES WITH (MODULUS 16, REMAINDER %d)' % (i, i))
    target.execute('CREATE TABLE IF NOT EXISTS mirror_meta(key text PRIMARY KEY,value text NOT NULL)')
    target.commit()


def bootstrap(source, target, tables):
    initialized = target.execute("SELECT value FROM mirror_meta WHERE key='bootstrap'").fetchone()
    if initialized and initialized[0] == 'complete':
        target.commit()  # No open transaction while the outbox is empty.
        return
    target.execute('TRUNCATE mirror_rows')
    target.execute("INSERT INTO mirror_meta VALUES('bootstrap','running') ON CONFLICT(key) DO UPDATE SET value=excluded.value")
    target.commit()
    source.execute('BEGIN')
    total = 0
    try:
        for table, keys in tables.items():
            projection = ('rowid AS _mirror_rowid, *' if keys == ['rowid'] else '*')
            cursor = source.execute('SELECT ' + projection + ' FROM ' + ident(table))
            names = [d[0] for d in cursor.description]
            with target.cursor().copy('COPY mirror_rows(table_name,row_key,payload) FROM STDIN') as copy:
                for record in cursor:
                    payload = dict(zip(names, record))
                    key = [payload.pop('_mirror_rowid')] if keys == ['rowid'] else [payload[k] for k in keys]
                    copy.write_row((table, json_text(key), json_text(payload)))
                    total += 1
            target.commit()
            print('copied', table, flush=True)
        source.commit()
        target.execute("UPDATE mirror_meta SET value='complete' WHERE key='bootstrap'")
        target.commit()
    except Exception:
        source.rollback()
        target.rollback()
        raise
    print('snapshot rows', total, flush=True)


def replay(source, target, tables, batch=500):
    events = source.execute('SELECT seq,table_name,row_key FROM _mirror_outbox ORDER BY seq LIMIT ?', (batch,)).fetchall()
    if not events:
        return 0
    # For a repeated key only the current authoritative row matters.
    latest = {(name, key) for _, name, key in events}
    source.execute('BEGIN')
    try:
        for table, key in latest:
            columns = tables[table]
            where = ' AND '.join(ident(column) + ' IS ?' for column in columns)
            projection = ('rowid AS _mirror_rowid, *' if columns == ['rowid'] else '*')
            cursor = source.execute('SELECT ' + projection + ' FROM ' + ident(table) + ' WHERE ' + where, json.loads(key))
            row = cursor.fetchone()
            if row is None:
                target.execute('DELETE FROM mirror_rows WHERE table_name=%s AND row_key=%s', (table, key))
            else:
                data = dict(zip((d[0] for d in cursor.description), row))
                data.pop('_mirror_rowid', None)
                target.execute('''INSERT INTO mirror_rows(table_name,row_key,payload) VALUES(%s,%s,%s::jsonb)
                    ON CONFLICT(table_name,row_key) DO UPDATE SET payload=excluded.payload''', (table, key, json_text(data)))
        target.execute("""INSERT INTO mirror_meta(key,value) VALUES('last_seq',%s)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value""", (str(events[-1][0]),))
        source.commit()
        target.commit()
    except Exception:
        source.rollback()
        target.rollback()
        raise
    # Crash after target commit simply causes an idempotent replay.
    source.execute('BEGIN IMMEDIATE')
    source.executemany('DELETE FROM _mirror_outbox WHERE seq=?', [(row[0],) for row in events])
    source.commit()
    return len(events)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--dsn', required=True)
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--live-shadow', action='store_true')
    args = parser.parse_args()
    source_path = Path(args.source).resolve()
    if source_path == Path('/data/avsynth/state/clip_flow/clips.db') and not args.live_shadow:
        raise ValueError('live shadow requires --live-shadow')
    with open(str(source_path) + '.mirror.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with sqlite3.connect(str(source_path),timeout=30) as source, psycopg.connect(args.dsn) as target:
            tables = source_tables(source)
            install_capture(source, tables)
            schema_version = source.execute('PRAGMA schema_version').fetchone()[0]
            initialize_target(target)
            identity = json_text(dict(source=str(source_path), tables=tables, schema_version=schema_version))
            existing = target.execute("SELECT value FROM mirror_meta WHERE key='source_identity'").fetchone()
            if existing and existing[0] != identity:
                raise ValueError('source schema or identity changed; reconciliation required')
            target.execute("INSERT INTO mirror_meta VALUES('source_identity',%s) ON CONFLICT(key) DO NOTHING", (identity,))
            target.commit()
            bootstrap(source, target, tables)
            while True:
                if source.execute('PRAGMA schema_version').fetchone()[0] != schema_version:
                    raise ValueError('source schema changed; reconciliation required')
                count = replay(source, target, tables)
                if args.once and not count:
                    break
                if not count:
                    time.sleep(1)


if __name__ == '__main__':
    main()
