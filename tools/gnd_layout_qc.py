"""Review-only synthetic instance checks and masked supervision."""

from pathlib import Path
import json
import cv2
import numpy as np

if __package__:
    from .gnd_layout import VERSION, description
else:
    from gnd_layout import VERSION, description


def audit(folder):
    folder = Path(folder).resolve()

    def read(p):
        return json.loads((folder / p).read_text())

    graph = read("layout.json")
    if not graph.get("definition") or graph["definition"] != description(graph["spec"]):
        raise ValueError("layout vocabulary mismatch")
    trajectory = read("ego_trajectory.json")
    frames = sorted((folder / "annotations").glob("*.json"))
    if (
        graph["version"] != VERSION
        or len(frames) < 2
        or len(frames) != len(trajectory["poses"])
    ):
        raise ValueError("missing adjacent poses or frames")
    times = np.array(trajectory["frame_timestamps"])
    if (
        len(times) != len(frames)
        or not np.isfinite(times).all()
        or np.any(np.diff(times) <= 0)
    ):
        raise ValueError("invalid timestamps")
    lines = {v["id"]: v for v in graph["lines"]}
    if not lines or list(lines) != list(range(1, len(graph["lines"]) + 1)):
        raise ValueError("invalid instance IDs")
    spec = graph["spec"]
    if spec["kind"] in ("paired", "corridor"):
        kind = "boundary_pair" if spec["kind"] == "paired" else "lane_boundaries"
        if len(lines) != 2 or graph["relations"] != [dict(kind=kind, left_to_right=[1,2])]:
            raise ValueError("invalid pair relationship")
        if [line["style"] for line in lines.values()] != spec["pattern"].split("_") or any(
            line["color"] != spec["color"] for line in lines.values()
        ):
            raise ValueError("pair appearance mismatch")
        delta = np.asarray(lines[1]["xyz"]) - np.asarray(lines[2]["xyz"])
        distance = spec["width"] + spec["spacing"] if kind == "boundary_pair" else 3.5
        if not np.allclose(np.linalg.norm(delta[:, :2], axis=1), distance, atol=.01):
            raise ValueError("pair spacing mismatch")
    for node in graph["nodes"]:
        for key, endpoint, links, target in [
            ("incoming", -1, "successors", "outgoing"),
            ("outgoing", 0, "predecessors", "incoming"),
        ]:
            for i in node[key]:
                if lines[i][links] != node[target] or not np.allclose(
                    lines[i]["xyz"][endpoint], node["xyz"], atol=0.001, rtol=0
                ):
                    raise ValueError("broken junction")
    for rel in graph["relations"]:
        ids = (
            rel["left_to_right"]
            if "left_to_right" in rel
            else [rel["boundary"], rel["markings"]]
        )
        ids = ids + rel.get("fill", [])
        if len(set(ids)) != len(ids) or not set(ids) <= lines.keys():
            raise ValueError("invalid relationship")
    totals = np.zeros(len(lines) + 1, np.int64)
    camera = graph.get("camera")
    if camera:
        K, Tcb = np.asarray(camera["K"]), np.asarray(camera["Tcb"])
    adjacent = False
    previous = False
    visible = 0
    node_hits = 0
    for j, frame in enumerate(frames):
        ann = read(frame)
        meta = ann["layout"]
        stem = frame.stem
        if (
            ann["index"] != j
            or ann["frame"] != stem
            or abs(float(stem) - times[j]) > 0.001
            or meta["version"] != VERSION
        ):
            raise ValueError("frame identity")

        def mask(d):
            return cv2.imread(str(folder / d / (stem + ".png")), cv2.IMREAD_UNCHANGED)

        ids, sem, m = map(mask, ["instances", "semantic_masks", "synthetic_masks"])
        im = cv2.imread(str(folder / (stem + "_gnd.jpg")))
        if (
            any(v is None for v in (ids, sem, m, im))
            or ids.shape != im.shape[:2]
            or ids.max() > len(lines)
        ):
            raise ValueError("image or mask mismatch")
        classes = np.array(
            [0] + [2 if v["style"] == "dash" else 1 for v in lines.values()]
        )
        if (
            not np.array_equal(m > 0, ids > 0)
            or not np.array_equal(classes[ids], sem)
            or ann["synthetic_pixels"] != np.count_nonzero(ids)
        ):
            raise ValueError("inconsistent paint")
        counts = np.bincount(ids.ravel(), minlength=len(totals))
        if [v["id"] for v in meta["lines"]] != list(lines) or [
            v["id"] for v in meta["nodes"]
        ] != [v["id"] for v in graph["nodes"]]:
            raise ValueError("unstable IDs")
        for v in meta["lines"]:
            if v["pixels"] != counts[v["id"]] or len(v["uv"]) != len(
                lines[v["id"]]["xyz"]
            ):
                raise ValueError("projection mismatch")
            if camera:
                tf = np.linalg.inv(np.asarray(trajectory["poses"][j]) @ Tcb)
                pts = np.asarray(lines[v["id"]]["xyz"])
                cam = pts @ tf[:3, :3].T + tf[:3, 3]
                valid = cam[:, 2] >= 1
                if not np.array_equal(valid, [q is not None for q in v["uv"]]):
                    raise ValueError("invalid projection depth")
                if valid.any():
                    projected = cam[valid] @ K.T
                    uv = np.array([q for q in v["uv"] if q is not None])
                    if not np.allclose(
                        projected[:, :2] / projected[:, 2:], uv, atol=0.05, rtol=0
                    ):
                        raise ValueError("inconsistent trajectory projection")
        adjacent = adjacent or (previous and bool(np.any(ids)))
        previous = bool(np.any(ids))
        totals += counts
        visible += int(np.any(ids))
        node_hits += int(any(n["visible"] for n in meta["nodes"]))
    issues = []
    if min(totals[1:]) < 30:
        issues.append("invisible_instances")
    if not adjacent:
        issues.append("no_continuous_paint")
    if graph["nodes"] and not node_hits:
        issues.append("junction_never_visible")
    report = dict(
        version=VERSION,
        frames=len(frames),
        painted=visible,
        junction_visible=node_hits,
        pixels=totals[1:].tolist(),
        issues=issues,
        geometry_checks_passed=not issues,
        projection_checked=bool(camera),
        training_eligible=False,
        labels_complete=False,
    )
    (folder / "layout_qc.json").write_text(json.dumps(report))
    return report


