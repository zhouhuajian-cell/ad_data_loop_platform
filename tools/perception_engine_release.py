"""Engine-only production releases preserve an approved site's inference contract."""
import hashlib
import os
from pathlib import Path

import perception_pipeline as core
from perception_validation import digest, read_json


POLICIES = (
    "frame_screen", "frame_condition", "frame_fusion", "frame_recall", "road_evidence",
    "perception_schedule", "perception_visual", "bump_stream", "bump_router", "bump_context",
    "modular_bump", "frame_road_objects", "clip_evidence", "clip_static_obstacle_worker",
    "tsr_clean", "replace_sign", "pipeline_sim", "auto_qc", "quality_contract", "gnd_clip_world",
    "gnd_mask_4a", "run_tsr_detect_pool", "clip_production_rules", "clip_context_fusion",
)
MINIMUM = {"bump": 74, "sign": 300, "object": 40, "mask": 3, "embedding": 1}


def checksum(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(4 << 20), b""):
            h.update(block)
    return h.hexdigest()


def policy_snapshot(directory):
    result = {}
    for name in POLICIES:
        data = (Path(directory)/(name+".py")).read_bytes().replace(b"\r\n", b"\n")
        if name == "frame_screen":
            # Only the protocol name in job metadata changes at cutover.
            data = data.replace(b'cfg["inference_service"]="perception-ipc-v1"',
                                b'cfg["inference_service"]="perception-ipc-v3"')
        result[name] = hashlib.sha256(data).hexdigest()
    return result


def weights_snapshot():
    snapshot = core.manifest()
    paths = {path for files in snapshot["artifacts"].values() for path,size,_ in files if size}
    paths.update(v["identity"][0] for v in snapshot["specialists"].values() if v["identity"][1])
    return {p: checksum(p) for p in sorted(paths)}


def parity(reference, current):
    if set(reference) != set(MINIMUM) or set(current) != set(MINIMUM):
        raise ValueError("incomplete engine regression suites")
    results = {}
    for name, minimum in MINIMUM.items():
        old, new = reference[name], current[name]
        if not isinstance(old,dict) or len(old)<minimum or digest(old)!=digest(new):
            raise ValueError("engine regression: "+name)
        if name in ("object","sign") and not any(old.values()):
            raise ValueError("no positive reference: "+name)
        if name=="bump" and (set(v[0] for v in old.values())!={0,1} or not any(v[1] for v in old.values())):
            raise ValueError("incomplete reviewed bump cases")
        results[name] = dict(samples=len(old),sha256=digest(old))
    return results


def check(build):
    """An engine permit can never authorize a replacement weight or a policy edit."""
    permit = read_json(os.environ["PERCEPTION_ENGINE_PERMIT"])
    if (digest(permit)!=os.environ["PERCEPTION_ENGINE_PERMIT_SHA256"]
            or permit["build"]!=build or permit["kind"]!="engine-only"
            or not permit["model_release"] or permit["shadow_enabled"] is not False):
        raise ValueError("engine permit mismatch")
    if any(os.getenv(k) for k in ("UE5_GND_TRIAL","PERCEPTION_TRT_DIR",
                                  "PERCEPTION_LAB_MODELS","PERCEPTION_SHADOW_HEAD",
                                  "PERCEPTION_LEARNING_MODEL",*core.SPECIALISTS)):
        raise ValueError("experimental model in stable engine profile")
    baseline=read_json(permit["contract"])
    if digest(baseline)!=os.environ["PERCEPTION_STABLE_CONTRACT_SHA256"]:
        raise ValueError("baseline inference contract mismatch")
    if (baseline["model_release"]!=permit["model_release"]
            or baseline["policies"]!=policy_snapshot(permit["policy_directory"])
            or baseline["weights"]!=weights_snapshot()):
        raise ValueError("weight or decision policy changed; full model acceptance required")
    reference=read_json(permit["reference"])
    if (digest(reference)!=baseline["reference_sha256"] or
            parity(reference,read_json(permit["replay"]))!=permit["parity"]):
        raise ValueError("engine replay evidence changed")
