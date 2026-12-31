import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import frame_screen
import tsr_acceptance as gate
import tsr_country as country
from tsr_training_guard import grouped, provenance


class CountryTests(unittest.TestCase):
    def test_all_routes(self):
        for cc in country.COUNTRIES:
            self.assertEqual(country.country("/Overseas/"+cc+"/camera/file.jpg"),cc)
            self.assertEqual(country.country("20261225_LYNK01_"+cc+"_2M"),cc)
        self.assertEqual(country.country("/unclassified/camera"),"")
        with self.assertRaises(ValueError):
            country.country("/DE/camera/","TH")
        with self.assertRaises(ValueError):
            country.country(explicit="ES")

    def test_xml_roundtrip(self):
        from train_per_country_heads import map_xml_object_to_class
        classes=country.taxonomy()
        self.assertEqual(len(classes),35)
        for label,entry in classes.items():
            self.assertEqual(map_xml_object_to_class(country.xml_attributes(entry)),label)
        self.assertEqual(country.canonical("OTHER"),"Other")
        self.assertNotIn("Ban_Stop",country.MATERIALS)

    def test_split_reject_duplicate_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            files=[]
            for name in ("train","test"):
                d=root/name
                d.mkdir()
                f=d/"one.jpg"
                f.write_bytes(b"same")
                files.append(f)
            a,b=grouped(files,lambda x:x)
            self.assertEqual(len(a),1)
            with self.assertRaises(ValueError):
                provenance(root,dict(train=a,validation=b))

    def test_single_country_decrease_blocks(self):
        import copy
        stats={k:dict(p=.9,r=.8) for k in ("frame","iou50","iou75","iou85")}
        row=dict(route="v2",v2=copy.deepcopy(stats),active=stats,v1=stats,independent=True,
                 positive=1,negative=1,simulation_accepted=True)
        for k in ("fine_reference","frame_mining","clip_mining"):
            row[k]=dict(before=stats["frame"],after=stats["frame"])
        self.assertFalse(gate.blockers(row))
        row["v2"]["iou75"]["r"]=.79
        self.assertIn("active.iou75.r",gate.blockers(row))
        self.assertIn("source_isolation",gate.blockers(dict(row,independent=False)))

    def test_model_immutable_manual_history(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(frame_screen,"ROOT",Path(tmp)), \
                patch.object(frame_screen,"detail",return_value={}):
            d=Path(tmp)/("1"*32)
            d.mkdir()
            state=dict(state="review",config=dict(labels=["Other","Ban_NoEntry"],mode="object"))
            h=dict(label="Other",fine_code="Other",score=.22,box=[0,0,10,10])
            frame_screen.dump(d/"rows.json",[dict(sha256="abc",score=.22,hits=[h])])
            frame_screen.dump(d/"status.json",state)
            frame_screen.dump(d/"approved.json",[])
            body=dict(action="reclassify_hit",id=d.name,sha256="abc",hit_index=0,
                      previous_label="Other",new_label="Ban_NoEntry")
            with patch.object(frame_screen,"status",return_value=state):
                frame_screen.command(body)
                with self.assertRaises(ValueError):
                    frame_screen.command(body)
            value=frame_screen.load(d/"rows.json")[0]
            hit=value["hits"][0]
            self.assertEqual(hit["prediction"]["label"],"Other")
            self.assertEqual(hit["fine_code"],"Other")
            self.assertEqual(hit["score"],.22)
            self.assertEqual(value["score"],.22)
            self.assertEqual(hit["manual_label"],"Ban_NoEntry")

    def test_conflicting_or_edited_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"a"
            path.write_bytes(b"fixture")
            record=dict(file="a",sha256=country.digest(path))
            self.assertEqual(country.checked(path.parent,record),path.resolve())
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                country.checked(path.parent,record)

    def test_paired_evidence_rejects_missing_truth_and_detects_drop(self):
        from tsr_release_check import paired
        rows=[dict(id="1",truth=True,before=True,after=True),
              dict(id="2",truth=False,before=False,after=True)]
        comparison=paired(rows)
        self.assertLess(comparison["after"]["p"],comparison["before"]["p"])
        rows[0]["truth"]=None
        with self.assertRaises(ValueError):
            paired(rows)

    def test_post_render_rejects_wrong_class(self):
        import numpy as np
        from tsr_production import verify_render
        meta=dict(code="Ban_NoEntry",country="BR",release="release",box=[1,1,18,18])
        hit=dict(fine_code="Other",country="BR",tsr_release="release",box=[1,1,18,18],
                 fine_score=.95,needs_review=False)
        image=np.zeros((20,20,3),dtype=np.uint8)
        with self.assertRaises(ValueError):
            verify_render(image,meta,lambda im:[hit])
        _,verified=verify_render(image,meta,lambda im:[dict(hit,fine_code="Ban_NoEntry")])
        self.assertEqual(verified["verification"]["fine_code"],"Ban_NoEntry")
