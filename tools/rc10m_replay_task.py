"""Stream an existing frame-screen sample manifest through the RC10M worker."""
import os, sys, hashlib, json, time, sqlite3, traceback
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import frame_screen as fs
import frame_tags
from batch_replace import std_shape
from rc10m_loop import BASE, Inference, VERSION, SHAPES
from rc10m_countries import choose, rules, threshold

def read_image(path):
    try:
        raw=Path(path).read_bytes()
        image=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
        if image is None:return None
        return image,hashlib.sha256(raw).hexdigest()
    except (OSError,cv2.error):
        return None

def run(parent, key):
    orig=fs.job(parent)
    cfg=fs.load(Path("sample-config.json"))
    paths=fs.load(Path("sources.json"))
    prior=fs.load(orig/'status.json')
    if (not paths or cfg['source_format']!='image' or not cfg['per_second']
        or cfg['source_root']!=prior['config']['source_root']
        or prior['scanned']!=len(paths) or not all(str(p).startswith(cfg['source_root']+'/') for p in paths)):
        raise ValueError('source manifest mismatch')
    rule=rules()
    country=choose('AUTO',cfg['source_root'],rule)
    cut=threshold(country,rule)
    folder=fs.job(key)
    folder.mkdir(mode=0o700)
    task=key[:10]
    label='交通标牌'
    cfg.update(policy=VERSION,detector=VERSION,encoder=VERSION,confidence=cut,expand=False,
               incremental=False,target='',labels=[label],country=country,parent_job=parent,
               task_name=country+' · 交通标牌 RC10M · 每秒一帧',perception_release={'release':VERSION})
    for k in ('tsr_route','tsr_hub','fusion_models','secondary_review'):
        cfg.pop(k,None)
    state=dict(id=key,created=time.time(),pid=os.getpid(),config=cfg,planned=len(paths),
               state='running',matched=0,published=0,scanned=0,duplicates=0,unreadable=0,
               cached=0,candidate_counts={label:0},started_at=time.time(),resumable=False)
    rows=[]
    sim=[]
    seen=set()
    samples=[]
    sample_ids={int((i+.5)*len(paths)/60) for i in range(60)}
    model=Inference()
    def publish(final=False):
        state.update(matched=len(rows),candidate_counts={label:len(rows)},elapsed_seconds=time.time()-state['started_at'])
        state['fps']=state['scanned']/max(1,state['elapsed_seconds'])
        fs.dump(folder/'rows.json',rows)
        state['published']=len(rows)
        if final:state['finished_at']=time.time()
        fs.dump(folder/'status.json',state)
        summary=dict(task=task,model=VERSION,country=country,finished=final,done=state['scanned'],
                     total=len(paths),hits=len(rows),usable=len(sim),usable_hits=len(sim),
                     cached=state['cached'],unreadable=state['unreadable'],cut=cut,min_px=24,
                     source_dir=cfg['source_root'],review_required=country not in rule['existing'],
                     samples=samples)
        fs.dump(Path('/tmp/prescreen_'+task+'.json'),dict(summary,dir=cfg['source_root'],results=sim))
        fs.dump(Path('/tmp/prescreen_prog_'+task+'.json'),summary)
    fs.dump(folder/'config.json',cfg)
    fs.dump(folder/'approved.json',[])
    fs.dump(folder/'excluded.json',[])
    publish()
    start=time.time()
    cv2.setNumThreads(1)
    try:
        with sqlite3.connect(fs.ROOT/'scan-history.sqlite3',timeout=25) as db, ThreadPoolExecutor(3) as pool:
            hist=fs.ScanHistory(db,cfg,state)
            for off in range(0,len(paths),24):
                if (folder/'stop').exists() or (folder/'pause').exists():break
                paths_batch=list(hist.filter(paths[off:off+24],folder/'stop'))
                for path,result in zip(paths_batch,pool.map(read_image,paths_batch)):
                    i=state['scanned']
                    if result is None:
                        state['unreadable']+=1
                        hist.consumed(False)
                        state['scanned']+=1
                        continue
                    im,sha=result
                    dets,cache=model.infer(path,sha)
                    state['cached']+=int(cache)
                    h,w=im.shape[:2]
                    stem=f'rc10m_{task}_{i:06d}'
                    if i in sample_ids:
                        samples.append(dict(path=path,stem=stem,sha=sha,score=max((d['conf'] for d in dets),default=0)))
                    hits=[]
                    accepted=[]
                    for det in dets:
                        x,y,u,v=det['bbox']
                        if not (cut<=det['conf']<=1 and 0<=x<u<=w and 0<=y<v<=h):continue
                        shape=std_shape(im,det['bbox'])
                        accepted.append(dict(det,**{'class':'traffic sign'},shape=shape,w=u-x,h=v-y,
                                             usable=min(u-x,v-y)>=24 and shape in SHAPES))
                        hits.append(dict(label=label,score=det['conf'],box=det['bbox'],source=VERSION,tsr_class='traffic sign'))
                    if hits and sha in seen:state['duplicates']+=1
                    elif hits:
                        seen.add(sha)
                        rows.append(dict(path=path,sha256=sha,width=w,height=h,ext=Path(path).suffix[1:],hits=hits,
                                         score=max(o['score'] for o in hits),asset_id=None))
                        count=sum(v['usable'] for v in accepted)
                        if count:
                            rec=dict(stem=stem,path=path,file=Path(path).name,seq=Path(path).parent.name,sha=sha,
                                     width=w,height=h,n=len(accepted),usable=count,dets=accepted,country=country,
                                     model=VERSION,cut=cut,min_px=24,task=task,review_required=country not in rule['existing'])
                            fs.dump(BASE/'jobs'/(stem+'.json'),rec)
                            sim.append(rec)
                    hist.consumed(True)
                    state['scanned']+=1
                db.commit()
                if off==0 or time.time()-start>35:
                    publish()
                    print('processed',state['scanned'],len(rows),len(sim),flush=True)
                    start=time.time()
            model.close()
            publish()
            for j in range(0,len(rows),500):
                frame_tags.ingest(fs.ROOT,key,cfg,rows[j:j+500])
            hist.publish()
            stopped=state['scanned']!=len(paths)
            state.update(state='review' if rows else 'stopped' if stopped else 'empty',
                         finish_reason='stopped' if stopped else 'exhausted')
            publish(True)
    except Exception as exc:
        state.update(state='failed',error=str(exc)[:300],finish_reason='error')
        publish(True)
        raise
    finally:
        if model.child and model.child.poll() is None:model.close()

if __name__=='__main__':
    run(sys.argv[1],sys.argv[2])
