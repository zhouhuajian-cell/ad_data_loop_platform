"""Add only empty, non-manual dimensions from existing current evidence."""
import json, time, zlib, sys
import clip_flow as flow
import clip_ten_rules as rules


def fill(c, uid, apply):
    row=c.execute("""SELECT e.*,c.project FROM evidence_records e JOIN clips c USING(id)
        JOIN evidence_queue q USING(id) WHERE e.id=? AND c.active=1 AND c.src_hash=e.source_hash
        AND q.state='done' AND q.context_state='done' AND e.context IS NOT NULL""",(uid,)).fetchone()
    if not row:return 0
    ctx=json.loads(zlib.decompress(row['context']))
    old=json.loads(row['confirmed'])
    summary=json.loads(zlib.decompress(row['evidence']))['summary']
    new,checks=rules.decide(summary,ctx,old)
    delta={k:v for k,v in new.items() if v and not old.get(k) and k not in summary.get('manual',{})}
    if not delta or not apply:return len(delta)
    pending=json.loads(row['pending'])
    ctx.setdefault('ten_checks',{}).update(checks)
    ctx['supplement_policy']=rules.VERSION
    for k,v in delta.items():
        ctx.setdefault('verified',{})[k]=v
        ctx.setdefault('proof',{})[k]=checks[k]
        pending[k]=sorted(set(pending.get(k,[]))-set(v))
    old.update(delta)
    c.execute('BEGIN IMMEDIATE')
    current=c.execute("""SELECT e.* FROM evidence_records e JOIN clips c USING(id)
        JOIN evidence_queue q USING(id) WHERE e.id=? AND c.active=1 AND c.src_hash=e.source_hash
        AND q.state='done' AND q.context_state='done'""",(uid,)).fetchone()
    if not current or tuple(current)!=tuple(row)[:-1]:
        c.rollback()
        return 0
    flow.archive_evidence(c,uid)
    now=time.time()
    c.execute('UPDATE evidence_records SET confirmed=?,pending=?,context=?,updated=? WHERE id=?',
              (json.dumps(old,ensure_ascii=False),json.dumps(pending,ensure_ascii=False),flow.pack(ctx),now,uid))
    for table in ('verified_facet','review_facet','facet'):
        c.executemany('INSERT OR IGNORE INTO '+table+' VALUES(?,?,?,?)',
                      [(uid,row['project'],k,x) for k,v in delta.items() for x in v])
    flow.publish_verified(c,uid,row['project'],old)
    flow.publish_final_tags(c,uid,row['project'],rules.VERSION)
    flow.refresh_quality(c,uid)
    rev=flow.evidence_revision(c.execute('SELECT * FROM evidence_records WHERE id=?',(uid,)).fetchone())
    c.execute('UPDATE clip_refresh SET new_revision=? WHERE id=? AND src=?',(rev,uid,row['source_hash']))
    c.commit()
    return len(delta)


if __name__=='__main__':
    with flow.db() as c:
        ids=list(c.execute('SELECT id FROM clip_refresh WHERE completed IS NOT NULL AND version!=?',(rules.VERSION,)))
        total=errors=0
        for i,(uid,) in enumerate(ids,1):
            try:
                total+=fill(c,uid,'--apply' in sys.argv)
            except Exception as exc:
                c.rollback()
                errors+=1
                print(uid,repr(exc),flush=True)
                if errors>=5:raise
            if i%500==0 or i==len(ids):print(i,len(ids),total,errors,flush=True)
            if i%50==0:time.sleep(.05)
