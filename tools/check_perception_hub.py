"""Validate IPC identity, negative routing and shared model parity on a live hub."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
import socket
import sys
import numpy as np


def validate_states(states, digest, runtime=None):
    if len({s["pid"] for s in states})!=1:
        raise RuntimeError("multiple schedulers")
    for state in states:
        if state["config"]!=digest or state["quarantined"]:
            raise ValueError("unhealthy or unpinned registry")
        if runtime is not None:
            if "road" in state["builds"] and runtime["road_mining_runtime"]["build"]!=state["builds"]["road"]:
                raise ValueError("road review build mismatch")
            hub=runtime["perception_runtime"]["hub"]
            if (hub["registry_sha256"]!=digest or hub["version"]!=state["version"]
                or runtime["versions"]["perception_hub"]!=state["version"]
                or {k:v["build"] for k,v in hub["profiles"].items()}!=state["builds"]
                or runtime["perception_runtime"]["build"]!=state["builds"]["production"]
                or runtime["bump_review_runtime"]["build"]!=state["builds"]["review"]):
                raise ValueError("platform and live engine differ")


def check(registry,smoke=False,platform=None):
    raw=Path(registry).read_bytes()
    cfg=json.loads(raw)
    profiles=cfg["profiles"]
    sys.path.insert(0,profiles["production"]["tools"])
    import perception_rpc as rpc

    def request(role,op,params=None,arrays=(),wrong=False,deny=False):
        spec=profiles[role]
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
            s.settimeout(100)
            s.connect(spec["socket"])
            rpc.send(s,dict(op=op,build="invalid" if wrong else spec["build"],params=params or {}),arrays)
            info,parts=rpc.receive(s)
        if deny:
            reason = "builds differ" if wrong else "not admitted"
            if reason not in info.get("error",""):
                raise ValueError("policy guard failed: "+role)
            return
        if info.get("error"):
            raise ValueError(info["error"])
        record=info["perception_release"]
        if record["build"]!=spec["build"] or record["policy"]!=role:
            raise ValueError("incorrect policy result")
        return info,parts

    def health(role):
        info=request(role,"health")[0]
        status=info["hub"]
        if status["policy"]!=role or status["builds"]!={k:v["build"] for k,v in profiles.items()}:
            raise ValueError("incomplete registry")
        return status

    with ThreadPoolExecutor(max_workers=3) as pool:
        states=list(pool.map(health,profiles))
    validate_states(states,hashlib.sha256(raw).hexdigest(),
                    json.loads(Path(platform).read_bytes()) if platform else None)
    for role in profiles:
        request(role,"health",wrong=True,deny=True)
        request(role,"detect" if role=="experiment" else "scene_vote",deny=True)
    if smoke:
        batch=np.random.default_rng(117).integers(0,256,(1,3,384,384),np.uint8)
        def embedding(role):
            return request(role,"image",dict(keys=["pixel_values"],name="google/siglip-so400m-patch14-384"),[batch])[1][0]
        with ThreadPoolExecutor(max_workers=3) as pool:
            vectors=list(pool.map(embedding,profiles))
        if any(not np.array_equal(vectors[0],v) or not np.isfinite(v).all() for v in vectors):
            raise ValueError("encoder policy mismatch")
        arr=np.zeros((2,160,224,3),np.uint8)
        results=[request(role,"bump_scores",arrays=[arr]) for role in ("production","review","road") if role in profiles]
        if any(results[0][0]["digest"]!=r[0]["digest"]
               or not np.array_equal(results[0][1][0],r[1][0]) for r in results[1:]):
            raise ValueError("router policy mismatch")
    return health("production")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("registry",type=Path)
    parser.add_argument("--smoke",action="store_true")
    parser.add_argument("--platform",type=Path)
    args=parser.parse_args()
    print(json.dumps(check(args.registry,args.smoke,args.platform)))

