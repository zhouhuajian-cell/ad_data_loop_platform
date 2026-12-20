#!/usr/bin/env python3
"""Run shadow proposals on a frozen visual sample; do not write production data."""
import argparse,json,sqlite3,zlib
import clip_candidate_rules as rules

p=argparse.ArgumentParser();p.add_argument('samples');p.add_argument('--output',required=True);a=p.parse_args()
samples=json.load(open(a.samples,encoding='utf8'))
c=sqlite3.connect('file:/data/avsynth/state/clip_flow/clips.db?mode=ro',uri=True)
results=[]
for s in samples:
    row=c.execute('select confirmed,context from evidence_records where id=?',(s['id'],)).fetchone()
    if not row or not row[1]:continue
    confirmed=json.loads(row[0]);context=json.loads(zlib.decompress(row[1]))
    results.append(dict(index=s['index'],id=s['id'],sample_dim=s['dim'],sample_state=s['state'],
                        prior_confirmed=confirmed,prior_quality=s['quality'],
                        proposals=rules.candidates(confirmed,context),
                        static_proposals=rules.static_candidates(context.get('static_obstacle_observations') or {})))
with open(a.output,'w',encoding='utf8') as f:json.dump(results,f,ensure_ascii=False,indent=2)
print('samples',len(results),'positive',sum(bool(x['proposals']) for x in results),'policy',rules.POLICY)
