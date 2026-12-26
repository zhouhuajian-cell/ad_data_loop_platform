"""One IPC v3 scheduler for pinned production, manual review and experiment clients.

This host is versioned independently of immutable business packages. The original
production admission check runs before any listener opens. Only a private worker
pipe can reach the optional memory-intensive experiment model.
"""
import collections
import contextlib
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import socketserver
import subprocess
import sys
import threading
import time
import math

VERSION = "hub-1.2.0"
COOLDOWN = 60
ROLES = ("production", "review", "experiment")
SHARED = {"image", "text", "detect", "names", "bump_scores", "verify", "translate", "score"}
SCRIPT = Path(__file__).resolve()


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def environment(spec):
    env={k:v for k,v in os.environ.items() if not k.startswith(
        ("PERCEPTION_", "UE5_", "FRAME_", "PYTHONPATH", "OMP_", "TRANSFORMERS_"))}
    env.update(spec["env"])
    if env.get("PERCEPTION_CHANNEL")!="candidate" or env.get("PERCEPTION_BUILD")!=spec["build"]:
        raise ValueError("unbound nonproduction profile")
    env.update(HF_HUB_OFFLINE="1",YOLO_OFFLINE="1",TOKENIZERS_PARALLELISM="false")
    if "PERCEPTION_SOCKET" in env or "PERCEPTION_REQUIRE_SERVICE" in env:
        raise ValueError("nested service forbidden")
    return env


def validate_shared(stable,other,ops):
    if stable["protocol"]!=other["protocol"] or stable["schema"]!=other["schema"]:
        raise ValueError("incompatible protocol or result schema")
    required={"perception_rpc","perception_server"}
    if "bump_scores" in ops:
        required.add("bump_router")
    if ops & {"verify","translate","score"}:
        required.add("perception_pose")
    if any(not stable["code"].get(k) or stable["code"][k]!=other["code"].get(k) for k in required):
        raise ValueError("incompatible inference implementation")
    if "bump_scores" in ops:
        for k in ("router","backbone"):
            x=stable["specialists"][k]["sha256"]
            if not x or x!=other["specialists"][k]["sha256"]:
                raise ValueError("router weights differ")
    for k in stable["artifacts"]:
        if k=="bump_router":
            continue
        if k in other["artifacts"] and stable["artifacts"][k]!=other["artifacts"][k]:
            raise ValueError("incompatible model asset: "+k)


def authorize(profile,info):
    if info.get("build")!=profile["build"]:
        raise ValueError("perception client and service builds differ")
    op=info["op"]
    if op!="health" and op not in profile["ops"]:
        raise ValueError("operation not admitted for this policy")
    params=info["params"]
    if (not isinstance(params,dict) or "_policy" in params or "_refresh" in params
            or type(info.get("refresh",False)) is not bool):
        raise ValueError("invalid options")
    if op in ("image","text","detect","names"):
        name=params.get("name" if op in ("image","text") else "weight")
        if name not in profile["manifest"]["registry"]:
            raise ValueError("unregistered model")
    # Policy is part of the batch key. No merging across policy boundaries.
    return dict(info,params=dict(params,_policy=profile["role"],_refresh=info.get("refresh",False)),
                priority=ROLES.index("review" if profile["role"]=="road" else profile["role"]))


def inspect_profile():
    import perception_pipeline as core
    from perception_acceptance import production_check
    build=core.release_id()
    production_check(build)
    return dict(manifest=core.manifest(),record=core.release_record("health"))


def register(cfg):
    if os.environ.get("PERCEPTION_CHANNEL")!="production":
        raise ValueError("production binding required")
    prod=inspect_profile()
    roles=ROLES+(("road",) if "road" in cfg["profiles"] else ())
    if set(cfg["profiles"])!=set(roles):
        raise ValueError("incomplete policy registry")
    profiles={}
    for role in roles:
        try:
            profiles[role]=register_role(cfg,role,prod)
        except Exception as exc:
            if role=="production":
                raise
            print("quarantined profile",role,repr(exc),file=sys.stderr,flush=True)
    return profiles


