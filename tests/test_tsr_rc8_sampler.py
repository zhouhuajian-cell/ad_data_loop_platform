from collections import Counter
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_rc8_sampler import allocations, schedule, PlannedSampler


def samples():
    rows = [dict(country=c, split="train", boxes=1, kind="tile" if i%3==0 else "full", name=c+str(i))
            for c, n in (("TH",120),("ID",8),("CZ",30)) for i in range(n)]
    return rows+[dict(country="BR",split="train",boxes=0,kind="negative",
                      name="bg"+str(i),reviewer="assistant_visual") for i in range(4)]


class PlanTests(unittest.TestCase):
    def test_rare_sampling_bounded(self):
        quota=allocations({"TH":1450,"SK":89,"ID":25},2080)
        self.assertEqual(sum(quota.values()),2080)
        self.assertEqual(quota["ID"],100)
        self.assertGreater(quota["SK"]/89,quota["TH"]/1450)
        with self.assertRaises(ValueError):
            allocations({"TH":14,"ID":3},12)

    def test_no_silent_omissions_or_order_drift(self):
        rows=samples()
        a,info=schedule(rows,3,70)
        b,_=schedule(list(reversed(rows)),3,70)
        self.assertEqual(a,b)
        self.assertEqual(len(set(sum(a,[]))),len(rows))
        self.assertTrue(all(len(part)==70 for part in a))
        self.assertLessEqual(info["max_visits"],4)
        self.assertEqual(info["negative"],6)
        self.assertEqual(Counter(n[:2] for n in sum(a,[]) if n[:2]!="bg"),info["positive_by_country"])

    def test_reordering_and_resume(self):
        rows=samples()
        names=sorted(r["name"] for r in rows)
        order,_=schedule(rows,3,70)
        loader=PlannedSampler(names,order,1)
        for part in [1,2,0]:
            self.assertEqual([names[i] for i in loader],order[part])
        with self.assertRaises(ValueError):
            PlannedSampler(names[1:],order)

    def test_forbidden_sources(self):
        for fields in [dict(split="val"),dict(country="RO"),dict(boxes=0),dict(kind="unknown")]:
            rows=samples()
            rows[0].update(fields)
            with self.assertRaises(ValueError):
                schedule(rows,3,70)
        rows=samples()
        rows[-1]["reviewer"]="prediction"
        with self.assertRaises(ValueError):
            schedule(rows,3,70)


if __name__=="__main__":
    unittest.main()
