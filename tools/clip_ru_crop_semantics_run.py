"""Second RU visual pass, including sign crops and focused road/junction semantics."""
import argparse,json,zlib,time,collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import clip_flow as flow
import clip_evidence as E
import clip_ru_crop_semantics as crop


def run(out):
    records=out/'crop';records.mkdir(exist_ok=True)
    with flow.db() as c:
        rows=[(r['id'],json.loads(r['confirmed'])) for r in c.execute("SELECT c.id,e.confirmed FROM clips c JOIN evidence_records e USING(id) WHERE c.active=1 AND c.project='RU_compensate_2026' ORDER BY c.id")]
    targets=[]
    for uid,confirmed in rows:
        path=out/'visual'/(uid+'.json')
        if not path.exists():continue
        v=json.loads(path.read_text(encoding='utf8'))
        if any(not confirmed.get(d) and not v.get('geometry',{}).get(d) for d in ('road_shape','junction')) or not confirmed.get('traffic_sign') and not v.get('sign_tracks') and not v.get('sign_negative'):targets.append((uid,confirmed,v))
    classifier=crop.Classifier();segmenter=E.RoadVerifier();counts=collections.Counter();done=0;failed=[]
    def status(phase):
        info=dict(phase=phase,total=len(targets),completed=done,failed=failed,counts=counts,updated=time.time());tmp=out/'crop-status.next';tmp.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(out/'crop-status.json')
    for uid,confirmed,visual in targets:
        try:
            path=records/(uid+'.json')
            if path.exists():result=json.loads(path.read_text(encoding='utf8'))
            else:
                with flow.db() as c:
                    r=c.execute("SELECT e.* FROM clips c JOIN evidence_records e USING(id) WHERE c.id=? AND c.active=1 AND c.project='RU_compensate_2026' AND c.src_hash=e.source_hash",(uid,)).fetchone();revision=flow.evidence_revision(r)
                data=json.loads(zlib.decompress(r['evidence']));context=json.loads(zlib.decompress(r['context']));frames=data['detection']['frames'];n=len(frames)
                locations=sorted(set(round(i*(n-1)/4) for i in range(5))) if any(not confirmed.get(k) and not visual.get('geometry',{}).get(k) for k in ('road_shape','junction')) else []
                sign_positions=[]
                if not confirmed.get('traffic_sign') and not visual.get('sign_tracks') and not visual.get('sign_negative'):
                    for center in (1,round((n-1)/3),round(2*(n-1)/3),n-2):sign_positions.extend(range(max(0,center-1),min(n,center+2)))
                    sign_positions=sorted(set(sign_positions))
                selected=sorted(set(locations+sign_positions))
                with ThreadPoolExecutor(max_workers=6) as pool:images=dict(zip(selected,pool.map(crop.original,[frames[i] for i in selected])))
                geometry=crop.road_and_junction(classifier,locations,images,confirmed,visual,context) if locations else {}
                signs,diagnostics=crop.sign_crops(classifier,segmenter,data['detection'],sign_positions,images) if sign_positions else ({},{})
                result=dict(policy=crop.POLICY,uid=uid,revision=revision,geometry=geometry,sign_tracks=signs,sign_diagnostics=diagnostics)
                tmp=path.with_suffix('.next');tmp.write_text(json.dumps(result,ensure_ascii=False),encoding='utf8');tmp.replace(path)
            counts.update(result['geometry'].keys());counts['traffic_sign']+=bool(result['sign_tracks']);done+=1
        except Exception as exc:failed.append([uid,str(exc)[:250]])
        status('running')
    status('ready')

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);run(p.parse_args().output)
