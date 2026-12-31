"""Use immutable client SDKs for the two pinned Hub policies. No local model fallback."""
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from contextlib import contextmanager,ExitStack

import numpy as np

if __package__:
    from . import tsr_mining
else:
    import tsr_mining


class GpuBusy(RuntimeError):
    """No inference was started. An evidence-only first page is safe."""


def _rpc():
    if __package__:
        from . import perception_rpc
    else:
        import perception_rpc
    return perception_rpc


def _client(fd,role,pin):
    # This interpreter imports the selected release before any SDK module.
    import perception_rpc as rpc
    if os.environ.get("SCENE_FORCE_INFERENCE")=="1":
        # This short-lived client owns its transport. Preserve the frozen model
        # SDK and add a cache refresh flag only to outgoing visual requests.
        send=rpc.send
        def send_fresh(sock,header,arrays=()):
            if header.get("op") in ("detect","ground","image","describe"):
                header=dict(header,refresh=True)
            return send(sock,header,arrays)
        rpc.send=send_fresh
    with socket.socket(fileno=fd) as pipe:
        try:
            if not rpc.endpoint():
                raise RuntimeError("missing Hub endpoint")
            meta=rpc.call("health")[0]
            hub=meta["hub"]
            if (hub["config"]!=pin or hub["policy"]!=role or hub["quarantined"]
                    or meta["perception_release"]["build"]!=os.environ["PERCEPTION_BUILD"]):
                raise RuntimeError("感知组件版本不匹配")
            capabilities={}
            if role=="production":
                import perception_pipeline as core
                manifest=meta["manifest"]
                for name,weights,modules in (
                    ("objects",[core.OBJECT_MODEL],["clip_evidence","clip_visual_corrections"]),
                    ("vectors",[core.SIGLIP],["perception_objects"]),
                    ("tsr",[core.SIGN_MODEL,core.WORLD,core.GROUND,core.SIGLIP,core.POSE],
                     ["perception_visual","frame_condition","frame_recall","perception_objects","perception_pose"]),
                    ("ground",[core.GROUND,core.POSE],["perception_visual","perception_pose"])):
                    assets=[manifest["artifacts"].get(k) for k in weights]
                    code=[manifest["code"].get(k) for k in modules+["perception_server","perception_rpc"]]
                    if all(assets) and all(code):
                        capabilities[name]=hashlib.sha256(json.dumps([assets,code,manifest["protocol"]],
                                                                    sort_keys=True).encode()).hexdigest()
            rpc.send(pipe,dict(identity=role+"@"+hub["builds"][role],capabilities=capabilities,
                               fusion_hub=pin if role=="production" and hub.get("frame_results") else None,
                               fusion_fast=os.getenv("PERCEPTION_FUSION_FAST_SHA256",""),
                               cooling=role=="experiment" and hub["vote_retry_after_s"]>0))
            encoder=None
            road=None
            detector=None
            signs=None
            sign_options=None
            while True:
                msg,arrays=rpc.receive(pipe)
                op=msg["op"]
                if op=="close":
                    return
                if role=="review" and op=="bump":
                    import perception_engine
                    frames=msg["params"]["frames"]
                    if not 1<=len(frames)<=6:
                        raise ValueError("无效减速带批次")
                    perception_engine.attach_bumps(frames)
                    rpc.send(pipe,dict(regions=[f["speed_bumps"] for f in frames]))
                    continue
                if role=="production" and op=="tsr":
                    import perception_engine
                    from PIL import Image
                    if len(arrays)!=1 or msg["params"]["contract"]!=tsr_mining.contract():
                        raise ValueError("TSR 客户端版本或批次不匹配")
                    options=msg["params"].get("options",{})
                    if signs is None:
                        if (set(options)-{"confidence","expand","condition","exclude","labels"}
                                or not .25<=options.get("confidence",.35)<=.95):
                            raise ValueError("无效标牌配置")
                        signs=tsr_mining.SignMiner(perception_engine,options)
                        sign_options=options
                    if options!=sign_options:
                        raise ValueError("标牌任务参数不一致")
                    cc=msg["params"].get("country","")
                    if cc and not signs.release:
                        raise RuntimeError("未绑定标牌国家版本")
                    audit=[] if msg["params"].get("audit") else None
                    hits=signs.match([Image.fromarray(arrays[0])],cc,audit=audit)[0]
                    reply=dict(hits=hits)
                    if audit is not None:
                        reply["back_evidence"]=audit[0] if audit and any(
                            h.get("decision")=="back" for h in audit[0]) else []
                    rpc.send(pipe,reply)
                    continue
                if role=="production" and op=="fusion_patches":
                    from PIL import Image
                    if len(arrays)!=1:
                        raise ValueError("单帧校验请求错误")
                    rpc.send(pipe,{},[rpc.describe([Image.fromarray(arrays[0])])[0]])
                    continue
                if role=="production" and op=="fusion_fast":
                    from perception_fusion import fast_operator
                    from PIL import Image
                    if len(arrays)!=1:
                        raise ValueError("单帧检测请求错误")
                    rpc.send(pipe,dict(hits=fast_operator(Image.fromarray(arrays[0]),msg["params"]["labels"],
                                                          rpc,core.WORLD_SMALL)))
                    continue
                if role=="production" and op=="road_pixels":
                    from clip_evidence import RoadVerifier
                    import numpy as np
                    if road is None:
                        road=RoadVerifier()
                    if not 1<=len(arrays)<=3:
                        raise ValueError("invalid mask batch")
                    sidewalk=[int(i) for i,n in road.names.items() if n.lower()=="sidewalk"]
                    masks=[np.where(np.isin(x,road.road),1,np.where(np.isin(x,sidewalk),2,0)).astype(np.uint8)
                           for x in road.semantic_masks(arrays)]
                    rpc.send(pipe,dict(shape=[360,640]),masks)
                    continue
                if role=="production" and op=="objects":
                    from clip_evidence import Detector
                    from clip_visual_corrections import inspect
                    if detector is None:
                        detector=Detector(batch=24)
                    hits=detector._detect(detector.obj,arrays,[0,1,2,3,5,6,7,9,11,14,15,16,17,18,19])
                    for im,objects in zip(arrays,hits):
                        h,w=im.shape[:2]
                        inspect(dict(height=h,width=w,objects=objects),im)
                        for d in objects:
                            d.pop("appearance",None)
                    rpc.send(pipe,dict(objects=hits))
                    continue
                if role=="production" and op in ("contrast","vectors","texts"):
                    import torch
                    from PIL import Image
                    from perception_objects import ObjectEncoder
                    if encoder is None:
                        encoder=ObjectEncoder({})
                    with torch.inference_mode():
                        norm=torch.nn.functional.normalize
                        if op=="vectors":
                            vision=encoder.features([Image.fromarray(a) for a in arrays]).float().cpu()
                            rpc.send(pipe,dict(features=norm(vision).tolist()))
                            continue
                        raw=encoder.proc(text=msg["params"]["phrases"],padding="max_length",return_tensors="pt")
                        text=encoder.model.get_text_features(**raw).float().cpu()
                        if op=="texts":
                            rpc.send(pipe,dict(features=norm(text).tolist()))
                            continue
                        vision=encoder.features([Image.fromarray(a) for a in arrays]).float().cpu()
                        rpc.send(pipe,dict(scores=(norm(vision)@norm(text).T).tolist()))
                    continue
                if op not in {"production":("ground","translate"),"experiment":("scene_vote",),"review":()}[role]:
                    raise ValueError("请求未授权")
                reply=rpc.call(op,arrays,**msg["params"])[0]
                rpc.send(pipe,{k:reply[k] for k in ("value","hits","votes") if k in reply})
        except Exception as exc:
            rpc.send(pipe,dict(error=str(exc)[:240]))


