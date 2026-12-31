import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_rc4_full as full


def obj(x,y,width,height,label="POS"):
    return (f'<Object firstAttribute="OTHER" labelType="{label}" edgePts00X="{x}" '
            f'edgePts00Y="{y}" edgePts01X="{x+width}" edgePts01Y="{y+height}"/>')


def xml(*objs,missing=0):
    return (f'<Image><LabelInfo><TrafficSign Amount="{len(objs)}">'+"".join(objs)
            +f'</TrafficSign><MissedLabel Amount="{missing}"/></LabelInfo></Image>').encode()


class FullTrainingInputs(unittest.TestCase):
    def test_grid_matches_inference(self):
        windows=list(full.views(1920,1080))
        self.assertEqual(len(windows),6)
        self.assertEqual(windows[0],(0,0,704,594))
        self.assertEqual(windows[4],(576,486,1344,1080))
        self.assertEqual(windows[5],(1216,486,1920,1080))

    def test_no_native_eight_pixel_cutoff(self):
        boxes,unknown=full.parse(xml(obj(120,70,6,4),obj(45,158,32,64)),(1920,1080))
        self.assertFalse(unknown)
        self.assertEqual(boxes[0],(4,120.,70.,126.,74.))
        sample=full.choose(boxes,unknown,(1920,1080))
        self.assertEqual(sample["bucket"],"<8")
        self.assertEqual(sample["projected"],2.)
        self.assertEqual(len(sample["lines"]),2)
        self.assertEqual(len(full.tiles.tile_labels(boxes,(0,0,1920,1080))),2)

    def test_mixed_scene_preserves_safe_crop(self):
        for label in ("NEG","QPOS","UNKNOWN",""):
            good=obj(220,90,10,16)
            for x,want in ((110,False),(1000,True)):
                boxes,unknown=full.parse(xml(good,obj(x,50,50,40,label)),(1920,1080))
                self.assertEqual(len(unknown),1)
                self.assertEqual(bool(full.choose(boxes,unknown,(1920,1080))),want)

    def test_invalid_incomplete_and_partial(self):
        for frame in (xml(), xml(obj(5,30,14,18,"NEG")), xml(obj(5,30,14,18),missing=1)):
            with self.assertRaises(ValueError):
                full.parse(frame,(1920,1080))
        boxes,unknown=full.parse(xml(obj(100,80,25,25),obj(700,50,800,500)),(1920,1080))
        self.assertIsNone(full.choose(boxes,unknown,(1920,1080)))

    def test_validation_sources_are_held(self):
        source={"b":dict(country="AT",split="val",path="B/q.jpg")}
        archive={"sources.json":full.encode(dict(selected=source)),
                 "copies.jsonl":full.encode(["B/q.xml","x","b"]),
                 "holdout-all/test.json":full.encode({"DE":[{"sha":"b"}]})}
        with patch.object(full,"INPUT_COUNTS",{"val":1}), \
                patch.object(full.tiles,"inventory",return_value=({},{"b"})), \
                patch.object(full.tiles,"checked",side_effect=lambda root,p,d:archive[p]):
            with self.assertRaisesRegex(ValueError,"external test overlap"):
                full.sources(Path("local"),0)

    def test_caps_and_locality(self):
        with patch.object(full,"local_root",side_effect=ValueError("network")) as root:
            for args in (dict(max_gib=151),dict(tile_limit=16385),dict(workers=0)):
                with self.assertRaisesRegex(ValueError,"invalid tile"):
                    full.build("src","dst",**args)
            root.assert_not_called()
            with self.assertRaisesRegex(ValueError,"network"):
                full.build("src","dst")

    def test_linux_local_build(self):
        try:
            local=full.local_root(Path.cwd())
        except ValueError:
            self.skipTest("requires verified local Linux working directory")
        with tempfile.TemporaryDirectory(dir=local) as d:
            src=Path(d)/"v3"
            (src/"holdout-all").mkdir(parents=True)
            (src/"holdout-all/test.json").write_bytes(full.encode({"RO":[{"sha":"held"}]}))
            selected={}
            copies=[]
            good=obj(50,45,5,6)
            frames=[xml(good),xml(good,obj(700,400,50,50,"NEG")),xml(),xml(good)]
            for i,doc in enumerate(frames):
                split="val" if i==3 else "train"
                rel=Path(split)/(str(i)+".jpg")
                jpg=src/"raw"/rel
                jpg.parent.mkdir(parents=True,exist_ok=True)
                Image.new("RGB",(960,540),(i*54,0,0)).save(jpg)
                jpg.with_suffix(".xml").write_bytes(doc)
                key=full.tiles.sha(jpg.read_bytes())
                selected[key]=dict(split=split,path=rel.as_posix(),country="DE")
                copies.append(full.encode([rel.with_suffix(".xml").as_posix(),full.tiles.sha(doc),key]))
            (src/"sources.json").write_bytes(full.encode(dict(selected=selected)))
            (src/"copies.jsonl").write_bytes(b"".join(copies))
            pins={p:full.tiles.sha((src/p).read_bytes()) for p in full.tiles.PINS}
            with patch.object(full.tiles,"PINS",pins),patch.object(full,"INPUT_COUNTS",dict(train=3,val=1)):
                a,b=Path(d)/"a",Path(d)/"b"
                meta=full.build(src,a,workers=1)
                other=full.build(src,b,workers=3)
                self.assertEqual(meta["manifest_sha"],other["manifest_sha"])
                self.assertEqual(meta["counts"]["tiles"],2)
                self.assertEqual(meta["counts"]["excluded_full"],2)
                self.assertEqual(meta["counts"]["train"],3)
                self.assertEqual(meta["counts"]["val"],1)
                self.assertEqual(meta["counts"]["negatives"],0)
                for line in (a/"manifest.jsonl").read_text().splitlines():
                    rec=json.loads(line)
                    jpg=a/"images"/rec["split"]/(rec["name"]+".jpg")
                    txt=a/"labels"/rec["split"]/(rec["name"]+".txt")
                    self.assertFalse(jpg.samefile(src/"raw"/rec["path"]))
                    self.assertEqual(full.tiles.sha(jpg.read_bytes()),rec["image_sha"])
                    self.assertEqual(full.tiles.sha(txt.read_bytes()),rec["label_sha"])
                    self.assertTrue(txt.read_text().strip())
                    if rec["kind"]=="tile":
                        self.assertEqual(rec["split"],"train")
                self.assertEqual(meta["yaml_sha"],full.tiles.sha((a/"dataset.yaml").read_bytes()))
                with self.assertRaises(FileExistsError):
                    full.build(src,a)
                with self.assertRaises(ValueError):
                    full.build(src,src/"new")
