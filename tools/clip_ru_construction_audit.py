"""Recheck ambiguous open-vocabulary vehicles in the completed RU corpus."""
import argparse
import json
import time
import zlib
from pathlib import Path
import clip_flow as flow
import clip_evidence as E
import clip_refresh as refresh
import clip_construction_vision as vision
import clip_ru_fusion_audit as audit


def run(output):
    output.mkdir(parents=True,exist_ok=True)
    with flow.db() as c:
        rows=[]
        for r in c.execute("SELECT e.id,e.evidence,e.context FROM evidence_records e JOIN clips c USING(id) WHERE project='RU_compensate_2026' AND active=1"):
            d=json.loads(zlib.decompress(r["evidence"]));ctx=json.loads(zlib.decompress(r["context"]))
            if d["summary"].get("proof",{}).get("objects",{}).get("施工机械") and not ctx.get("construction_vision"):
                rows.append(r["id"])
    model=E.ContextVerifier()
    counts=dict(total=len(rows),completed=0,verified=0,demoted=0,failed=[])
    def status(phase):
        tmp=output/"construction.next.json";tmp.write_text(json.dumps(dict(counts,phase=phase,updated=time.time()),ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(output/"construction.json")
    for uid in rows:
        try:
            with flow.db() as c:
                r=c.execute('SELECT * FROM evidence_records WHERE id=?',(uid,)).fetchone();revision=flow.evidence_revision(r)
            data=json.loads(zlib.decompress(r['evidence']));context=json.loads(zlib.decompress(r['context']))
            result=vision.verify(model,data['detection'],data['summary']);context['construction_vision']=result
            refresh.publish(uid,r['source_hash'],r['evidence'],context,completed_revision=revision)
            counts['verified' if result['tracks'] else 'demoted']+=1;counts['completed']+=1
        except Exception as exc:
            counts['failed'].append([uid,str(exc)[:250]])
        status('running')
    model.close();status('audit')
    report=audit.inspect('RU_compensate_2026',output/'audit')
    counts['structural_errors']=len(report['errors']);counts['coverage']=report['coverage'];status('audit_ready')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);run(p.parse_args().output)
