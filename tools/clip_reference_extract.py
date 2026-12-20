"""Extract source-checked replay inputs on the GPU host under the shared lock."""
import fcntl,json,sqlite3,sys,zlib
import clip_evidence as evidence

def extract(db, refs, model):
    ids={v.lower():int(k) for k,v in model.names.items()}
    for ref in refs:
        ev,ctx,old=db.execute("""select e.evidence,e.context,e.confirmed from evidence_records e
            join clips c using(id) where c.active=1 and c.src_hash=e.source_hash and e.id=?""",(ref['id'],)).fetchone()
        stored=json.loads(zlib.decompress(ev))
        context=json.loads(zlib.decompress(ctx))
        frames=stored['detection']['frames']
        obs=context['geometry']['observations']
        images=[evidence.read_matching_frame(frames[o['frame']]) for o in obs]
        if any(im is None for im in images):
            raise ValueError(ref['id'])
        masks=model.semantic_masks(images)
        if len(masks)!=len(obs):
            raise ValueError('incomplete segmentation')
        for o,m in zip(obs,masks):
            for name,key in [('guard rail','guardrail_fraction'),('barrier','barrier_fraction')]:
                o[key]=float((m==ids[name]).mean())
        yield dict(id=ref['id'],frames=ref['frames'],old=json.loads(old),ctx=context,summary=stored['summary'])

if __name__=='__main__':
    with open('/data/render_hybrid/.objtask.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        with sqlite3.connect('file:/data/avsynth/state/clip_flow/clips.db?mode=ro',uri=True) as db:
            refs=json.load(open(sys.argv[1],encoding='utf8'))
            json.dump(list(extract(db,refs,evidence.RoadVerifier())),sys.stdout)
