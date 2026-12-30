"""Queue adapter for matching original-frame predictions before review or sampling.
The pinned worker is still responsible for validation, reading sources, review,
temporal evidence, output processing and checkpointing.
"""
import hashlib
import os
from pathlib import Path
import sys
from contextlib import contextmanager
from frame_inference_cache import FrameCache

def revision(worker):
    names=("frame_screen.py","perception_pipeline.py","perception_engine.py","perception_schedule.py",
           "frame_fusion.py","frame_recall.py","tsr_mining.py","rc10_frame.py","scene_adapter.py")
    digest=hashlib.sha256()
    for name in names:
        path=worker.with_name(name)
        if path.is_file():digest.update(name.encode()+path.read_bytes())
    digest.update(str(worker.parent).encode())
    return digest.hexdigest()

@contextmanager
def installed(screen,worker):
    native=screen._screen
    batches=screen.reviewed_batches
    matcher=screen.Matcher
    observed={}
    def observe(*args,**kwargs):
        for batch in batches(*args,**kwargs):
            observed.clear()
            observed.update((id(image),meta) for image,meta in batch[1])
            yield batch
    def invoke(folder,cfg,status,*args,**kwargs):
        if cfg.get("mode")!="object" or cfg.get("paint_trial") or cfg.get("bump_stream"):
            return native(folder,cfg,status,*args,**kwargs)
        try:
            store=FrameCache(screen.ROOT,status,revision(worker))
        except OSError:
            status["cache_unavailable"]=True
            return native(folder,cfg,status,*args,**kwargs)
        def infer(items,predict,ranks=None):
            meta=[observed.get(id(image),{}) for image in items]
            return store.run(cfg,meta,predict,ranks,whole_batch=ranks is not None)
        class CachedMatcher(matcher):
            def __init__(self,*a,**kw):
                super().__init__(*a,**kw)
                fusion=getattr(self,"fusion",None)
                if fusion is not None and hasattr(fusion,"schedule"):
                    schedule=fusion.schedule
                    def cached_schedule(images,ranked):
                        return infer(images,lambda ids:schedule(images,ranked),ranked)
                    fusion.schedule=cached_schedule
            def match(self,images):
                raw=super().match
                return infer(images,lambda ids:raw([images[j] for j in ids]))
        signs=kwargs.get("signs") if "signs" in kwargs else (args[2] if len(args)>2 else None)
        original=getattr(signs,"match_frames",None)
        try:
            if original:
                def cached_signs(pending):
                    if hasattr(signs,"rules") and hasattr(screen,"rc10_frame"):
                        countries=screen.rc10_frame.countries
                        for _,meta in pending:
                            codes=countries.path_codes(meta["path"],signs.rules)
                            code=next(iter(codes)) if len(codes)==1 else ""
                            status.setdefault("tsr_effective_cuts",{})[code or "通用"]=max(cfg["confidence"],countries.threshold(code,signs.rules))
                    return store.run(cfg,[m for _,m in pending],lambda ids:original([pending[j] for j in ids]))
                signs.match_frames=cached_signs
            screen.reviewed_batches=observe
            screen.Matcher=CachedMatcher
            return native(folder,cfg,status,*args,**kwargs)
        finally:
            if original:signs.match_frames=original
            screen.reviewed_batches=batches
            screen.Matcher=matcher
            observed.clear()
            store.close()
    screen._screen=invoke
    try:yield
    finally:screen._screen=native

def run(path,key,action):
    worker=Path(path).resolve()
    os.environ.setdefault("HF_HOME","/root/.cache/huggingface")
    sys.path.insert(0,str(worker.parent))
    import frame_screen as screen
    if (Path(screen.__file__).resolve()!=worker or screen.job(key).resolve()!=Path.cwd()
            or action!="search"):raise RuntimeError("invalid search worker")
    if screen.ROOT.resolve()!=Path("/data/avsynth/state/frame_screen"):
        screen.worker(key,action)
        return
    if not hasattr(screen.frame_tags,"batch_reviews"):
        import frame_review_compat
        screen.frame_tags.batch_reviews=frame_review_compat.batch_reviews
        screen.frame_tags.rejected=frame_review_compat.rejected
    with installed(screen,worker):screen.worker(key,action)

if __name__=="__main__":run(*sys.argv[1:])
