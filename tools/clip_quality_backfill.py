#!/usr/bin/env python3
"""Rebuild missing or stale quality rows from current evidence, without relabeling."""
import argparse
import json
import time

import clip_flow as flow


def candidates(c, after, limit):
    dims=tuple(flow.quality.DIMENSIONS)
    placeholders=','.join('?' for _ in dims)
    return list(c.execute("""
        SELECT c.id FROM clips c
        JOIN evidence_queue q ON q.id=c.id AND q.state='done' AND q.context_state='done'
        JOIN evidence_records e ON e.id=c.id AND e.source_hash=c.src_hash AND e.context IS NOT NULL
        LEFT JOIN clip_quality k ON k.id=c.id AND k.src=c.src_hash
             AND k.updated=e.updated AND k.version=? AND k.dim IN ("""+placeholders+""")
        WHERE c.active=1 AND c.id>?
        GROUP BY c.id HAVING count(DISTINCT k.dim) < ?
        ORDER BY c.id LIMIT ?
    """, (flow.quality.QUALITY_VERSION, *dims, after, len(dims), limit)))


def run(apply=False, batch_size=50):
    after=''
    found=updated=0
    failures=[]
    while True:
        with flow.db() as c:
            rows=candidates(c,after,batch_size)
        if not rows:
            break
        for row in rows:
            uid=row['id']
            after=uid
            found+=1
            if not apply:
                continue
            try:
                with flow.db() as c:
                    c.execute('BEGIN IMMEDIATE')
                    # Recheck eligibility while holding the write lock; the source or
                    # evidence can change while the historical worker is running.
                    if not c.execute("""SELECT 1 FROM clips c JOIN evidence_queue q USING(id)
                        JOIN evidence_records e USING(id) WHERE c.id=? AND c.active=1
                        AND c.src_hash=e.source_hash AND e.context IS NOT NULL
                        AND q.state='done' AND q.context_state='done'""",(uid,)).fetchone():
                        continue
                    flow.refresh_quality(c,uid)
                    updated+=1
            except Exception as exc:
                failures.append((uid,str(exc)))
        if apply:
            print(json.dumps(dict(scanned=found,updated=updated,failed=len(failures))),flush=True)
            time.sleep(.05)
    return dict(scanned=found,updated=updated,failed=failures)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--batch-size',type=int,default=50)
    args=parser.parse_args()
    if not 1<=args.batch_size<=500:
        parser.error('batch-size must be between 1 and 500')
    result=run(args.apply,args.batch_size)
    print(json.dumps(result,ensure_ascii=False),flush=True)
    if result['failed']:
        raise SystemExit(1)
