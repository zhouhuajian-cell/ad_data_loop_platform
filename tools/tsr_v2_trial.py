"""Isolated global V2 primary detector for explicit review jobs on the single-card queue."""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import subprocess
import time

WEIGHT="tsr_sign_global_v2.pt"
SHA256="a9cc596b2898ef8564a1796630b702336254accc714c3573db8568c3630a7c0e"
VERSION="tsr-global-v2-primary-1.0"


def free_mib():
    return tuple(map(int,subprocess.check_output(
        ["nvidia-smi","-i","0","--query-gpu=memory.free,memory.total","--format=csv,noheader,nounits"],
        timeout=5,text=True).strip().split(",")))


def validate(cfg,path):
    if (Path(path).name!=WEIGHT or cfg["detector"]!=WEIGHT or cfg["tsr_route"]["sha256"]!=SHA256
            or cfg["expand"] or cfg["reuse_tags"] or cfg["incremental"] or not cfg["validation_only"]
            or not cfg["road_sampling"] or cfg["mode"]!="object" or cfg.get("condition") or cfg.get("exclude")):
        raise ValueError("V2 复核任务版本或策略不匹配")
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=SHA256:
        raise ValueError("V2 检测权重已变化")


@contextmanager
def frame_signs(cfg):
    import perception_engine as engine
    import torch
    validate(cfg,engine.core.SIGN_MODEL)
    if engine.core.service_endpoint() or not torch.cuda.is_available():
        raise RuntimeError("V2 隔离复核需要独占队列和可用 GPU")
    free,total=free_mib()
    if free<3000:
        raise RuntimeError("显存余量不足，暂不加载 V2")
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(1050/total,0)
    primary=engine.traffic_sign_miner(cfg)
    class Trial:
        checked=0.
        def match(self,images):
            results=[]
            for image in images:
                if time.monotonic()-self.checked>2:
                    if free_mib()[0]<1700:
                        raise RuntimeError("GPU 安全余量不足，保留断点")
                    self.checked=time.monotonic()
                hits,=primary.match([image])
                if primary.primary.predictor.device.type!="cuda":
                    raise RuntimeError("V2 未在 GPU 上执行")
                if not results and not getattr(self,"logged",False):
                    print("V2 CUDA",WEIGHT,SHA256,"expand=False",flush=True)
                    self.logged=True
                for h in hits:
                    if h.get("expanded") or h.get("source")!=WEIGHT:
                        raise RuntimeError("V2 主检来源校验失败")
                    h["model_sha256"]=SHA256
                results.append(hits)
            return results
    yield Trial()
