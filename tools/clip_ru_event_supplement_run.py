"""RU-only, read-only event candidate evaluation and audit sheets."""
import argparse,json,zlib,time,traceback,collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import clip_flow as flow
import clip_ru_event_supplement as rules


def analyze(uid,output):
    path=output/(uid+'.json')
    if path.exists():
        prior=json.loads(path.read_text(encoding='utf8'))
        if prior.get('policy')==rules.POLICY or prior.get('events') and not prior.get('negative'):return prior
    with flow.db() as c:
        r=c.execute("SELECT e.*,c.project FROM evidence_records e JOIN clips c USING(id) WHERE c.id=? AND c.active=1 AND c.project='RU_compensate_2026' AND c.src_hash=e.source_hash",(uid,)).fetchone()
        if not r:raise ValueError('source changed')
        source=flow.source(c,uid);revision=flow.evidence_revision(r)
    d=json.loads(zlib.decompress(r['evidence']));context=json.loads(zlib.decompress(r['context']));confirmed=json.loads(r['confirmed'])
    result=rules.analyze(source,d['detection'],d['summary'],context);result.update(uid=uid,revision=revision,old_events=confirmed.get('events',[]))
    tmp=path.with_suffix('.next');tmp.write_text(json.dumps(result,ensure_ascii=False),encoding='utf8');tmp.replace(path)
    return result


def run(out,workers):
    out.mkdir(parents=True,exist_ok=True);records=out/'events';records.mkdir(exist_ok=True)
    with flow.db() as c:
        rows=[(r['id'],json.loads(r['confirmed']).get('events',[])) for r in c.execute("SELECT c.id,e.confirmed FROM clips c JOIN evidence_records e USING(id) WHERE c.active=1 AND c.project='RU_compensate_2026' ORDER BY c.id")]
    counts=collections.Counter();labels=collections.Counter();failed=[];result=[]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(analyze,uid,records):uid for uid,_ in rows}
        for future in as_completed(futures):
            try:
                r=future.result();result.append(r);counts[r.get('state')]+=1
                if not r['old_events']:
                    counts['unknown_before']+=1
                    if r['events']:counts['new_positive']+=1;labels.update({x['label'] for x in r['events']})
                    elif r['negative']:counts['new_negative']+=1
                elif r['events'] and any(x['label'] not in r['old_events'] for x in r['events']):counts['existing_new_event']+=1
            except Exception as e:failed.append([futures[future],str(e)[:200]])
            info=dict(phase='running',total=len(rows),completed=len(result),failed=failed,counts=counts,labels=labels,updated=time.time());tmp=out/'event-status.next';tmp.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(out/'event-status.json')
    info.update(phase='ready');(out/'event-status.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(info,ensure_ascii=False),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--workers',type=int,default=8);a=p.parse_args();run(a.output,a.workers)
