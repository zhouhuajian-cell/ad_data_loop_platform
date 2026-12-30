import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tsr32_domain as audit


def sha(key):
    return hashlib.sha256(str(key).encode()).hexdigest()


def source(i, group=None, country="AT", code="warning", side=64):
    return dict(sha=sha(i), path="/images/"+str(i), group=group or "g"+str(i),
                country=country, code=code, clear_front=True, orientation="up",
                points=[[32,0], [side,side], [0,side]], box=[0,0,side,side])


def simulation(row, code="warning"):
    return dict(sha=row["sha"], country=row["country"], original=row["path"],
                src_box=row["box"], box=row["box"], output_sha=sha(row["sha"]),
                code=code, path="/sim/"+row["sha"])


class DomainTest(unittest.TestCase):
    def test_matching_exclusions(self):
        a,b = source(0),source(1)
        sims = [simulation(a),simulation(b)]
        good = source(2)
        refs = [a,b,good, source(3,code="child"),source(4,side=100),
                source(5,country="CZ"),dict(source(6),clear_front=False),
                dict(source(7),orientation="down"),dict(source(8),sha=sims[0]["output_sha"])]
        pairs = audit.match_pairs(sims,refs)
        self.assertEqual(len(pairs),1)
        self.assertEqual(pairs[0]["real_sha"],good["sha"])
        self.assertEqual(audit.match_pairs([sims[0]], [a,source(11,group="g0")]),[])
        self.assertEqual(audit.match_pairs([sims[0]], [a,source(12,country="CZ")]),[])

    def test_no_leakage_or_duplicate_references(self):
        a,b=source(1),source(2)
        sims=[simulation(a),simulation(b)]
        with self.assertRaises(ValueError):
            audit.match_pairs(sims,[a,b,source(4,country="CZ",group="g1")])
        with self.assertRaises(ValueError):
            audit.match_pairs(sims,[a,b,dict(source(4),points=[[0,0],[20,20],[40,40]])])
        refs=[a,b,source(3),source(4),source(5)]
        pairs=audit.match_pairs(sims+[dict(sims[0],output_sha=sha(9))],refs)
        self.assertEqual(len(pairs),2)
        self.assertEqual(len(set(p["real_sha"] for p in pairs)),2)
        self.assertEqual(len(set(p["sha"] for p in pairs)),2)

    def test_no_shifted_outputs_or_sha_reuse(self):
        a,b=source(0),source(1)
        with self.assertRaises(ValueError):
            audit.match_pairs([dict(simulation(a),box=[100,100,164,164])],[a,b])
        with self.assertRaises(ValueError):
            audit.match_pairs([simulation(a),simulation(a)],[a,b])

    def test_maximum_cardinality_before_cost(self):
        a,b=source(1,side=64),source(2,side=49)
        refs=[a,b,source(3,side=64),source(4,side=84)]
        pairs=audit.match_pairs([simulation(a),simulation(b)],refs)
        self.assertEqual(len(pairs),2)
        self.assertEqual(pairs,audit.match_pairs([simulation(b),simulation(a)],refs[::-1]))

    def test_domain_orientation_and_bootstrap(self):
        pairs=[dict(group=f"a{i}",real_group=f"b{i}") for i in range(24)]
        for r,s in [(1.,0.),(0.,1.)]:
            result=audit.interval(np.full(24,r),np.full(24,s),pairs)
            self.assertEqual(result["auc"],1.)
            self.assertEqual(result["ci95"],[1.,1.])
        tied=audit.interval(np.ones(24),np.ones(24),pairs)
        self.assertEqual(tied["auc"],.5)
        self.assertFalse(audit.sufficient(pairs[:19]))
        self.assertFalse(audit.sufficient([dict(p,group="shared") for p in pairs]))
        self.assertTrue(audit.sufficient(pairs))

    def test_insufficient_never_passes(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            work=Path(tmp)
            a=source(1)
            (work/"sim").write_text(json.dumps(simulation(a)))
            (work/"real").write_text(json.dumps(a))
            audit.run(work/"sim",work/"real",work/"result")
            result=json.loads((work/"result/domain.json").read_text())
            self.assertFalse(result["passed"])
            self.assertEqual(result["status"],"insufficient")
            self.assertIsNone(result["AT"]["auc"])

    def test_sha_guard(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            path=Path(tmp)/"im.jpg"
            cv2.imwrite(str(path),np.zeros((128,128,3),np.uint8))
            with self.assertRaises(ValueError):
                audit.patch(path,sha(1),[0,0,50,50])


if __name__=="__main__":
    unittest.main()