def register_role(cfg,role,prod):
    import perception_pipeline as core
    spec=cfg["profiles"][role]
    if role=="production":
        snapshot=prod
        ops={op for group in core.CAPABILITIES.values() for op in group}
    else:
        env=environment(spec)
        raw=subprocess.check_output([sys.executable,"-B",str(SCRIPT),"--inspect",spec["tools"]],
                                    env=env,cwd=spec["tools"],timeout=90)
        snapshot=json.loads(raw)
        ops=set(spec["ops"])
        allowed=SHARED if role in ("review","road") else {"scene_vote","image","text"}
        if not ops or not ops<=allowed:
            raise ValueError("unsupported policy scope")
        validate_shared(prod["manifest"],snapshot["manifest"],ops)
        if role in ("review","road"):
            sys.path.insert(0,cfg["dashboard"])
            try:
                import bump_guard
                pin=read(Path(cfg["dashboard"])/("road_review_pin.json" if role=="road" else "bump_review_pin.json"))
                if role=="road" and (not spec.get("feedback_sha256") or
                        snapshot["manifest"]["specialists"]["road_feedback"]["sha256"]!=spec["feedback_sha256"]):
                    raise ValueError("unapproved road classifier")
                _,state=bump_guard.gate(pin)
                if (state["phase"] not in ("pending","checking","accepted") or pin["build"]!=spec["build"] or
                        sha(Path(pin["root"])/"review.env")!=pin["env_sha256"] or
                        pin["head_sha256"]!=snapshot["manifest"]["specialists"]["bump_head"]["sha256"]):
                    raise ValueError("unapproved manual review package")
            finally:
                sys.path.pop(0)
    if spec["build"]!=snapshot["record"]["build"]:
        raise ValueError("unexpected "+role+" build")
    if not ops<={op for group in snapshot["manifest"]["capabilities"].values() for op in group}:
        raise ValueError("unavailable operation")
    return dict(snapshot,role=role,ops=sorted(ops),build=spec["build"])


def isolated_vote(fd):
    import perception_rpc as rpc
    from perception_server import Engine
    import torch
    inspect_profile()
    # RC4 loads both vocabulary matrices onto CUDA when >=8 GiB is free.
    # Allow that layout only in the exclusive vote slot after cache eviction.
    free, total = torch.cuda.mem_get_info()
    torch.cuda.set_per_process_memory_fraction(min(.78, free / total))
    engine=Engine(0)
    with socket.socket(fileno=fd) as channel:
        while True:
            try:
                info,arrays=rpc.receive(channel)
            except (ConnectionError,OSError):
                return
            if info["op"]!="scene_vote":
                raise ValueError("not a scene vote")
            meta,parts=engine.run("scene_vote",info["params"],arrays)
            rpc.send(channel,meta,parts)


class VoteWorker:
    """No independent listener, job queue or authority to choose a model."""
    def __init__(self,spec):
        self.spec=spec
        self.child=None
        self.channel=None

    def close(self):
        if self.channel is not None:
            self.channel.close()
            self.channel=None
        if self.child is not None:
            try:
                self.child.wait(timeout=6)
            except subprocess.TimeoutExpired:
                self.child.terminate()
                try:
                    self.child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.child.kill()
                    # Keep the handle and propagate on failure. Never allocate
                    # another model while the previous process is unreaped.
                    self.child.wait(timeout=5)
            self.child=None

    def vote(self,params,arrays):
        import perception_rpc as rpc
        if self.child is None:
            self.channel,peer=socket.socketpair()
            with peer:
                self.channel.settimeout(95)
                self.child=subprocess.Popen([sys.executable,"-Bu",str(SCRIPT),"--vote",
                    self.spec["tools"],str(peer.fileno())],pass_fds=(peer.fileno(),),
                    env=environment(self.spec),cwd=self.spec["tools"])
        try:
            rpc.send(self.channel,dict(op="scene_vote",params=params),arrays)
            return rpc.receive(self.channel)
        except Exception:
            self.close()
            raise


class VoteBusy(RuntimeError):
    def __init__(self,seconds):
        self.retry_after=max(1,math.ceil(seconds))
        super().__init__("scene_vote busy; retry_after_s="+str(self.retry_after))


