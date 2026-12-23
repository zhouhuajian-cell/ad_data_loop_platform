"""Replay the same reviewed frames from two releases without loading either production service."""
import json, os, sys, time, subprocess, tempfile
from pathlib import Path

def worker(root):
    sys.path.insert(0,str(root/'tools'))
    import replay_bump_cases as replay, bump_stream, perception_bump, perception_pipeline as core
    import torch,cv2
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    items=list(replay.cases(root/'docs/bump_review_20261223.csv',Path(sys.argv[3]),Path(sys.argv[4])))
    assert len(items)==len(set(v[1] for v in items))==74
    print('build',core.release_id(),flush=True)
    for i in range(0,len(items),6):
        batch=items[i:i+6]
        images=[];metadata=[]
        for path,digest,target,_ in batch:
            im,info=bump_stream.read(path,None,(384,384,3))
            if bump_stream.delivery_digest(im)!=digest:
                raise ValueError("source changed")
            images.append(im);metadata.append(info)
        hits=perception_bump.detect(images,metadata)
        if len(hits)!=len(batch):raise ValueError("missing predictions")
        for (_,digest,target,_),row in zip(batch,hits):
            print(json.dumps([digest,target,int(bool(row)),[h["box"] for h in row]]),flush=True)

def main():
    import fcntl
    roots=[Path(p).resolve() for p in sys.argv[1:3]]
    outputs=[]
    with open('/data/render_hybrid/.objtask.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for root in roots:
            with tempfile.TemporaryDirectory() as folder:
                sock=Path(folder)/'worker.sock'
                env=dict(os.environ,PERCEPTION_SOCKET=str(sock),PERCEPTION_REQUIRE_SERVICE='1',
                         PERCEPTION_GPU_FRACTION='.46',TOKENIZERS_PARALLELISM='false')
                service=subprocess.Popen([sys.executable,'-Bu','perception_server.py'],cwd=root/'tools',env=env)
                try:
                    for _ in range(400):
                        if sock.is_socket():break
                        if service.poll() is not None:raise RuntimeError('service stopped')
                        time.sleep(.05)
                    result=subprocess.check_output([sys.executable,'-Bu',str(Path(__file__).resolve()),
                        *sys.argv[1:5],str(root)],env=env,text=True)
                    print(result.splitlines()[0])
                    rows=[json.loads(x) for x in result.splitlines() if x.startswith('["')]
                    assert len(rows)==74
                    tp=sum(y and pred for _,y,pred,_ in rows)
                    fp=sum(not y and pred for _,y,pred,_ in rows)
                    fn=sum(y and not pred for _,y,pred,_ in rows)
                    print(root.name,dict(tp=tp,fp=fp,fn=fn,p=tp/(tp+fp) if tp+fp else None,r=tp/(tp+fn)))
                    outputs.append(rows)
                finally:
                    service.terminate(); service.wait(30)
    a,b=outputs
    assert [r[:2] for r in a]==[r[:2] for r in b]
    print('decision_changes',sum(x[2]!=y[2] for x,y in zip(a,b)),
          'region_changes',sum(x[3]!=y[3] for x,y in zip(a,b)))

if __name__=='__main__':
    if len(sys.argv)==6:worker(Path(sys.argv[-1]))
    elif len(sys.argv)==5:main()
    else:raise SystemExit("old_root new_root video_directory review_job")
