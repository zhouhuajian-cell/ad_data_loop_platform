"""Shared release and model identities for perception consumers."""
import os

import hashlib
import json
from functools import lru_cache
from pathlib import Path

RELEASE = "perception-v5.7-rc1"
PROTOCOL = "perception-ipc-v3"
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
if os.getenv("TSR_COUNTRY_MANIFEST") or os.getenv("TSR_COUNTRY_SHA256"):
    if __package__:
        from . import tsr_country
    else:
        import tsr_country
    bundle = tsr_country.active_release()
    DETECTORS = DETECTORS | frozenset(tsr_country.selected(bundle,cc).detector(cc)[0]
                                       for cc in tsr_country.COUNTRIES if tsr_country.selected(bundle,cc))
ENCODERS = (SIGLIP, CLIP)
MASKS = (ROAD_MODEL, ROAD_PUBLIC)
TRAINING_COMPONENTS = ("incremental_models", "incremental_training", "assess_incremental")
COMPONENTS = (
    "road_feedback",
    "scene_language", "scene_search", "scene_adapter",
    "scene_quality", "scene_raw", "scene_clip_view", "scene_jobs",
    "scene_source","scene_assets","scene_indexed",
    "model_feedback",
    "perception_engine_release",
    "perception_acceptance", "perception_validation", "perception_feedback", "perception_learning",
    "gnd_mask_v2", "clip_ru_focus_publish", "clip_event_rules", "screen_timing",
    "frame_feedback", "perception_legacy", "sign_shape_vlm", "vlm_shape_pass", "clip_pilot",
    "gnd_ab_mask", "gnd_full_mask", "pipeline_gnd_model", "train_gnd_seg",
    "lidar_video_prepare", "audit_lidar_instance_depth", "clip_ru_visual_supplement_run",
    "perception_engine", "perception_specialists", "perception_pose", "lane_track", "road_markings",
    "perception_runtime", "check_perception_release",
    "delivery_export", "delivery_precheck", "batch_10clips", "gnd_task_runner", "quota_job_runner",
    "task_obj_runner", "tsr_queued_runner", "slots_prep_vlm", "perception_replay",
    "clip_lidar_evidence", "clip_traffic_rules", "clip_ru_event_audit", "lidar_depth_core",
    "clip_ten_rules", "clip_ru_geometry_supplement", "clip_ru_road_audit",
    "perception_objects", "perception_scenarios", "scene_mining", "scene_review", "scene_query", "scene_truck",
    "perception_bump", "bump_region", "bump_router",
    "bump_context", "bump_stream", "modular_bump", "bump_classifier", "source_frames",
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
    "clip_dimension_completion", "clip_weak_evidence", "clip_sensor_manifest", "tsr_engine", "tsr_mining", "tsr_cascade", "tsr_binary", "tsr_class_calibration", "tsr_rc4_rerank", "perception_fusion", "fusion_calibration", "perception_fastpath", "perception_distill", "fusion_clients", "tsr_v4", "tsr_v4_faces", "tsr_v4_edges", "tsr_v4_detail", "tsr_v4_triangle", "tsr_v4_backs", "tsr_rc3_classifier", "tsr_fusion", "tsr_rollout", "tsr_geometry", "tsr_country", "tsr_production", "tsr_acceptance", "tsr_sim_v2",
    "tsr_quota", "gnd_lane_delivery", "camera_acceptance", "run_tsr_detect_pool", "gnd_mask_4a",
    "clip_refresh", "clip_xml_objects", "clip_construction_vision", "clip_ru_crop_semantics",
    "clip_ru_visual_supplement", "frame_index_rank", "frame_reference_rank", "frame_tags",
)

# Client and server resolve the same immutable profile before accepting a job.
SPECIALISTS = ("UE5_LANE_FORK_WEIGHTS", "UE5_GND_HEADS", "UE5_GND_PALETTE", "UE5_GND_STYLE")
CAPABILITIES = {
    "scene_review": ("scene_vote",),
    "objects": ("detect", "names"), "embedding": ("image", "text"),
    "segmentation": ("mask_logits",), "visual": ("describe", "ground"),
    "pose": ("translate", "verify", "score"), "prompt": ("visual_prompt", "segment_prompt"),
    "speed_bump": ("bump_scores",), "lane_fork": ("fork_info", "fork_hits", "fork_heat", "fork_net"),
    "road_paint": ("paint_hits",), "marking_mask": ("marking_mask",),
    "sign_shape": ("sign_shape",), "clip_description": ("clip_description",),
}


