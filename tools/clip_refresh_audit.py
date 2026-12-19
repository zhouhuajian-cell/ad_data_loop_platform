"""Read-only coverage and source-frame sampling after the historical refresh."""
import argparse
import json
import random
import sqlite3
import time
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import clip_evidence as evidence


def snapshot(connection):
    return connection.execute("""SELECT c.id,c.project,c.tags,e.confirmed,e.pending,
        q.priority,q.state,q.context_state,r.completed,
        (c.src_hash=e.source_hash AND c.src_hash=r.src) AS valid
        FROM clips c LEFT JOIN evidence_queue q USING(id)
        LEFT JOIN clip_refresh r USING(id) LEFT JOIN evidence_records e USING(id)
        WHERE c.active=1""").fetchall()


def ready(row):
    return (row['state']=='done' and row['context_state']=='done' and
            row['completed'] is not None and row['valid']==1)


def unpack(blob):
    return json.loads(zlib.decompress(blob))


def audit(connection, rows, destination):
    from PIL import Image, ImageDraw
    rng = random.Random(20261219)
    dimensions = evidence.DIMENSIONS
    coverage = defaultdict(Counter)
    strata = defaultdict(list)
    inconsistencies = []
    for row in rows:
        tags = json.loads(row['tags'])
        confirmed = json.loads(row['confirmed'])
        pending = json.loads(row['pending'])
        project = row['project']
        if any(set(tags.get(d, [])) != set(confirmed.get(d, [])) for d in dimensions):
            inconsistencies.append(row['id'])
        for dim in dimensions:
            values = confirmed.get(dim, [])
            for key in ('all', project):
                counts = coverage[key]
                counts['total'] += int(dim == dimensions[0])
                counts[dim + ':verified'] += bool(values)
                counts[dim + ':positive'] += bool([v for v in values if v != '无路口'])
                counts[dim + ':verified_absence'] += '无路口' in values
                counts[dim + ':no_verified_value'] += not bool(values)
                counts[dim + ':unconfirmed_candidate'] += bool(pending.get(dim))
            strata[(project, dim, bool(values))].append(row['id'])
        for label in confirmed.get('time', []):
            strata[(project, 'time-label', label)].append(row['id'])
    # Keep a simple random sample for accuracy estimates, plus separate risk samples.
    selected = defaultdict(list)
    for row in rng.sample(rows, min(50, len(rows))):
        selected[row['id']].append('random')
    for key, candidates in sorted(strata.items()):
        for uid in rng.sample(candidates, min(2, len(candidates))):
            selected[uid].append(list(key))
    manifest = []
    for number, (uid, reasons) in enumerate(selected.items(), 1):
        record = connection.execute('SELECT confirmed,pending,evidence,context FROM evidence_records WHERE id=?', (uid,)).fetchone()
        payload, context = unpack(record['evidence']), unpack(record['context'])
        frames = evidence.distinct_frames(payload['detection']['frames'])
        manual = payload['summary'].get('manual', {})
        confirmed = json.loads(record['confirmed'])
        # Event samples need more temporal context than static labels.
        slots = 12 if confirmed.get('events') or any(isinstance(r, list) and r[1]=='events' for r in reasons) else 5
        indices = sorted(set(round(i*(len(frames)-1)/(slots-1)) for i in range(slots))) if frames else []
        width, height = 640, 360
        sheet = Image.new('RGB', (width*2, (height+22)*((len(indices)+1)//2 or 1)), '#121820')
        drawer = ImageDraw.Draw(sheet)
        errors = []
        for position, i in enumerate(indices):
            frame = frames[i]
            x, y = (position%2)*width, (position//2)*(height+22)
            try:
                image = evidence.read_matching_frame(frame)
                tile = Image.fromarray(image[:,:,::-1]).resize((width,height))
                sheet.paste(tile,(x,y))
                drawer.text((x+5,y+height+3), 'Original frame %s' % frame['index'], fill='white')
            except Exception as exc:
                errors.append({'frame':frame['index'],'error':str(exc)})
        filename = '%04d_%s.jpg' % (number,uid[:12])
        sheet.save(destination / filename, quality=92)
        manifest.append(dict(id=uid, reasons=reasons, image=filename, confirmed=confirmed,
            pending=json.loads(record['pending']), manual=manual, source_errors=errors,
            frames=[frames[i]['index'] for i in indices], proof=payload['summary'].get('proof',{}),
            context_proof=context.get('proof',{}), ground_truth=None))
    report = dict(active=len(rows), complete=len(rows), coverage={key:dict(value) for key,value in coverage.items()},
        canonical_tag_mismatch=inconsistencies, samples=manifest, sample_status='awaiting_independent_visual_review',
        database_check=connection.execute('PRAGMA quick_check').fetchone()[0],
        facet_mismatch=connection.execute('''SELECT count(*) FROM facet f LEFT JOIN verified_facet v
            ON f.id=v.id AND f.dim=v.dim AND f.val=v.val WHERE v.id IS NULL''').fetchone()[0],
        missing_canonical_facet=connection.execute('''SELECT count(*) FROM verified_facet v JOIN clips c USING(id)
            LEFT JOIN facet f ON f.id=v.id AND f.dim=v.dim AND f.val=v.val
            WHERE c.active=1 AND f.id IS NULL''').fetchone()[0])
    temporary = destination / 'report.tmp'
    temporary.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    temporary.replace(destination / 'report.json')
    print('AUDIT_READY', len(rows), len(manifest), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--interval', type=int, default=120)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    while True:
        with sqlite3.connect('file:'+str(args.database)+'?mode=ro',uri=True,timeout=30) as connection:
            connection.row_factory = sqlite3.Row
            total, done, failure = connection.execute("""SELECT count(*),sum(q.state='done' AND q.context_state='done'
                AND r.completed IS NOT NULL AND c.src_hash=e.source_hash AND c.src_hash=r.src),
                sum(q.state='failed' OR q.context_state='failed') FROM clips c
                LEFT JOIN evidence_queue q USING(id) LEFT JOIN clip_refresh r USING(id)
                LEFT JOIN evidence_records e USING(id) WHERE c.active=1""").fetchone()
            print(time.strftime('%Y-%m-%d %H:%M:%S'),done,total,'failed',failure,flush=True)
            if total and done==total:
                rows=snapshot(connection)
                if all(ready(row) for row in rows):
                    audit(connection,rows,args.output)
                    return
        if args.once:
            return
        time.sleep(args.interval)


if __name__=='__main__':
    main()