class Adapter:
    def __init__(self,pipe):
        self.pipe=pipe
        self.rpc=_rpc()
        handshake=self.receive()
        if handshake["cooling"]:
            raise GpuBusy("7B 冷却中，请稍后复核")
        self.identity=handshake["identity"]
        self.fusion_hub=handshake.get("fusion_hub")
        self.fusion_fast_pin=handshake.get("fusion_fast","")
        self.capabilities=handshake.get("capabilities",{})
        self.acquire=None
        self.phrases={}

    def receive(self):
        reply=self.rpc.receive(self.pipe)[0]
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply

    def call(self,op,images=(),**params):
        if self.acquire:
            self.acquire()
        self.rpc.send(self.pipe,dict(op=op,params=params),[np.asarray(im) for im in images])
        return self.receive()

    def signs(self,image,source_path="",country="",**options):
        cc=tsr_mining.tsr_country.country(source_path,country) if tsr_mining.tsr_country.active_pin() else ""
        return self.call("tsr",[image],contract=tsr_mining.contract(),country=cc,options=options)["hits"]

    def __call__(self,image,labels):
        for name,phrase in labels.items():
            if name not in self.phrases:
                self.phrases[name]=phrase if phrase.isascii() else self.call("translate",text=phrase)["value"]
        return self.call("ground",[image],labels={k:self.phrases[k] for k in labels},threshold=.25)["hits"]

    def road_pixels(self,images):
        if self.acquire:
            self.acquire()
        self.rpc.send(self.pipe,dict(op="road_pixels",params={}),images)
        reply,masks=self.rpc.receive(self.pipe)
        if "error" in reply:
            raise RuntimeError(reply["error"])
        if len(masks)!=len(images) or any(m.shape!=(360,640) for m in masks):
            raise RuntimeError("invalid road masks")
        return masks

    def fusion_features(self,image):
        vector=self.vectors([image])[0]
        if self.acquire:
            self.acquire()
        self.rpc.send(self.pipe,dict(op="fusion_patches",params={}),[np.asarray(image)])
        info,arrays=self.rpc.receive(self.pipe)
        if "error" in info or len(arrays)!=1:
            raise RuntimeError(info.get("error","缺少局部判别证据"))
        return vector,arrays[0]

    def fusion_fast(self,image,labels):
        return self.call("fusion_fast",[image],labels=self._fusion_prompts(labels))["hits"]

    def _fusion_prompts(self,labels):
        result={}
        for name,phrase in labels.items():
            if phrase.isascii():
                result[name]=phrase
            else:
                key=(name,phrase)
                if key not in self.phrases:
                    self.phrases[key]=self.call("translate",text=phrase)["value"]
                result[name]=self.phrases[key]
        return result

    def fusion_ground(self,image,labels):
        # Do not reuse per-query translations as the canonical cross-client prompt.
        return self.call("ground",[image],labels=self._fusion_prompts(labels),threshold=.25)["hits"]

    def objects(self,bgr):
        return self.call("objects",bgr)["objects"]

    def attach_bumps(self,frames):
        if not hasattr(self,"specialist"):
            raise RuntimeError("缺少减速带专项复核策略")
        for i in range(0,len(frames),6):
            group=frames[i:i+6]
            fields=("path","source_version","source_sha256","readable","index")
            regions=self.specialist.call("bump",frames=[{k:f[k] for k in fields} for f in group])["regions"]
            if len(regions)!=len(group):
                raise RuntimeError("减速带证据不完整")
            for f,region in zip(group,regions):
                if "review@"+region["build"]!=self.specialist.identity:
                    raise RuntimeError("减速带版本变化")
                f["speed_bumps"]=region

    def contrast(self,images,phrases):
        return self.call("contrast",images,phrases=phrases)["scores"]

    def vectors(self,images):
        return self.call("vectors",images)["features"]

    def texts(self,phrases):
        return self.call("texts",phrases=phrases)["features"]

    def vote(self,images,description,swap=False,semantic=True):
        return self.call("scene_vote",images,description=description,swap=swap,semantic=semantic)["votes"]


