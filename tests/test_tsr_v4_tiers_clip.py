"""Pending sign faces are visible to reviewers without creating Clip positives."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import clip_dimension_completion as completion
import clip_evidence as evidence
import clip_flow as flow
import clip_production_rules as production
import clip_ru_visual_supplement as visual
import scene_language
import scene_mining
import scene_quality


def sign(decision, score=.98, **extra):
    hit = dict(label="warning", box=[.2,.2,.35,.45], score=score, decision=decision,
               needs_review=decision=="review", priority=decision=="front",
               tsr_release="pinned", sign_policy="tsr-global-4.0-rc2", country="TH")
    return dict(hit, **extra)


def frames(*hits):
    return [dict(index=i, path=f"/TH/{i}.jpg", readable=True, source_sha256=str(i),
                 signs=list(hits), tsr_v4=["TH","pinned"], objects=[], luma=140, sky=140)
            for i in range(3)]


def indexed(rows):
    row = dict(evidence=scene_mining._pack(dict(detection=dict(frames=rows))),
               payload=scene_mining._pack(dict(frame_paths=[f["path"] for f in rows])),
               confirmed="{}", context=None, id="clip", video="group", project="proj",
               src_hash="hash", policy="policy")
    return scene_mining._record(row, stored_signs=True)


class ClipFaceTiers(unittest.TestCase):
    def test_write_pending_without_confirming(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(flow,"ROOT",Path(tmp)):
            flow.init()
            with flow.db() as db:
                db.execute("INSERT INTO clips(id, project, src_hash, active, tags) VALUES(?,?,?,?,?)",
                           ("clip","proj","sha",1,"{}"))
            detection=dict(frames=frames(sign("review")),policy="clip-evidence-v2",models=[])
            summary=evidence.summarize(detection,{"traffic_sign":["限速"],"weather":["雨天"]})
            flow.write_evidence("clip","sha",detection,summary)
            with flow.db() as db:
                row=db.execute("SELECT confirmed,pending FROM evidence_records").fetchone()
                self.assertEqual(json.loads(row["pending"]),{"traffic_sign":["警告标志"]})
                self.assertEqual(json.loads(row["confirmed"])["traffic_sign"],[])
                for table in ("facet","verified_facet","weak_facet"):
                    self.assertFalse(db.execute("SELECT 1 FROM "+table+" WHERE dim='traffic_sign'").fetchone())
                self.assertEqual(db.execute("SELECT val FROM review_facet WHERE dim='traffic_sign'").fetchone()[0],"警告标志")
                tags=flow.publish_final_tags(db,"clip","proj")
                self.assertEqual(tags["traffic_sign"]["status"],"pending")
                self.assertEqual(tags["traffic_sign"]["labels"],[])

    def test_track_and_segmenter_cannot_confirm_review(self):
        for pending in (sign("review"), sign("back"), sign("reject"), sign("front",simulation_only=True)):
            rows = frames(pending)
            self.assertEqual(evidence.sign_evidence(rows), ([],{}))
            result = evidence.semantic_box_support(dict(frames=rows), rows,
                [np.ones((100,100),np.uint8)]*len(rows), {"traffic sign (front)":1})
            self.assertNotIn("traffic_sign",result)
            self.assertEqual(indexed(rows)["tracks"]==[], pending["decision"]!="review")

    def test_review_is_not_a_positive_or_negative_or_weak_label(self):
        rows = frames(sign("review",.36))
        detection = dict(frames=rows, policy="test", models=[])
        summary = evidence.summarize(detection)
        self.assertFalse(summary["confirmed"]["traffic_sign"])
        self.assertEqual(summary["pending"]["traffic_sign"],["警告标志"])
        self.assertEqual(summary["negative_checks"]["plausible_sign"],3)
        service=production.Recovery(None,None)
        context=dict(verified={},proof={},candidate={})
        with patch.object(evidence,"sign_routes",return_value=[("TH","pinned")]*3), \
                patch.object(production.motion,"assess_camera_tracks",return_value=dict(risks=[])), \
                patch.object(production,"has_native_annotations",return_value=False), \
                patch.object(production,"release_record",return_value={}):
            service.analyze({},detection,summary,context)
        verified={dim:[] for dim in evidence.DIMENSIONS}
        verified["traffic_sign"]=["无交通标志"]
        production.apply(summary,context,verified,{})
        self.assertFalse(verified["traffic_sign"])
        self.assertEqual(context["candidate"]["traffic_sign"],["警告标志"])
        completion.recover(detection,summary,context,verified)
        self.assertNotIn("traffic_sign",completion.finish(context,verified))
        self.assertNotIn("traffic_sign",context["no_label"])

    def test_explicit_front_supports_coarse_without_fine_auto_priority(self):
        rows = frames(sign("front",needs_review=True,priority=False))
        self.assertEqual(evidence.sign_evidence(rows)[0],["警告标志"])
        clip=indexed(rows)
        plan=scene_language.plan_scene("TSR")
        event=scene_language.language_events(clip,plan,set())[0]
        self.assertFalse(scene_quality.focus(clip,event,plan)["priority"])

    def test_tiled_review_cannot_create_or_overwrite_evidence(self):
        pending=sign("review")
        clear=sign("front",.8)
        tiles=lambda det:{i:[det] for i in range(3)}
        self.assertFalse(visual.sign_recovery(dict(frames=frames(clear)),tiles(pending),{},{}))
        tracks=visual.sign_recovery(dict(frames=frames(pending)),tiles(clear),{},{})
        self.assertEqual(tracks["警告标志"][0]["max_conf"],.8)

    def test_indexed_low_confidence_and_direct_high_confidence_need_review(self):
        for score in (.35,.98):
            clip=indexed(frames(sign("review",score)))
            self.assertEqual(len(clip["tracks"][0]),3)
            for hit in clip["tracks"][0]:
                self.assertEqual(hit["decision"],"review")
                self.assertEqual(hit["tsr_release"],"pinned")
                self.assertTrue(hit["needs_review"])
            plan=scene_language.plan_scene("TSR")
            event=scene_language.language_events(clip,plan,set())[0]
            for source in ("stored_sign","detectors/v4.pt"):
                for hit in clip["tracks"][0]:
                    hit["source"]=source
                focus=scene_quality.focus(clip,event,plan)
                self.assertFalse(focus["priority"])
                self.assertEqual(focus["grade"],"uncertain")
                self.assertTrue(focus["needs_review"])
                self.assertEqual(focus["signs"][0]["decision"],"review")
