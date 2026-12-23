"""Shared release and model identities for perception consumers."""
import os

import hashlib
import json
from functools import lru_cache
from pathlib import Path

RELEASE = "perception-v5.1-rc2"
PROTOCOL = "perception-ipc-v2"
RESULT_SCHEMA = "xyxy-pixels-confidence-class-v1"
WORLD = "/opt/ad_mining/yolov8l-worldv2.pt"
WORLD_SMALL = "/opt/ad_mining/yolov8s-worldv2.pt"
LANE_MODELS = ("/opt/ad_mining/lane_obj_v2.pt", "/opt/ad_mining/lane_obj_v1.pt")
ROAD_MODEL = "/data/models/mask2former_mapillary"
ROAD_PUBLIC = "facebook/mask2former-swin-large-mapillary-vistas-semantic"
SIGLIP = "google/siglip-so400m-patch14-384"
CLIP = "openai/clip-vit-large-patch14"
POSE = "Qwen/Qwen2-VL-2B-Instruct"
GROUND = "IDEA-Research/grounding-dino-tiny"
DINO = os.environ.get("FRAME_DINO_PATH","facebook/dinov2-small")
OBJECT_MODEL = "/opt/ad_mining/yolov8x.pt"
SIGN_MODEL = "/opt/ad_mining/tsr_sign.pt"
SIGN_FALLBACK = "/opt/ad_mining/traffic-signs.pt"


DETECTORS = frozenset((*LANE_MODELS, OBJECT_MODEL, SIGN_MODEL, SIGN_FALLBACK, WORLD, WORLD_SMALL))
ENCODERS = (SIGLIP, CLIP)
MASKS = (ROAD_MODEL, ROAD_PUBLIC)
COMPONENTS = (
    "perception_objects", "perception_scenarios", "perception_bump", "bump_region", "bump_router",
    "bump_context", "bump_stream", "modular_bump", "source_frames",
    "perception_pipeline", "perception_rpc", "perception_server", "perception_visual",
    "perception_schedule", "perception_features", "perception_prompt", "perception_trt",
    "frame_screen", "frame_condition", "frame_fusion", "frame_supplement", "road_evidence",
    "clip_evidence", "clip_production_rules", "clip_sign_panels", "clip_static_obstacle_worker",
    "production_perception", "tsr_clean", "replace_sign", "render_obj_task", "gnd_clip_world",
    "gnd_layout", "gnd_layout_qc", "gnd_taxonomy", "perception_gnd", "lane_instances",
    "lane_transitions", "lane_paint", "lane_color_bands", "lane_multitask", "lane_net", "lane_structure",
    "quality_contract", "auto_qc", "pipeline_sim", "batch_walk", "clip_review_worker",
    "frame_context", "frame_zero_shot", "clip_context_fusion", "clip_lidar_events",
    "frame_recall", "frame_road_objects", "frame_spatial", "clip_flow", "clip_visual_corrections",
    "clip_dimension_completion", "clip_weak_evidence", "clip_sensor_manifest", "tsr_engine",
    "tsr_quota", "gnd_lane_delivery", "camera_acceptance", "run_tsr_detect_pool", "gnd_mask_4a",
    "clip_refresh", "clip_xml_objects", "clip_construction_vision", "clip_ru_crop_semantics",
    "clip_ru_visual_supplement", "frame_index_rank", "frame_reference_rank", "frame_tags",
)


def model_identity(path):
    try:
        stat = os.stat(path)
        return [str(path), stat.st_size, stat.st_mtime_ns]
    except OSError:
        return [str(path), None, None]


def service_endpoint():
    path = os.getenv("PERCEPTION_SOCKET", "")
    if not path and os.getenv("PERCEPTION_REQUIRE_SERVICE")=="1":
        raise RuntimeError("shared perception service required")
    return path


def artifacts_for(name):
    path = Path(name)
    if not path.is_absolute():
        home = Path(os.getenv("HF_HOME",str(Path.home()/".cache"/"huggingface")))
        hub = Path(os.getenv("HF_HUB_CACHE",os.getenv("HUGGINGFACE_HUB_CACHE",str(home/"hub"))))
        cache = hub/("models--"+name.replace("/","--"))
        ref = cache/"refs"/"main"
        path = cache/"snapshots"
        if ref.is_file():
            path = path/ref.read_text().strip()
    if not path.is_dir():
        return [model_identity(path)]
    return [model_identity(p) for p in sorted(path.rglob("*")) if p.is_file()
            and p.suffix in (".safetensors",".bin",".pt",".json",".model",".txt")]