@contextmanager
def frame_signs(cfg):
    """Frame worker already holds both queue admission and the object GPU lease."""
    raw=Path(os.environ["SCENE_HUB_REGISTRY"]).read_bytes()
    pin=hashlib.sha256(raw).hexdigest()
    if pin!=cfg["tsr_hub"] or pin!=os.environ["SCENE_HUB_SHA256"]:
        raise RuntimeError("TSR 服务版本不匹配")
    options={k:cfg[k] for k in ("confidence","expand","labels","condition","exclude")}
    with _client_process(json.loads(raw)["profiles"]["production"],"production",pin) as adapter:
        class FrameSigns:
            def audited(self,images,paths):
                result=[]
                for im,path in zip(images,paths):
                    cc=tsr_mining.tsr_country.country(path,cfg.get("country",""))
                    response=adapter.call("tsr",[im],contract=tsr_mining.contract(),country=cc,
                                          audit=True,options=options)
                    result.append((response["hits"],response["back_evidence"]))
                return result

            def match_sources(self,images,paths):
                return [adapter.signs(im,source_path=path,country=cfg.get("country",""),**options)
                        for im,path in zip(images,paths)]
            def match(self,images):
                return [adapter.signs(im,**options) for im in images]
        yield FrameSigns()


@contextmanager
def bound_models(mode,bump=False):
    role={"ground":"production","vote":"experiment","raw":"production","hybrid":"production","indexed":"production"}[mode]
    if not os.getenv("SCENE_HUB_REGISTRY"):
        raise RuntimeError("未绑定模型服务，请先使用已有证据查询")
    import fcntl
    path=Path(os.environ["SCENE_HUB_REGISTRY"])
    raw=path.read_bytes()
    pin=hashlib.sha256(raw).hexdigest()
    if pin!=os.environ.get("SCENE_HUB_SHA256"):
        raise RuntimeError("感知注册表摘要不匹配")
    profiles=json.loads(raw)["profiles"]
    with open("/data/render_hybrid/.objtask.lock","r+") as lock:
        def acquire():
            try:
                fcntl.flock(lock,(fcntl.LOCK_SH if os.getenv("ADLOOP_MINING_SLOT") else fcntl.LOCK_EX)|fcntl.LOCK_NB)
            except BlockingIOError:
                raise GpuBusy("扫描或生产任务正在使用 GPU，请先使用已有证据查询")
        if mode!="indexed":
            acquire()
        with ExitStack() as stack:
            adapter=stack.enter_context(_client_process(profiles[role],role,pin,mode=="raw"))
            adapter.acquire=acquire
            if bump:
                adapter.specialist=stack.enter_context(_client_process(profiles["review"],"review",pin,mode=="raw"))
                adapter.specialist.acquire=acquire
                adapter.identity+="+"+adapter.specialist.identity
            yield adapter


