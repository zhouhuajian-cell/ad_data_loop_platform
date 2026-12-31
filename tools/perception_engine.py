"""Public API of the perception engine.

Model state belongs to the inference server. Association, decisions and source
validation use job-scoped data in this SDK. Offline tools can run the same
operators without a socket. A configured service never falls back on failure.
"""
import os
from pathlib import Path
from threading import RLock

if __package__:
    from . import perception_pipeline as core, perception_rpc as rpc
    from .perception_scenarios import SCENES, candidates, contextual, query_tracks, verify_scene
else:
    import perception_pipeline as core
    import perception_rpc as rpc
    from perception_scenarios import SCENES, candidates, contextual, query_tracks, verify_scene

_world_lock = RLock()


def runtime_info():
    """Release and configured capabilities only, without issuing a GPU request."""
    assets = core.manifest()["specialists"]
    return dict(core.release_record("dashboard"), service_configured=bool(core.service_endpoint()),
                operations=core.manifest()["capabilities"],
                configured_assets=sorted(k for k,v in assets.items() if v["identity"][1]))


def local_world(weight, prompts):
    """Ultralytics resolves its offline text encoder relative to cwd."""
    from ultralytics import YOLO
    if weight not in (core.WORLD, core.WORLD_SMALL):
        raise ValueError("unknown open-vocabulary detector")
    os.environ.setdefault("YOLO_OFFLINE", "1")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    with _world_lock:
        root = Path(core.checked_path("world_text")).parents[2]
        previous = os.getcwd()
        try:
            os.chdir(root)
            model = YOLO(weight)
            model.set_classes(list(prompts))
            return model
        finally:
            os.chdir(previous)


def load_country_head(release,cc):
    import torch
    if __package__:
        from .tsr_country import checked
    else:
        from tsr_country import checked
    path=checked(release.root,release.data["routes"][cc]["head"])
    return torch.load(path,map_location="cpu",weights_only=True)


def local_face_encoder(path,device):
    from transformers import AutoModel
    return AutoModel.from_pretrained(str(path),local_files_only=True,use_safetensors=True).eval().to(device)


def country_dino(release):
    from transformers import AutoImageProcessor,AutoModel
    path=release.data["backbones"][1]
    return (AutoImageProcessor.from_pretrained(path,local_files_only=True),
            AutoModel.from_pretrained(path,local_files_only=True).cpu().eval())


def country_signs(source, images, cfg=None):
    miner=traffic_sign_miner(cfg)
    return miner.match_sources(images,source)


def simulate_country_sign(*args,**kwargs):
    if __package__:
        from .tsr_production import produce
    else:
        from tsr_production import produce
    return produce(*args,**kwargs)


def offline_sign_candidate(weight, expected_sha):
    """Trusted validation runners only. Keep all production and country pins unchanged."""
    import sys
    if __package__:
        from .tsr_v3 import OfflineSigns
    else:
        from tsr_v3 import OfflineSigns
    return OfflineSigns(sys.modules[__name__], weight, expected_sha)


def offline_v4_signs(release):
    """Replay the same pinned V4 sign pipeline without publishing routes or changing fine heads."""
    if core.service_endpoint() or not release.evaluation:
        raise ValueError("offline V4 evaluation requires an isolated process")
    if __package__:
        from .tsr_v4 import Signs
    else:
        from tsr_v4 import Signs
    paths={release.detector(cc) for cc in release.data["routes"]}
    if len(paths)!=1 or any(r["detector"]!="v4" for r in release.data["routes"].values()):
        raise ValueError("inconsistent V4 package")
    weight,_=paths.pop()
    return Signs.from_release(release,detector(weight),device="cuda")


def distillation_loss(student,teacher):
    """Training-only. The student owns its vocabulary and supervised criterion."""
    if __package__:
        from .perception_distill import Distill
    else:
        from perception_distill import Distill
    names=[student.names[i] for i in range(len(student.names))]
    return Distill(student.init_criterion(),teacher,names)


def fusion_contract():
    if __package__:
        from .perception_fusion import contract
    else:
        from perception_fusion import contract
    return contract()


def _calibrated_verifier(pin,adapter):
    if not pin.get("calibration"):
        return None
    import os
    if __package__:
        from . import fusion_calibration as fc
        from .tsr_country import digest
    else:
        import fusion_calibration as fc
        from tsr_country import digest
    model=fc.load(os.environ["PERCEPTION_FUSION_CALIBRATION"],pin["calibration"])
    if core.SIGLIP!="google/siglip-so400m-patch14-384":
        raise RuntimeError("unexpected fusion image encoder")
    weights=[Path(r[0]) for r in core.artifacts_for(core.DINO) if Path(r[0]).name=="model.safetensors"]
    if len(weights)!=1 or digest(weights[0])!=model["dino"]:
        raise RuntimeError("unverified fusion patch encoder")
    if adapter is not None:
        return fc.Verifier(model,adapter.fusion_features)
    from perception_objects import ObjectEncoder
    encoder=ObjectEncoder({})
    def extract(image):
        return encoder.features([image])[0].float().cpu().numpy(),rpc.describe([image])[0]
    return fc.Verifier(model,extract)


