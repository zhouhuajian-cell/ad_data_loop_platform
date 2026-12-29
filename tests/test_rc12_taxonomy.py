import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path


DIRECTORY = Path(__file__).resolve().parents[1] / "configs" / "tsr"


class TaxonomyTest(unittest.TestCase):
    def setUp(self):
        config = json.loads((DIRECTORY / "rc12_36.json").read_bytes())
        self.rows = config["classes"]
        self.meta = config["provenance"]

    def test_distinct_source_codes_match_both_static_enumerations(self):
        self.assertEqual(len(self.rows), 36)
        self.assertEqual(len({r["code"] for r in self.rows}), 36)
        self.assertEqual(len({r["source_id"] for r in self.rows}), 36)
        self.assertEqual(self.meta["excluded_check_ids"], [58, 59, 60, 61])
        pairs = sorted((r["source_id"], r["code"]) for r in self.rows)
        encoded = json.dumps(pairs, separators=(",", ":")).encode()
        digest = hashlib.sha256(encoded).hexdigest()
        self.assertEqual(digest, "3149786ccf7f38bb8fd854860015c16d27fb77f9acd8791c75de4b178d58dac5")
        self.assertEqual(digest, self.meta["source_pairs_sha256"])
        self.assertFalse(self.meta["original_requirements_verified"])

    def test_complete_model_crosswalk(self):
        data = (DIRECTORY / "taxonomy_35.json").read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(data).hexdigest(), self.meta["model_sha256_lf"])
        expected = sorted((r["id"], r["code"], r["cn_name"]) for r in json.loads(data)["classes"])
        mapped = sorted((r["model_id"], r["code"], r["cn_name"])
                        for r in self.rows if r["model_id"] is not None)
        self.assertEqual(mapped, expected)

    def test_fallbacks_are_not_target_signs(self):
        self.assertEqual(Counter(r["type"] for r in self.rows),
                         {"business": 34, "other": 1, "hard_recog": 1})
        by_id = {r["source_id"]: r for r in self.rows}
        self.assertEqual(by_id[0]["type"], "other")
        self.assertEqual(by_id[8], dict(type="hard_recog", code="Hard_recog", source_id=8,
                                        model_id=None, cn_name="遮挡严重或者模糊的数字牌"))
        self.assertEqual(by_id[29]["model_id"], 8)
        self.assertEqual(by_id[29]["type"], "business")
