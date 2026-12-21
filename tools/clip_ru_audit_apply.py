"""Publish reviewed RU audit findings, retaining the evidence revision history."""
import json,sys,time,zlib
import clip_flow as flow

def apply(uid,dim,label,proof,confirm):
    with flow.db() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute("""select e.*,c.project from evidence_records e join clips c using(id)
            join evidence_queue q using(id) where c.id=? and c.project='RU_compensate_2026'
            and c.active=1 and c.src_hash=e.source_hash and q.state='done' and q.context_state='done'""",(uid,)).fetchone()
        if not row:return 'stale'
        flow.validate_source_revision(flow.source(c,uid))
        stored=json.loads(zlib.decompress(row['evidence']));summary=stored['summary']
        ctx=json.loads(zlib.decompress(row['context']));confirmed=json.loads(row['confirmed']);pending=json.loads(row['pending'])
        manual=summary.get('manual',{}).get(dim)
        if dim=='events':
            if confirmed.get(dim)!=['无事件'] or not manual or manual.get('why')!='no-candidate-negative':
                return 'skip'
        elif confirmed.get(dim) or manual:return 'skip'
        flow.archive_evidence(c,uid)
        if dim=='events':
            summary['manual'].pop(dim,None)
            summary.setdefault('confirmed',{})[dim]=[]
            confirmed[dim]=[]
            ctx.setdefault('verified',{}).pop(dim,None)
            ctx.setdefault('proof',{}).pop(dim,None)
            for table in ('facet','verified_facet','review_facet'):
                c.execute('delete from '+table+' where id=? and dim=? and val=?',(uid,dim,'无事件'))
        ctx.setdefault('audit_supplement',{}).setdefault(dim,{})[label]=proof
        if confirm:
            confirmed[dim]=[label]
            ctx.setdefault('verified',{})[dim]=[label]
            ctx.setdefault('proof',{})[dim]=proof
            for table in ('facet','verified_facet'):
                c.execute('insert or ignore into '+table+' values(?,?,?,?)',(uid,row['project'],dim,label))
        ctx.setdefault('candidate',{})[dim]=sorted(set(ctx.get('candidate',{}).get(dim,[]))-{ '无事件' } | {label})
        c.execute('insert or ignore into review_facet values(?,?,?,?)',(uid,row['project'],dim,label))
        pending[dim]=sorted(set(pending.get(dim,[]))-{ '无事件' } | ({label} if not confirm else set()))
        c.execute('update evidence_records set evidence=?,context=?,confirmed=?,pending=?,updated=? where id=?',
                  (flow.pack(stored),flow.pack(ctx),json.dumps(confirmed,ensure_ascii=False),json.dumps(pending,ensure_ascii=False),time.time(),uid))
        flow.publish_verified(c,uid,row['project'],confirmed)
        flow.publish_final_tags(c,uid,row['project'],'ru-trajectory-audit-v1')
        flow.refresh_quality(c,uid)
        rev=flow.evidence_revision(c.execute('select * from evidence_records where id=?',(uid,)).fetchone())
        c.execute('update clip_refresh set new_revision=? where id=? and src=?',(rev,uid,row['source_hash']))
        c.commit()
        return 'confirmed' if confirm else 'candidate'

if __name__=='__main__':
    events=json.load(open(sys.argv[1],encoding='utf8'))['results']
    geometry=json.load(open(sys.argv[2],encoding='utf8'))
    # The first 12 tracks were reviewed using projected points over four frames.
    # The first and third junctions show actual intersecting roads.
    import collections
    counts=collections.Counter()
    for i,item in enumerate(events):
        proof=dict(method='连续激光雷达目标轨迹和相机投影复核' if i<12 else '连续激光雷达目标轨迹候选',
                   tracks=item['tracks'],frames=sorted({f for t in item['tracks'] for f in t['frames']}))
        counts['events_'+apply(item['id'],'events','车辆超车',proof,i<12)]+=1
    for i,item in enumerate(geometry):
        for dim,proof in item['proof'].items():
            counts[dim+'_'+apply(item['id'],dim,proof['label'],proof,i in (0,2))]+=1
    if len(sys.argv)>4:
        roads=json.load(open(sys.argv[3],encoding='utf8'))
        sample=json.load(open(sys.argv[4],encoding='utf8'))
        reviewed={item['id'] for i,item in enumerate(sample) if i not in (2,11)}
        for item in roads:
            proof=item['proof']['road_shape']
            counts['road_shape_'+apply(item['id'],'road_shape',proof['label'],proof,item['id'] in reviewed)]+=1
    print(dict(counts))