@contextmanager
def _client_process(spec,role,pin,refresh=False):
    env={k:v for k,v in os.environ.items() if not k.startswith(
        ("PERCEPTION_","UE5_","FRAME_","PYTHONPATH","SCENE_"))}
    if role=="production":
        for config in (Path("/etc/ue5-perception.env"),Path(spec["tools"]).parent/"engine.env"):
            env.update(line.split("=",1) for line in config.read_text().splitlines()
                       if line and not line.startswith("#"))
    else:
        env.update(spec["env"])
    if env["PERCEPTION_BUILD"]!=spec["build"]:
        raise RuntimeError("客户端构建不匹配")
    env.update(PERCEPTION_REQUIRE_SERVICE="1",PERCEPTION_SOCKET=spec["socket"],
               SCENE_FORCE_INFERENCE="1" if refresh else "0",
               OPENBLAS_NUM_THREADS="1",HF_HUB_OFFLINE="1")
    a,b=socket.socketpair()
    with a,b:
        a.settimeout(130)
        proc=subprocess.Popen([sys.executable,"-B",str(Path(__file__).resolve()),str(b.fileno()),
                               role,pin,spec["tools"]],pass_fds=(b.fileno(),),cwd=spec["tools"],env=env)
        b.close()
        try:
            yield Adapter(a)
        finally:
            try:
                _rpc().send(a,dict(op="close"))
            except OSError:
                pass
            try:
                proc.wait(3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(5)


if __name__=="__main__":
    sys.path.insert(0,sys.argv[4])
    _client(int(sys.argv[1]),sys.argv[2],sys.argv[3])