class UnifiedEngine:
    def __init__(self,backend,worker,results=None):
        self.results=results
        self.backend=backend
        self.cache=backend.cache
        self.counts=backend.counts
        self.worker=worker
        self.calls=collections.Counter()
        self.last_vote=0.
        self.mutex=threading.Lock()
        self.admission=threading.Lock()
        self.idle_after=0.
        self.busy_rejections=0

    def admit(self,op):
        # Never hold this lock across inference, queue waits or CUDA cleanup.
        with self.admission:
            now=time.monotonic()
            if op=="scene_vote":
                if now<self.idle_after:
                    self.busy_rejections+=1
                    raise VoteBusy(self.idle_after-now)
            elif op!="health":
                self.idle_after=now+COOLDOWN

    def health(self,scheduler,registration,profile):
        if not scheduler.thread.is_alive():
            raise RuntimeError("GPU scheduler stopped")
        hub=dict(registration,cache_entries=len(self.cache),calls=self.calls.copy(),
                 frame_results=self.results.status() if self.results else None,
                 vote_resident=self.worker.child is not None,
                 vote_retry_after_s=max(0,math.ceil(self.idle_after-time.monotonic())),
                 vote_busy_total=self.busy_rejections)
        return dict(counts=dict(self.counts),pending=len(scheduler.pending),
                    manifest=profile["manifest"],hub=hub)

    def run(self,op,params,arrays):
        params=params.copy()
        role=params.pop("_policy")
        refresh=params.pop("_refresh",False)
        if op=="scene_vote" and role!="experiment":
            raise ValueError("experiment only")
        with self.mutex:
            # A foreground request may have arrived since a vote was queued.
            self.admit(op)
            if "fusion_bundle" in params:
                import perception_fastpath
                import perception_pipeline as core
                if (role!="production" or op!="detect" or params.get("weight")!=core.WORLD_SMALL
                        or params.get("options")!={"imgsz":640,"conf":.25} or len(arrays)!=1):
                    raise ValueError("unexpected fusion request")
                route=perception_fastpath.resolve(params["fusion_bundle"],params["prompts"])
                if route and route[1]["backend"]=="tensorrt":
                    import tensorrt,torch
                    if route[1]["trt"]!=tensorrt.__version__ or route[1]["device"]!=torch.cuda.get_device_name(0):
                        raise ValueError("incompatible cached engine")
            self.calls[role+"/"+op]+=1
            if op=="scene_vote":
                if self.worker.child is None:
                    import torch,gc
                    self.cache.clear()
                    visual=sys.modules.get("perception_visual")
                    if visual is not None:
                        visual._shared.cache_clear()
                    gc.collect()
                    torch.cuda.empty_cache()
                result=self.worker.vote(params,arrays)
                self.last_vote=time.monotonic()
                return result
            try:
                if self.worker.child is not None:
                    self.worker.close()
                # The review worker also sends plain image ops from its head.
                # Keep its original batch composition and every specialist score.
                if self.results and role=="production":
                    return self.results.run(self.backend,op,params,arrays,refresh)
                return self.backend.run(op,params,arrays)
            finally:
                self.admit(op)

    def reap(self):
        if self.mutex.acquire(False):
            try:
                if self.worker.child is not None and time.monotonic()-self.last_vote>60:
                    self.worker.close()
            finally:
                self.mutex.release()


class Client(socketserver.BaseRequestHandler):
    def handle(self):
        import perception_rpc as rpc
        import perception_pipeline as core
        self.request.settimeout(120)
        fut=None
        try:
            profile=self.server.profile
            req,arrays=rpc.receive(self.request)
            info=authorize(profile,req)
            op=req["op"]
            scheduler=self.server.scheduler
            if op=="health":
                meta=scheduler.engine.health(scheduler,self.server.hub,profile)
                outputs=[]
            else:
                scheduler.engine.admit(op)
                fut=scheduler.submit(info,arrays)
                meta,outputs=fut.result(timeout=110)
            if op=="detect":
                rpc.validate_boxes(meta["names"],outputs,arrays)
            model=req["params"].get("weight") if op in ("detect","names") else (
                req["params"].get("name") if op in ("mask_logits","image","text") else None)
            model={"verify":core.POSE,"score":core.POSE,"translate":core.POSE,
                   "sign_shape":core.POSE,"clip_description":core.POSE,"ground":core.GROUND,
                   "describe":core.DINO,"visual_prompt":"yoloe-11s-seg.pt","segment_prompt":"sam2.1_t.pt"}.get(op,model)
            record=dict(profile["record"],stage=op,models=[core.model_identity(model)] if model else [],
                        backend=meta.get("backend","torch"))
            if op in {"bump_scores","marking_mask","scene_vote","fork_info","fork_net","fork_hits",
                      "fork_heat","paint_hits"}:
                record["specialist"]=op
            record.update(hub_version=VERSION,policy=profile["role"],
                          execution_build=profile["build"] if op=="scene_vote" else core.release_id())
            rpc.send(self.request,dict(meta,perception_release=record),outputs)
        except Exception as exc:
            if fut:
                fut.cancel()
            try:
                error={"error":str(exc)[:400]}
                if isinstance(exc,VoteBusy):
                    error.update(code="busy",retry_after_s=exc.retry_after)
                rpc.send(self.request,error)
            except OSError:
                pass