def shared_fusion(pin,adapter=None):
    """Bind one per-task state machine to the existing, version-checked Hub."""
    if __package__:
        from .perception_fusion import Fusion, validate, GROUND_CUT, fast_operator
    else:
        from perception_fusion import Fusion, validate, GROUND_CUT, fast_operator
    validate(pin)
    if not pin:
        return None
    if adapter is not None:
        if (getattr(adapter,"fusion_hub",None)!=pin["hub"] or
                getattr(adapter,"fusion_fast_pin","")!=pin["fast"]):
            raise RuntimeError("Clip 融合调用缺少匹配的统一感知服务或共享缓存")
        return Fusion(adapter.fusion_ground,adapter.fusion_fast,_calibrated_verifier(pin,adapter))
    if not core.service_endpoint():
        raise RuntimeError("通用融合只支持统一感知服务")
    hub=rpc.call("health")[0]["hub"]
    if hub.get("config")!=pin["hub"] or hub.get("policy")!="production" or not hub.get("frame_results") or hub.get("quarantined"):
        raise RuntimeError("未绑定匹配的生产感知服务和共享推理缓存")
    def supplemental(image,labels):
        import numpy as np
        return rpc.call("ground",[np.asarray(image)],labels=labels,threshold=GROUND_CUT)[0]["hits"]
    return Fusion(supplemental,lambda im,labels:fast_operator(im,labels,rpc,core.WORLD_SMALL),
                  _calibrated_verifier(pin,None))


def binary_signs(hits,vectors,params):
    """First stage for isolated TSR candidates. Neither consumes nor emits a fine class decision."""
    if __package__:
        from .tsr_binary import split
    else:
        from tsr_binary import split
    return split(hits,vectors,params)


def sign_front_evidence(frames, encoder, params):
    """Extract class-independent face evidence for RC8 calibration and replay."""
    if __package__:
        from .tsr_rc8 import attach
    else:
        from tsr_rc8 import attach
    return attach(frames, encoder, params)


def recover_sign_fronts(hits, policy, identity):
    """Isolated RC8 decisions. Production model routing is unchanged."""
    if __package__:
        from .tsr_rc8 import select
    else:
        from tsr_rc8 import select
    return select(hits, policy, identity)


def calibrated_signs(hits,policy):
    """Version-bound offline proposal routing. Never selected by production defaults."""
    if __package__:
        from .tsr_class_calibration import select
    else:
        from tsr_class_calibration import select
    if policy.get("diagnostic_only") is not True or policy.get("approved")!=[]:
        raise ValueError("expected diagnostic sign policy")
    return select(hits,policy)


def traffic_sign_cascade(small, teacher, version, identity):
    """Per-stream experimental cascade. Never overrides the signed production miner."""
    if __package__:
        from .tsr_cascade import Cascade
    else:
        from tsr_cascade import Cascade
    return Cascade(small, teacher, version, identity)


def traffic_sign_miner(cfg=None):
    import sys
    if __package__:
        from .tsr_mining import SignMiner
    else:
        from tsr_mining import SignMiner
    return SignMiner(sys.modules[__name__], cfg)


def detector(weight, prompts=None):
    weight = str(weight)
    if prompts and not core.service_endpoint():
        return local_world(weight, prompts)
    return rpc.detector(weight, prompts)


def load_static_model(prompts, weight=core.WORLD):
    model = detector(weight, prompts)
    return model, {int(k): str(v) for k,v in model.names.items()}


def encoder(name, device, dtype):
    if name not in core.ENCODERS:
        raise ValueError("unregistered image encoder")
    if core.service_endpoint():
        return rpc.RemoteEncoder(name)
    from transformers import SiglipModel, CLIPModel
    cls = SiglipModel if name == core.SIGLIP else CLIPModel
    return cls.from_pretrained(name, local_files_only=True, torch_dtype=dtype).to(device).eval()


def scene_judge(model_path=None):
    root=core.scene_weights()
    if model_path is not None and Path(model_path).resolve()!=root:
        raise ValueError("wrong registered scene model")
    if core.service_endpoint():
        def vote(images,description,swap=False,semantic=False):
            import numpy as np
            result,_=rpc.call("scene_vote",[np.asarray(im) for im in images],description=description,swap=swap,semantic=semantic)
            return result["votes"]
    else:
        if __package__:
            from .perception_pose import MultiFrameJudge
        else:
            from perception_pose import MultiFrameJudge
        vote=MultiFrameJudge(root).vote
    return str(root)+":nf4:bf16:visual_native@"+core.release_id(),vote


def verifier():
    if core.service_endpoint():
        return rpc.RemotePose()
    from perception_pose import PoseVerifier
    return PoseVerifier()


