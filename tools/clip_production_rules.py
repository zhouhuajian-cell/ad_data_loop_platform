"""Source-independent production evidence recovery, using the shared model stack."""
import clip_evidence as E
import clip_ru_visual_supplement as visual
import clip_ru_crop_semantics as crops
import clip_ru_event_supplement as motion
import clip_sign_panels as panels
from clip_sensor_manifest import has_native_annotations
from perception_pipeline import RELEASE, release_record, OBJECT_MODEL, SIGN_MODEL


class Recovery:
    def __init__(self, verifier, segmenter):
        self.verifier = verifier
        self.segmenter = segmenter
        self.sign_model = None
        self.signs = E.ClipSigns()
        self.classifier = None
        self.panel_detector = None

    def analyze(self, source, detection, summary, context):
        confirmed = {dim: sorted(set(summary["confirmed"].get(dim, [])) | set(context["verified"].get(dim, [])))
                     for dim in E.DIMENSIONS}
        frames = detection["frames"]
        routes = E.sign_routes([f.get("path") for f in frames])
        reviews = E.sign_review_candidates(frames)
        for f, route in zip(frames, routes):
            if f.get("tsr_v4") and tuple(f["tsr_v4"]) != route:
                raise ValueError("Clip TSR evidence version changed")
        recovery = dict(release=RELEASE, geometry={}, sign_tracks={}, candidate_tracks={}, events=[],
                        camera=motion.assess_camera_tracks(detection, None), sensor_state="camera_only")
        sign_presence = context.get("geometry", {}).get("semantic_presence", {}).get("traffic_sign", [])
        sign_gap = not confirmed["traffic_sign"] or (
            "指路标志" not in confirmed["traffic_sign"] and
            sum(row["pixels"] >= 60 for row in sign_presence) >= 2)
        probe = dict(confirmed)
        if sign_gap:
            probe["traffic_sign"] = []
        if len(E.distinct_frames(frames)) >= 5 and any(not probe[d] for d in ("road_shape", "junction", "traffic_sign")):
            if sign_gap and self.sign_model is None and not all(routes):
                if __package__:
                    from .perception_engine import detector as YOLO
                else:
                    from perception_engine import detector as YOLO
                self.sign_model = YOLO(SIGN_MODEL)
            options = {}
            if any(routes):
                def predict(model, frames, positions, images):
                    # V4 already runs the detail and boundary passes on the original image.
                    legacy = [i for i in positions if not routes[i]]
                    out = visual.sign_tiles(model, frames, legacy, images) if legacy else {}
                    for i in positions:
                        if routes[i]:
                            out[i] = self.signs.predict(images[i], routes[i])
                    return out
                options["sign_predict"] = predict
            result = visual.analyze(self.segmenter, self.sign_model, detection, summary, context, probe, **options)
            reviews.extend(result.get("sign_review", []))
            recovery["geometry"] = result["geometry"]
            recovery["geometry_observations"] = result["observations"]
            recovery["visual_policy"] = result["policy"]
            recovery["sign_presence"] = result["sign_presence"]
            if result["sign_frames"]:
                if self.classifier is None:
                    self.classifier = crops.Classifier(self.verifier)
                positions = result["sign_frames"]
                images = {i: visual.original(frames[i]) for i in positions}
                classified, diagnostics = crops.sign_crops(self.classifier, self.segmenter, detection, positions, images)
                recovery["crop_policy"] = crops.POLICY
                recovery["crop_diagnostics"] = diagnostics
                # Crops and tiled detector show complementary false positives.
                # Only publish identical class with two spatially aligned observations.
                for label, tracks in result["sign_tracks"].items():
                    for track in tracks:
                        support = set()
                        for candidate in classified.get(label, []):
                            for i, box in zip(track["frames"], track["boxes"]):
                                if any(i == j and E.overlap(box, other) >= .35 for j, other in zip(candidate["frames"], candidate["boxes"])):
                                    support.add(i)
                        if len(support) >= 2:
                            recovery["sign_tracks"].setdefault(label, []).append(dict(track, independent_crop_frames=sorted(support)))
                        else:
                            recovery["candidate_tracks"].setdefault(label, []).append(track)
                for label, tracks in classified.items():
                    # On V4 frames a crop can corroborate a detector track above, but
                    # cannot restore a rejected sign as a separate candidate.
                    keep = [t for t in tracks if label == "红绿灯" or not any(routes[i] for i in t["frames"])]
                    if keep:
                        recovery["candidate_tracks"].setdefault(label, []).extend(keep)
        # Presence of one label does not establish coverage of every physical
        # sign. Recover distinct mounted panels even when TSR already found signs.
        panel_frames = [f for f, route in zip(frames, routes) if not route]
        if len(E.distinct_frames(panel_frames)) >= 2:
            if self.classifier is None:
                self.classifier = crops.Classifier(self.verifier)
            if self.panel_detector is None:
                self.panel_detector = panels.Detector()
            panel_input = dict(detection, frames=panel_frames) if any(routes) else detection
            found = panels.novel_tracks(summary, panels.recover(self.classifier,self.panel_detector,panel_input))
            recovery["panel_policy"] = panels.POLICY
            for label,tracks in found.items():
                recovery["sign_tracks"].setdefault(label,[]).extend(tracks)
        if has_native_annotations(source):
            try:
                evidence = motion.analyze(source, detection, summary, context)
            except (OSError, ValueError, KeyError) as exc:
                evidence = dict(state="unavailable", policy=motion.POLICY, events=[], error=str(exc)[:300])
            if evidence.get("error"):
                recovery["sensor_error"] = evidence["error"]
            recovery.update(sensor_state=evidence["state"], sensor_policy=evidence["policy"],
                            sensor_assessment=evidence.get("assessment", {}), sensor_risks=evidence.get("risks", []),
                            source_frames=evidence.get("source_frames", []))
            for event in evidence.get("events", []):
                if event["label"] in ("车辆变道", "对向会车"):
                    recovery.setdefault("candidate_events", []).append(event)
                else:
                    recovery["events"].append(event)
            recovery["negative_candidate"] = bool(evidence.get("negative"))
        if reviews:
            # Weak tags can be delivered. Face review stays in the pending facet only.
            unique = {(item["frame"], item["label"], tuple(item["box"])): item for item in reviews}
            recovery["sign_review"] = list(unique.values())
            if "traffic_sign" not in summary.get("manual", {}):
                candidates = context.setdefault("candidate", {}).setdefault("traffic_sign", [])
                for label in sorted({r["label"] for r in reviews}):
                    if label not in candidates:
                        candidates.append(label)
        context["production_recovery"] = recovery
        context["perception_release"] = release_record("clip-context", OBJECT_MODEL, SIGN_MODEL)
        return recovery


