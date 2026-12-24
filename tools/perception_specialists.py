"""Stateless specialist operations. Only pixels and predictions cross IPC."""
import copy
import json
import numpy as np
from PIL import Image

if __package__:
    from . import perception_pipeline as core, perception_rpc as rpc
else:
    import perception_pipeline as core
    import perception_rpc as rpc

OPS = frozenset(op for key in ("speed_bump", "lane_fork", "road_paint", "scene_review")
                for op in core.CAPABILITIES[key])


def _pixels(arrays):
    if len(arrays) != 1:
        raise ValueError("expected one RGB image")
    a = arrays[0]
    if a.dtype != np.uint8 or a.ndim != 3 or a.shape[2] != 3 or min(a.shape[:2]) < 2:
        raise ValueError("invalid RGB image")
    return Image.fromarray(a)


def _hits(row):
    # Some OpenCV-derived scalars are numpy types. Do not send tensors as JSON.
    return json.loads(json.dumps(row, allow_nan=False, default=lambda v: v.item()))


def run(engine, op, params, arrays):
    """Resolve weights from the service profile, never from request parameters."""
    if op=="scene_vote":
        text=params.get("description")
        swap=params.get("swap",False)
        semantic=params.get("semantic",False)
        if (set(params)-{"description","swap","semantic"} or type(semantic)!=bool or type(swap)!=bool or not isinstance(text,str) or not 1<=len(text)<=512
                or not 3<=len(arrays)<=5):
            raise ValueError("invalid multi-frame request")
        views=[_pixels([a]) for a in arrays]
        if any(max(im.size)>768 for im in views):
            raise ValueError("oversized review image")
        from perception_pose import MultiFrameJudge
        path=core.scene_weights()
        model=engine.load(("scene_vote",path),lambda:MultiFrameJudge(path))
        return dict(votes=model.vote(views,text,swap,semantic)),[]
    if set(params) - ({"labels"} if op == "paint_hits" else set()):
        raise ValueError("unexpected specialist options")
    if op == "bump_scores":
        import torch
        from bump_router import Router
        if (len(arrays) != 1 or arrays[0].dtype != np.uint8 or arrays[0].ndim != 4
                or arrays[0].shape[1:] != (160, 224, 3) or not 1 <= len(arrays[0]) <= 64):
            raise ValueError("invalid bump windows")
        path = core.checked_path("router")
        core.checked_path("backbone")
        model = engine.load(("bump_scores", path), lambda: Router(path))
        with torch.inference_mode():
            scores = model.net(torch.from_numpy(arrays[0])).numpy()
        return dict(digest=model.digest), [scores]
    if op not in OPS:
        raise ValueError("unknown specialist")
    if op == "fork_info":
        if arrays:
            raise ValueError("unexpected fork inputs")
    else:
        image = _pixels(arrays)
    path = core.checked_path("UE5_LANE_FORK_WEIGHTS")
    if op == "paint_hits":
        from perception_gnd import RoadPaint
        from gnd_taxonomy import catalog
        labels = params.get("labels")
        if (not isinstance(labels, list) or not labels or len(labels) > 96
                or not all(isinstance(k, str) and k in catalog() for k in labels)):
            raise ValueError("invalid road marking vocabulary")
        for key in ("UE5_GND_HEADS", "UE5_GND_PALETTE"):
            core.checked_path(key)
        if "UE5_GND_STYLE" in core.manifest()["specialists"]:
            core.checked_path("UE5_GND_STYLE")
        model = copy.copy(engine.load(("paint_hits", path), lambda: RoadPaint([])))
        model.wanted = set(labels)
        return dict(hits=_hits(model.match([image])[0])), []
    from perception_lane_fork import ForkDetector
    model = engine.load(("lane_fork", path), lambda: ForkDetector(path))
    if op == "fork_info":
        return dict(digest=model.digest, topology=model.topology is not None), []
    if op == "fork_heat":
        from lane_topology import infer
        if model.topology is None:
            raise ValueError("topology weights unavailable")
        return {}, [infer(model, image)]
    if op == "fork_net":
        return dict(hits=_hits(model.match_batch([image])[0])), []
    return dict(hits=_hits(model.source_hits(image))), []


def rgb(image):
    return np.asarray(image.convert("RGB"))


class PaintClient:
    def __init__(self, labels):
        self.labels = list(labels)

    def match(self, images):
        return [rpc.call("paint_hits", [rgb(im)], labels=self.labels)[0]["hits"] for im in images]


def fork_client():
    from perception_lane_fork import ForkDetector

    class ForkClient(ForkDetector):
        # Inherit temporal association only. The service never reads sibling files.
        def __init__(self):
            info, _ = rpc.call("fork_info")
            self.digest = info["digest"]
            if self.digest != core.manifest()["specialists"]["UE5_LANE_FORK_WEIGHTS"]["sha256"]:
                raise ValueError("fork model differs from service profile")
            self.topology = True if info["topology"] else None
            self.net = True

        def source_hits(self, image):
            return rpc.call("fork_hits", [rgb(image)])[0]["hits"]

        def match_batch(self, images, *, include_geometry=False):
            if include_geometry:
                return [self.source_hits(im) for im in images]
            return [rpc.call("fork_net", [rgb(im)])[0]["hits"] for im in images]

        def heatmaps(self, image):
            return rpc.call("fork_heat", [rgb(image)])[1][0]

    return ForkClient()
