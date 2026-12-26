import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_rc4_tiles as tiles


TRIANGLE = ('<Object firstAttribute="WARNING" labelType="POS" shape="TRIANGLE" '
            'edgePts00X="310" edgePts00Y="180" edgePts01X="330" edgePts01Y="210" '
            'edgePts02X="290" edgePts02Y="210"/>')
TINY = ('<Object firstAttribute="BAN" labelType="POS" edgePts00X="302" edgePts00Y="220" '
        'edgePts01X="308" edgePts01Y="226"/>')


def xml(objects,amount=2,miss=0):
    return (f'<Image><LabelInfo><TrafficSign Amount="{amount}">{objects}</TrafficSign>'
            f'<MissedLabel Amount="{miss}"/></LabelInfo></Image>').encode()


class TileTests(unittest.TestCase):
    def test_all_points_and_small_neighbors(self):
        boxes=tiles.objects(xml(TRIANGLE+TINY),1920,1080)
        self.assertEqual(boxes,[(2,290.,180.,330.,210.),(1,302.,220.,308.,226.)])
        lines=tiles.tile_labels(boxes,(280,170,380,270))
        self.assertEqual(lines[1].split(),["1","0.25000000","0.53000000","0.06000000","0.06000000"])
        self.assertIsNone(tiles.tile_labels(boxes,(280,170,380,224)))
        self.assertIsNone(tiles.tile_labels(boxes,(100,100,200,200)))

    def test_refuse_untrusted_partial_or_virtual(self):
        for doc in (xml(TRIANGLE+TINY,miss=1),xml(TRIANGLE+TINY,amount=3),
                    xml(TRIANGLE+TINY.replace("POS","QPOS")),
                    xml(TRIANGLE+TINY.replace("<Object",'<Object isVirtualScene="true"'))):
            self.assertEqual(tiles.objects(doc,1920,1080),[])

    def test_projection_and_repeatability(self):
        for width,bucket in [(12,"<8"),(16,"8-16"),(31,"8-16"),(32,"16-32")]:
            boxes=[(0,900,500,900+width,500+width)]
            result=tiles.choose_tile(boxes,(1920,1080),random.Random(13))
            self.assertEqual(result,tiles.choose_tile(boxes,(1920,1080),random.Random(13)))
            self.assertEqual(result[0],bucket)
            self.assertGreater(result[1]["tile_projected"],result[1]["projected"])
        self.assertIsNone(tiles.choose_tile([(1,0,0,64,64)],(1920,1080),random.Random(1)))

    def test_balance_survives_shortages(self):
        data={("AT","<8"):["a","b","c"], ("AT","16-32"):["d"], ("BR","8-16"):["e","f"]}
        self.assertEqual(list(tiles.balanced(data)),["c","f","d","e","b","a"])

    def test_reject_overlap_and_wrong_source(self):
        def probe(split,cc,held):
            docs={"sources.json":json.dumps({"selected":{"k":{"path":"A/1.jpg","split":split,"country":cc},
                                                    "v":{"path":"B/1.jpg","split":"val","country":"AT"}}}).encode(),
                  "copies.jsonl":b'["A/1.xml","x","k"]',
                  "holdout-all/test.json":json.dumps({"RO":[{"sha":held}]}).encode()}
            with patch.object(tiles,"checked",side_effect=lambda r,k,h:docs[k]):
                return tiles.inventory(Path("v3"))
        self.assertEqual(list(probe("train","AT","hold")[0]),["AT"])
        with self.assertRaises(ValueError):
            probe("train","RO","hold")
        with self.assertRaises(ValueError):
            probe("train","AT","k")

    def test_refuse_output_before_reading_images(self):
        with patch.object(tiles,"local_root",side_effect=[Path("v3"), ValueError("remote")]), \
             patch.object(tiles,"inventory") as read:
            with self.assertRaisesRegex(ValueError,"remote"):
                tiles.build("v3","bad/out")
            read.assert_not_called()

    def test_linux_local_end_to_end(self):
        try:
            local=tiles.local_root(Path.cwd())
        except ValueError:
            self.skipTest("requires verified local Linux working directory")
        with tempfile.TemporaryDirectory(dir=local) as tmp:
            v=Path(tmp)/"dataset"
            raw=v/"raw"/"A"
            raw.mkdir(parents=True)
            (v/"holdout-all").mkdir()
            jpg=raw/"1.jpg"
            Image.new("RGB",(1920,1080)).save(jpg)
            key=tiles.sha(jpg.read_bytes())
            doc=xml(TRIANGLE+TINY)
            (raw/"1.xml").write_bytes(doc)
            (v/"copies.jsonl").write_text(json.dumps(["A/1.xml",tiles.sha(doc),key]))
            source=dict(selected={key:dict(country="DE",path="A/1.jpg",split="train"),
                                  "dummy":dict(country="RU",path="B/2.jpg",split="val")})
            (v/"sources.json").write_text(json.dumps(source))
            (v/"holdout-all"/"test.json").write_text('{"RO":[{"sha":"held"}]}')
            pins={n:tiles.sha((v/n).read_bytes()) for n in tiles.PINS}
            with patch.object(tiles,"PINS",pins):
                out=Path(tmp)/"output"
                report=tiles.build(v,out,limit=1,max_mib=1)
                self.assertEqual(report["tiles"],1)
                self.assertTrue((out/"images"/"train"/(key+".jpg")).is_file())
                self.assertEqual(report["manifest_sha"],tiles.sha((out/"tiles.jsonl").read_bytes()))
                self.assertLessEqual(sum(p.stat().st_size for p in out.rglob("*") if p.is_file()),1<<20)
                with self.assertRaises(FileExistsError):
                    tiles.build(v,out)
                with self.assertRaises(ValueError):
                    tiles.build(v,v/"output")
                (raw/"1.xml").write_bytes(doc+b" ")
                with self.assertRaisesRegex(ValueError,"hash mismatch"):
                    tiles.build(v,Path(tmp)/"changed")
                self.assertEqual(tiles.sha(jpg.read_bytes()),key)


if __name__=="__main__":
    unittest.main()