def apply(summary, context, verified, manual):
    recovery = context.get("production_recovery")
    if not recovery:
        return
    for dim, proof in recovery["geometry"].items():
        if dim not in manual and not verified.get(dim):
            verified[dim] = [proof["label"]]
            context["proof"][dim] = proof
    if "traffic_sign" not in manual:
        candidates = context["candidate"].setdefault("traffic_sign", [])
        for item in recovery.get("sign_review", []):
            if item["label"] not in candidates:
                candidates.append(item["label"])
        for label in recovery["candidate_tracks"]:
            if label not in candidates:
                candidates.append(label)
        tracks = recovery["sign_tracks"]
        if tracks:
            verified["traffic_sign"] = sorted((set(verified["traffic_sign"]) - {"无交通标志"}) | set(tracks))
            for label, values in tracks.items():
                summary["proof"].setdefault("traffic_sign", {}).setdefault(label, []).extend(values)
            context["proof"]["traffic_sign"] = dict(method="原图检测、连续轨迹和独立双模型局部分类", tracks=tracks)
        elif (recovery["candidate_tracks"] or recovery.get("sign_review")) and verified["traffic_sign"] == ["无交通标志"]:
            verified["traffic_sign"] = []
            context["proof"].pop("traffic_sign", None)
    if "events" not in manual:
        events = set(verified["events"])
        candidates = context["candidate"].setdefault("events", [])
        for event in recovery.get("candidate_events", []):
            if event["label"] not in candidates:
                candidates.append(event["label"])
        risk = bool(recovery["camera"]["risks"] or recovery.get("sensor_risks") or recovery.get("candidate_events"))
        if risk or recovery["events"] or (events == {"无事件"} and not recovery.get("negative_candidate")):
            events.discard("无事件")
            if not events:
                context["proof"].pop("events", None)
        events.update(event["label"] for event in recovery["events"])
        verified["events"] = sorted(events)
        if recovery["events"]:
            context["proof"].setdefault("events", {})["production_tracks"] = recovery["events"]
    from clip_weak_evidence import record,trajectory_candidates,camera_candidates
    events=trajectory_candidates(recovery.get("sensor_risks",[]))
    if "直路" not in verified.get("road_shape",[]):
        events.pop("车辆变道",None)
    for label,proof in camera_candidates(recovery["camera"]["risks"]).items():
        if label in events or recovery["sensor_state"]=="camera_only" and "直路" in verified.get("road_shape",[]):
            events.setdefault(label,[]).extend(proof)
    for item in recovery.get("candidate_events",[]):
        events.setdefault(item["label"],[]).append(item)
    record(context,{"events":{k:v for k,v in events.items() if k not in verified["events"] and "events" not in manual},
                    "traffic_sign":{k:v for k,v in recovery["candidate_tracks"].items() if k not in verified["traffic_sign"] and "traffic_sign" not in manual}})
    for dim, values in verified.items():
        if dim in ("road_shape", "junction", "traffic_sign", "events"):
            context["verified"][dim] = list(values)
