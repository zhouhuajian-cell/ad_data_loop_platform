"""Add LiDAR-supported event and metadata candidates to completed RU clips."""
import json,os,sqlite3,time,zlib,traceback
import clip_flow as flow
import clip_lidar_events as events
import clip_evidence as evidence

PROJECT=os.environ.get('LIDAR_EVENT_PROJECT','RU_compensate_2026')

def apply(uid):
    with flow.db() as c:
        row=c.execute('''SELECT e.*,c.project FROM evidence_records e JOIN clips c USING(id)
          JOIN evidence_queue q USING(id) WHERE e.id=? AND c.project=? AND c.active=1
          AND c.src_hash=e.source_hash AND q.state='done' AND q.context_state='done' ''',(uid,PROJECT)).fetchone()
        if not row or not row['context']:return 'stale'
        context=json.loads(zlib.decompress(row['context']))
        if (context.get('lidar_events') or {}).get('policy')==events.POLICY and 'error' not in context['lidar_events']:
            return 'done'
        source=flow.source(c,uid);flow.validate_source_revision(source)
        stored=json.loads(zlib.decompress(row['evidence'])); result=events.analyze(source,stored['detection'])
        flow.validate_source_revision(source)
        manual=stored['summary'].get('manual',{})
        candidates=dict(result.get('metadata_candidates') or {})
        verified=json.loads(row['confirmed'])
        promotions={}
        if len(result.get('metadata_sources') or [])>=5:
            for dim,values in candidates.items():
                supported={v for v in values if events.metadata_support(dim,v,result,context,verified)}
                if dim not in manual and not verified.get(dim) and len(supported)==1:
                    promotions[dim]=sorted(supported)
        candidates['events']=[e['label'] for e in result['events'] if e.get('status')=='observed']
        for dim in manual:candidates.pop(dim,None)
        c.execute('BEGIN IMMEDIATE')
        current=c.execute('SELECT * FROM evidence_records WHERE id=?',(uid,)).fetchone()
        if not current or flow.evidence_revision(current)!=flow.evidence_revision(row):
            c.rollback();return 'stale'
        q=c.execute('SELECT state,context_state FROM evidence_queue WHERE id=?',(uid,)).fetchone()
        if not q or q['state']!='done' or q['context_state']!='done':c.rollback();return 'stale'
        flow.archive_evidence(c,uid)
        context['lidar_events']=result
        for dim,values in promotions.items():
            verified[dim]=values
            context.setdefault('verified',{})[dim]=values
            context.setdefault('proof',{})[dim]=dict(method=events.metadata_support(dim,values[0],result,context,verified),
                annotation_sources=result['metadata_sources'],model_policy=context.get('policy'))
            for table in ('verified_facet','facet'):
                c.executemany('INSERT OR IGNORE INTO '+table+' VALUES(?,?,?,?)',[(uid,PROJECT,dim,v) for v in values])
        for dim,values in candidates.items():
            prior=context.setdefault('candidate',{}).setdefault(dim,[])
            context['candidate'][dim]=sorted(set(prior)|set(values))
            c.executemany('INSERT OR IGNORE INTO review_facet VALUES(?,?,?,?)',[(uid,PROJECT,dim,v) for v in values])
        final=flow.publish_final_tags(c,uid,PROJECT,events.POLICY)
        pending={d:list(final[d]['observed']) for d in flow.DIM_GROUPS}
        c.execute('UPDATE evidence_records SET context=?,confirmed=?,pending=?,updated=? WHERE id=?',
                  (flow.pack(context),json.dumps(verified,ensure_ascii=False),json.dumps(pending,ensure_ascii=False),time.time(),uid))
        if promotions:flow.publish_verified(c,uid,PROJECT,verified)
        flow.refresh_quality(c,uid)
        rev=flow.evidence_revision(c.execute('SELECT * FROM evidence_records WHERE id=?',(uid,)).fetchone())
        c.execute('UPDATE clip_refresh SET new_revision=? WHERE id=? AND src=?',(rev,uid,row['source_hash']))
        c.commit()
        return 'done'

def run():
    seen={}
    while True:
        with flow.db() as c:
            rows=list(c.execute('''SELECT c.id,e.updated FROM clips c JOIN evidence_records e USING(id)
                JOIN evidence_queue q USING(id) WHERE c.project=? AND c.active=1 AND c.src_hash=e.source_hash
                AND q.state='done' AND q.context_state='done' ORDER BY c.id''',(PROJECT,)))
        todo=[r['id'] for r in rows if seen.get(r['id'])!=r['updated']]
        for uid in todo:
            try:
                status=apply(uid)
                with flow.db() as c:
                    row=c.execute('SELECT updated FROM evidence_records WHERE id=?',(uid,)).fetchone()
                if status=='done' and row:seen[uid]=row[0]
                print(uid,status,flush=True)
            except Exception:
                traceback.print_exc();seen[uid]=next(r['updated'] for r in rows if r['id']==uid)
            time.sleep(.1)
        time.sleep(20)

if __name__=='__main__':run()