def mask_model(name, device, dtype=None):
    return rpc.mask_model(name, device, dtype)


def describe(images, device="cpu"):
    if not core.service_endpoint():
        from perception_visual import shared
        return shared(device).describe(images)
    return rpc.describe(images)


def ground(image, labels, threshold=.35, device="cpu"):
    from perception_visual import ground as run
    return run(image, labels, threshold, device)


def lane_fork():
    if core.service_endpoint():
        from perception_specialists import fork_client
        return fork_client()
    from perception_lane_fork import ForkDetector
    return ForkDetector()


def road_paint(labels):
    if core.service_endpoint():
        from perception_specialists import PaintClient
        return PaintClient(labels)
    from perception_gnd import RoadPaint
    return RoadPaint(labels)


def _predict(op, arrays):
    if core.service_endpoint():
        return rpc.call(op, arrays)
    from perception_server import Engine
    import torch
    with _world_lock:
        if not hasattr(_predict, "engine"):
            _predict.engine = Engine(0 if torch.cuda.is_available() else "cpu")
        return _predict.engine.run(op, {}, arrays)


def release_visual():
    """Never evict another worker's models."""
    with _world_lock:
        if hasattr(_predict, "engine"):
            del _predict.engine


def marking_mask(bgr, size=(512, 288)):
    import cv2
    import numpy as np
    small = cv2.resize(bgr, size, interpolation=cv2.INTER_AREA)
    _, masks = _predict("marking_mask", [small])
    if len(masks) != 1 or masks[0].shape != small.shape[:2] or masks[0].dtype != np.uint8:
        raise ValueError("invalid marking result")
    return cv2.resize(masks[0], bgr.shape[1::-1], interpolation=cv2.INTER_NEAREST)


def sign_shapes(crops, batch_size=1):
    results = []
    step = max(1, min(rpc.MAX_BATCH, batch_size))
    for i in range(0, len(crops), step):
        batch = crops[i:i+step]
        labels = _predict("sign_shape", batch)[0]["labels"]
        if len(labels) != len(batch):
            raise ValueError("missing sign classifications")
        results.extend(map(tuple, labels))
    return results


def clip_description(images):
    import numpy as np
    return _predict("clip_description", [np.asarray(im.convert("RGB")) for im in images])[0]["value"]


def bump_scores(windows):
    import numpy as np
    info, outputs = rpc.call("bump_scores", [windows])
    if (len(outputs) != 1 or outputs[0].shape != (len(windows), 3)
            or not np.isfinite(outputs[0]).all()
            or info.get("digest") != core.manifest()["specialists"]["router"]["sha256"]):
        raise ValueError("invalid speed bump router response")
    return outputs[0]


def verify_road(matcher, images, metadata, rows):
    from perception_bump import verify
    return verify(matcher, images, metadata, rows)


def attach_bumps(frames):
    from perception_bump import attach
    return attach(frames)


def lidar_events(source, detection, summary=None):
    from clip_lidar_events import analyze
    return analyze(source, detection, summary)


def fuse_context(summary, context, verified, manual):
    from clip_context_fusion import fuse
    return fuse(summary, context, verified, manual)


def adjudicate(summary, context, verified, manual):
    from clip_context_fusion import adjudicate as resolve
    return resolve(summary, context, verified, manual)


def __getattr__(name):
    # Avoid importing Clip queues, databases or large models at engine startup.
    import importlib
    modules = {
        "scene_assets": ("asset_evidence",),
        "scene_language": ("plan_scene", "language_events"),
        "scene_quality": ("choose", "apply_vote"),
        "scene_search": ("search_page",),
        "scene_truck": ("truck_event",),
        "scene_mining": ("SceneIndex", "mine_events", "select_events"),
        "scene_review": ("review_event", "review_queue", "MultiFrameJudge", "feedback_request"),
        "production_perception": ("frame_evidence_lookup", "frame_reference", "protected_regions",
                                  "prepare_task", "sign_candidates", "verify_task_evidence"),
        "clip_evidence": ("Detector", "RoadVerifier", "ContextVerifier", "summarize",
                          "inspect_context", "merge_context_geometry"),
        "perception_objects": ("ObjectEncoder", "LABELS", "MODEL", "read_image"),
        "perception_visual": ("corroborate", "observe", "enabled", "output_evidence"),
        "frame_feedback": ("fit_feedback",),
        "perception_learning": ("disagreements",),
        "clip_construction_vision": ("verify",),
        "clip_production_rules": ("Recovery",),
        "frame_condition": ("ConditionMatcher",),
        "frame_fusion": ("build",),
        "perception_prompt": ("source_box",),
        "clip_dimension_completion": ("recover", "finish"),
        "clip_lidar_events": ("metadata_support",),
    }
    for module, exports in modules.items():
        if name in exports:
            path = "."+module if __package__ else module
            return getattr(importlib.import_module(path, package=__package__), name)
    raise AttributeError(name)