@lru_cache(maxsize=1)
def manifest():
    """Snapshot once at worker startup. A release is immutable for its lifetime."""
    code = {}
    for name in COMPONENTS:
        p = Path(__file__).with_name(name+".py")
        code[name] = hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() if p.is_file() else None
    taxonomy = Path(__file__).resolve().parents[1] / "docs" / "gnd_cn_taxonomy.csv"
    code["gnd_cn_taxonomy.csv"] = hashlib.sha256(taxonomy.read_bytes().replace(b"\r\n",b"\n")).hexdigest() if taxonomy.is_file() else None
    models = sorted(DETECTORS | set(ENCODERS + MASKS + (POSE, GROUND, DINO)))
    artifacts = {name:artifacts_for(name) for name in models}
    weights = Path(__file__).with_name("weights")
    router = os.getenv("UE5_BUMP_ROUTER", str(weights / "bump-router-1.1-rc3.pt"))
    artifacts["bump_router"] = [model_identity(p) for p in (router, weights / "yolo26n.pt") if p]
    return dict(release=RELEASE, protocol=PROTOCOL, schema=RESULT_SCHEMA, code=code,
                registry=models, artifacts=artifacts)


@lru_cache(maxsize=1)
def release_id():
    value = hashlib.sha256(json.dumps(manifest(),sort_keys=True).encode()).hexdigest()
    if os.getenv("PERCEPTION_BUILD",value) != value:
        raise RuntimeError("unexpected perception build")
    return value


def release_record(stage, *models):
    return dict(release=RELEASE, stage=stage, build=release_id(), schema=RESULT_SCHEMA,
                models=[model_identity(path) for path in models if path])


def check_release(record):
    if not isinstance(record,dict) or record.get("build") != release_id() or record.get("release") != RELEASE:
        raise ValueError("perception release mismatch")


if __name__ == "__main__":
    print(json.dumps(dict(manifest(), build=release_id()), sort_keys=True, indent=2))


def border_person(box, score, width, height):
    x1, y1, x2, y2 = box
    return bool(score < .75 and width and height and y1 >= .68 and y2 >= .97
                and (x1 <= .02 or x2 >= .98) and (x2-x1)*width >= 1.35*(y2-y1)*height)


def valid_detection(d):
    import math
    try:
        x,y,r,b=d["box"]
        return (bool(d.get("label")) and not d.get("visual_rejection") and 0<=x<r<=1 and 0<=y<b<=1
                and 0<=d["score"]<=1 and all(math.isfinite(v) for v in (x,y,r,b)))
    except (ValueError,KeyError,TypeError):
        return False


def resolve_overlaps(detections, overlap, exclusive=False):
    """Keep actual observed geometry. Do not count a duplicate as new evidence."""
    result=[]
    for det in sorted(filter(valid_detection,detections),key=lambda d:-d["score"]):
        match=next((prev for prev in result if (exclusive or prev["label"]==det["label"])
                    and overlap(prev["box"],det["box"])>=.78),None)
        if match is None:
            result.append(dict(det))
        elif det["label"]!=match["label"]:
            match.setdefault("alternatives",[]).append(dict(label=det["label"],score=det["score"]))
            if match["score"]-det["score"]<.08:
                match["ambiguous"]=True
    return result


def representatives(tracks):
    """Select one observed box per track and apparent size band; never interpolate."""
    out=[]
    for tid,track in enumerate(tracks):
        if len({d["frame"] for d in track})<3:
            continue
        best={}
        for det in track:
            x,y,r,b=det["box"]
            if min(x,y,1-r,1-b)<.002 or det.get("ambiguous"):
                continue
            h=b-y
            band="small" if h<.035 else "medium" if h<.10 else "large"
            if band not in best or best[band]["score"]<det["score"]:
                best[band]=det
        for band,d in best.items():
            out.append(dict(track=tid,band=band,frame=d["frame"],label=d["label"],box=d["box"],score=d["score"]))
    return out
