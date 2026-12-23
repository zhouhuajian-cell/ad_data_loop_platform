"""Run targeted video-frame recovery only for incomplete dimensions in the RU project."""
import argparse,json,zlib,time,collections
from pathlib import Path
import clip_flow as flow
import clip_evidence as E
import clip_ru_visual_supplement as visual
from perception_engine import detector as YOLO


def run(out):
    out.mkdir(parents=True,exist_ok=True);records=out/'visual';records.mkdir(exist_ok=True)
    with flow.db() as c:
        rows=[(r['id'],json.loads(r['confirmed'])) for r in c.execute("SELECT c.id,e.confirmed FROM clips c JOIN evidence_records e USING(id) WHERE c.active=1 AND c.project='RU_compensate_2026' ORDER BY c.id")]
    targets=[(uid,v) for uid,v in rows if any(not v.get(k) for k in ('road_shape','junction','traffic_sign'))]
    segmenter=E.RoadVerifier();model=YOLO(E.SIGN_MODEL);counts=collections.Counter();failed=[];done=0
    def status(phase):
        info=dict(phase=phase,total=len(targets),completed=done,failed=failed,counts=counts,updated=time.time());tmp=out/'visual-status.next';tmp.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(out/'visual-status.json')
    for uid,confirmed in targets:
        try:
            path=records/(uid+'.json')
            if path.exists() and json.loads(path.read_text(encoding='utf8')).get('policy')==visual.POLICY:result=json.loads(path.read_text(encoding='utf8'))
            else:
                with flow.db() as c:
                    r=c.execute("SELECT e.* FROM clips c JOIN evidence_records e USING(id) WHERE c.id=? AND c.active=1 AND c.project='RU_compensate_2026' AND c.src_hash=e.source_hash",(uid,)).fetchone()
                    if not r:raise ValueError('source changed')
                    revision=flow.evidence_revision(r)
                data=json.loads(zlib.decompress(r['evidence']));ctx=json.loads(zlib.decompress(r['context']));result=visual.analyze(segmenter,model,data['detection'],data['summary'],ctx,confirmed);result.update(uid=uid,revision=revision)
                tmp=path.with_suffix('.next');tmp.write_text(json.dumps(result,ensure_ascii=False),encoding='utf8');tmp.replace(path)
            counts.update(result['geometry'].keys());counts['traffic_sign']+=bool(result['sign_tracks']);counts['sign_negative']+=bool(result.get('sign_negative'));done+=1
        except Exception as exc:
            failed.append([uid,str(exc)[:200]])
        status('running')
    status('ready')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);run(p.parse_args().output)
