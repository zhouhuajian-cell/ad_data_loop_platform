"""Supplement completed Clip context using saved frame-level proof, without GPU reruns."""
import argparse
import collections
import json
import sqlite3
import zlib

import clip_evidence as evidence
import clip_flow as flow
import clip_refresh as refresh


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--limit',type=int,default=0)
    args=parser.parse_args()
    with flow.db() as connection:
        ids=connection.execute('''SELECT r.id FROM clip_refresh r JOIN clips c USING(id)
            JOIN evidence_queue q USING(id) WHERE r.completed IS NOT NULL AND c.active=1
            AND q.state='done' AND q.context_state='done' ORDER BY r.completed''').fetchall()
    counts=collections.Counter()
    errors=[]
    for item in ids[:args.limit or len(ids)]:
        uid=item['id']
        try:
            with flow.db() as connection:
                record=connection.execute('''SELECT r.src,r.new_revision,e.confirmed,e.evidence,e.context
                    FROM clip_refresh r JOIN evidence_records e USING(id) WHERE r.id=?
                    AND r.completed IS NOT NULL AND r.src=e.source_hash''',(uid,)).fetchone()
            if record is None:continue
            stored=json.loads(zlib.decompress(record['evidence']))
            context=json.loads(zlib.decompress(record['context']))
            confirmed=json.loads(record['confirmed'])
            geometry=context.get('geometry',{})
            if len(geometry.get('observations',[]))!=5:continue
            if stored['summary'].get('manual'):continue
            verified,proof=evidence.verify_context_geometry(context,geometry,stored['summary']['confirmed'])
            additions={d:v for d,v in verified.items() if not confirmed.get(d) and not context.get('verified',{}).get(d)}
            if not additions:continue
            geometry.setdefault('verified',{}).update(additions)
            geometry.setdefault('proof',{}).update({d:proof[d] for d in additions})
            geometry['coverage_policy']='context-coverage-proof-v2'
            evidence.merge_context_geometry(context,geometry,stored['summary'])
            if args.apply:
                refresh.publish(uid,record['src'],record['evidence'],context,completed_revision=record['new_revision'])
            counts.update(additions.keys())
            counts['clips']+=1
        except (OSError,ValueError,sqlite3.Error,KeyError) as exc:
            errors.append((uid,str(exc)))
    print(json.dumps(dict(scanned=min(len(ids),args.limit or len(ids)),added=dict(counts),errors=errors),ensure_ascii=False),flush=True)


if __name__=='__main__':
    main()