def serve(cfg):
    import fcntl,torch
    import perception_server as server
    profiles=register(cfg)
    os.umask(0o077)
    os.environ.pop("PERCEPTION_SOCKET",None)
    os.environ.pop("PERCEPTION_REQUIRE_SERVICE",None)
    os.environ.update(HF_HUB_OFFLINE="1",YOLO_OFFLINE="1",YOLO_AUTOINSTALL="false")
    torch.cuda.set_per_process_memory_fraction(float(os.environ.get("PERCEPTION_GPU_FRACTION",".54")))
    worker=VoteWorker(cfg["profiles"]["experiment"])
    engine=UnifiedEngine(server.Engine(0),worker)
    if "frame_cache" in cfg:
        import perception_pipeline as core
        config=cfg["frame_cache"]
        module=SCRIPT.with_name("perception_frame_cache.py")
        if sha(module)!=config["sha256"]:
            raise ValueError("frame cache code mismatch")
        import perception_frame_cache as results
        if Path(results.__file__).resolve()!=module:
            raise ValueError("incorrect frame cache module")
        store=Path(config["path"])
        if (not store.is_absolute() or store.is_symlink() or store.parent.stat().st_uid!=os.getuid()
                or store.parent.stat().st_mode&0o077):
            raise ValueError("private frame cache directory required")
        engine.results=results.FrameCache(store,results.contract(core,0),config["limit"])
    scheduler=server.Scheduler(engine)
    stop=threading.Event()
    for sig in (signal.SIGINT,signal.SIGTERM):
        signal.signal(sig,lambda *_:stop.set())
    with contextlib.ExitStack() as stack:
        if engine.results:
            stack.callback(engine.results.close)
        stack.callback(worker.close)
        stack.callback(scheduler.close)
        for role,profile in profiles.items():
            path=Path(cfg["profiles"][role]["socket"])
            if not path.is_absolute() or path.parent.stat().st_uid!=os.getuid() or path.parent.stat().st_mode&0o077:
                raise ValueError("private runtime directory required")
            lock=stack.enter_context(open(str(path)+".lock","a"))
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            if path.is_socket():
                path.unlink()
            service=server.Server(str(path),scheduler)
            stack.callback(path.unlink,missing_ok=True)
            stack.enter_context(service)
            service.RequestHandlerClass=Client
            service.profile=profile
            service.hub=dict(version=VERSION,pid=os.getpid(),policy=role,config=cfg["digest"],
                             quarantined=sorted(set(cfg["profiles"])-profiles.keys()),
                             builds={k:v["build"] for k,v in profiles.items()})
            threading.Thread(target=service.serve_forever,daemon=True).start()
            stack.callback(service.shutdown)
        print("perception hub ready",os.getpid(),cfg["digest"],flush=True)
        while not stop.wait(2):
            engine.reap()


if __name__=="__main__":
    if sys.argv[1] in ("--inspect","--vote"):
        sys.path.insert(0,sys.argv[2])
        if sys.argv[1]=="--inspect":
            print(json.dumps(inspect_profile()))
        else:
            isolated_vote(int(sys.argv[3]))
    else:
        path=Path(sys.argv[1])
        if sha(path)!=os.environ["UE5_HUB_REGISTRY_SHA256"]:
            raise ValueError("registry digest mismatch")
        config=read(path)
        if config["host_sha256"]!=sha(SCRIPT):
            raise ValueError("hub code mismatch")
        sys.path.insert(0,config["profiles"]["production"]["tools"])
        serve(dict(config,digest=sha(path)))