def supervision(graph, info, ids):
    """Partial labels. Unedited background and hidden markings have zero loss weight."""
    from lane_multitask import LABELS

    h, w = ids.shape
    target = np.zeros((len(LABELS), 36, 128), np.uint8)
    kind = graph["spec"]["kind"]
    for line in graph["lines"]:
        if kind == "gore":
            name = "gore"
        elif kind == "longitudinal" and line["style"] == "solid":
            name = line["color"] + "_solid"
        elif kind in ("tricolor", "longitudinal", "zebra", "stop"):
            name = {
                "longitudinal": "longitudinal",
                "zebra": "crosswalk",
                "stop": "stop",
            }.get(kind)
        else:
            name = line["color"] + "_" + line["style"]
        if name not in LABELS:
            continue
        mask = (ids[int(0.4 * h) : int(0.9 * h)] == line["id"]).astype(np.float32)
        target[LABELS.index(name)] |= (
            cv2.resize(mask, (128, 36), interpolation=cv2.INTER_AREA) > 0.08
        ).astype(np.uint8)
    for point in info["nodes"]:
        if point["visible"]:
            name = {"fork": "diverge", "merge": "converge", "transition": "transition"}[
                kind
            ]
            x, y = point["uv"]
            cv2.circle(
                target[LABELS.index(name)],
                (int(x * 128 / w), int(y * 72 / h - 28.8)),
                2,
                1,
                -1,
            )
    return target, target.copy()
