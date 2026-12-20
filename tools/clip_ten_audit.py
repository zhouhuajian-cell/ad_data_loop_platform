"""Read-only historical replay. Existing geometry lacks new segmentation channels."""
import collections,json,sqlite3,zlib
from clip_ten_rules import decide,VERSION

def audit(db):
    counts=collections.Counter()
    errors=[]
    for uid,ev,ctx,old in db.execute("""select e.id,e.evidence,e.context,e.confirmed
        from evidence_records e join clips c using(id) join evidence_queue q using(id)
        where c.active=1 and c.src_hash=e.source_hash and q.state='done'
        and q.context_state='done' and e.context is not null"""):
        try:
            summary=json.loads(zlib.decompress(ev))['summary']
            context=json.loads(zlib.decompress(ctx))
            baseline=json.loads(old)
            proposed,_=decide(summary,context,baseline)
            for dim,values in proposed.items():
                before=set(baseline.get(dim,[]))
                if dim in summary.get('manual',{}) and before!=set(values):
                    raise ValueError('manual label changed')
                counts[dim+'_old']+=bool(before)
                counts[dim+'_new']+=bool(values)
                counts[dim+'_removed']+=len(before-set(values))
            counts['processed']+=1
        except Exception as exc:
            errors.append((uid,str(exc)))
    return dict(version=VERSION,counts=counts,failed=len(errors),examples=errors[:5])

if __name__=='__main__':
    with sqlite3.connect('file:/data/avsynth/state/clip_flow/clips.db?mode=ro',uri=True) as db:
        print(json.dumps(audit(db)))