def specialist_paths():
    root = Path(__file__).with_name("weights")
    paths = {k: os.getenv(k) for k in SPECIALISTS}
    paths["router"] = os.getenv("UE5_BUMP_ROUTER", str(root / "bump-router-1.1-rc3.pt"))
    paths["backbone"] = str(root / "yolo26n.pt")
    paths["bump_head"] = os.getenv("UE5_BUMP_HEAD")
    paths["road_feedback"] = os.getenv("UE5_ROAD_FEEDBACK")
    paths["world_text"] = str(root / "clip" / "ViT-B-32.pt")
    paths["unet"] = os.getenv("UE5_GND_UNET", "/data/train/gnd_runs/unet/best.pth")
    if os.getenv("PERCEPTION_LAB_MODELS"):
        for name in ("yoloe-11s-seg.pt", "sam2.1_t.pt"):
            paths[name] = str(Path(os.environ["PERCEPTION_LAB_MODELS"]) / name)
    if os.getenv("PERCEPTION_TRT_DIR"):
        for name in ("yolov8x.engine", "parity.json"):
            paths[name] = str(Path(os.environ["PERCEPTION_TRT_DIR"]) / name)
    return {k: str(Path(v).absolute()) for k,v in paths.items() if v}


def specialist_snapshot():
    result = {}
    for name, path in specialist_paths().items():
        identity = model_identity(path)
        digest = None
        if identity[1] and name in (*SPECIALISTS, "router", "backbone", "unet", "bump_head", "road_feedback"):
            digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        result[name] = dict(identity=identity, sha256=digest)
    return result


def checked_path(name):
    entry = manifest()["specialists"].get(name)
    path = specialist_paths().get(name)
    if not entry or not path or not entry["identity"][1] or model_identity(path) != entry["identity"]:
        raise RuntimeError("missing or changed perception asset: "+name)
    return path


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


def validate_profile():
    """Check optional model sets together; never advertise partial paint heads."""
    profile = manifest()["specialists"]
    if "road_feedback" in profile:
        from road_feedback import configured
        configured()
    if "bump_head" in profile:
        from bump_classifier import configured
        configured()
    if os.environ.get("UE5_GND_TRIAL") == "1" or any(k in profile for k in SPECIALISTS[1:]):
        for name in SPECIALISTS[:3]:
            checked_path(name)
    for name in profile:
        if name not in ("unet", "router", "backbone"):
            checked_path(name)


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


def scene_weights():
    if os.getenv("PERCEPTION_CHANNEL")=="production" or not os.getenv("UE5_SCENE_VLM"):
        raise RuntimeError("multi-frame review requires an isolated model profile")
    path=Path(os.environ["UE5_SCENE_VLM"]).resolve(strict=True)
    if not path.is_dir() or artifacts_for(path)!=manifest()["artifacts"].get("scene_vlm"):
        raise ValueError("scene model profile changed")
    return path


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
    if os.getenv("UE5_SCENE_VLM"):
        if os.getenv("PERCEPTION_CHANNEL")=="production":
            raise ValueError("candidate scene model cannot enter production")
        artifacts["scene_vlm"]=artifacts_for(Path(os.environ["UE5_SCENE_VLM"]).resolve(strict=True))
    weights = Path(__file__).with_name("weights")
    router = os.getenv("UE5_BUMP_ROUTER", str(weights / "bump-router-1.1-rc3.pt"))
    artifacts["bump_router"] = [model_identity(p) for p in (router, weights / "yolo26n.pt") if p]
    return dict(release=RELEASE, protocol=PROTOCOL, schema=RESULT_SCHEMA, code=code,
                specialists=specialist_snapshot(), capabilities={k:list(v) for k,v in CAPABILITIES.items()},
                registry=models, artifacts=artifacts)


@lru_cache(maxsize=1)
def release_id():
    value = hashlib.sha256(json.dumps(manifest(),sort_keys=True).encode()).hexdigest()
    if os.getenv("PERCEPTION_BUILD",value) != value:
        raise RuntimeError("unexpected perception build")
    return value


def release_record(stage, *models):
    return dict(release=RELEASE, stage=stage, build=release_id(), schema=RESULT_SCHEMA, protocol=PROTOCOL,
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
