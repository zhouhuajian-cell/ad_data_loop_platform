"""Historical semantic report fixtures with per-country unmatched boxes."""
from copy import deepcopy
import json
import unittest

from tools import rc12_semantic_report as report


def fixture():
    classes = [dict(code="Other", source_id=0, model_id=0, cn_name="其他类", type="other")]
    classes += [dict(code=f"t{i}", source_id=100+i, model_id=i,
                     cn_name=f"交通牌{i}", type="business") for i in range(1, 35)]
    classes.append(dict(code="Hard_recog", source_id=8, model_id=None,
                        cn_name="难辨", type="hard_recog"))
    taxonomy = dict(version="fixture", classes=classes, provenance=dict(model_sha256_lf="a"))
    summary = dict(scope="RC1 historical fixture", taxonomy_sha256="a", release="x",
                   reference_sha256="y", results={})
    matrices, records = {}, []
    for country in report.COUNTRIES:
        matrices[country] = dict(labels=["Other", "t1"], cells=[
            ["t1", "t1", 2], ["t1", "Other", 1], ["t1", "__unmatched__", 3],
            ["__unmatched__", "t1", 1], ["t2", "t1", 1]])
    scopes = {c: [c] for c in report.COUNTRIES}
    scopes.update(report.GROUPS)
    for key, members in scopes.items():
        n = len(members)
        split = key
        if key in report.COUNTRIES:
            split = "single_batch" if key == "SK" else (
                "external" if key in report.GROUPS["external"] else "development_holdout")
        summary["results"][key] = dict(
            countries=members, split=split, frames=n*3, targets_with_gt=2,
            targets_with_tp=1, targets_with_head=1,
            end_to_end_targets=report.metrics(7*n, 4*n, 2*n),
            matched_targets=report.metrics(4*n, 3*n, 2*n),
            matched_including_other=report.metrics(4*n, 4*n, 2*n))
        for x in classes[:-1]:
            i = x["model_id"]
            a, b, tp, ma, mb = {0: (0, 1, 0, 0, 1), 1: (6, 4, 2, 3, 3, ),
                                 2: (1, 0, 0, 1, 0)}.get(i, (0, 0, 0, 0, 0))
            pairs = report.metrics(n*ma, n*mb, n*tp)
            records.append(dict(scope=key, code=x["code"], name=x["cn_name"], id=i, split=split,
                                head_count=n if i <= 1 else 0,
                                head_countries=" ".join(members) if i <= 1 else "",
                                **report.metrics(n*a, n*b, n*tp),
                                **{"matched_" + k: v for k, v in pairs.items()}))
    return taxonomy, summary, matrices, records


class ReportTests(unittest.TestCase):
    def test_business_scope_and_unmatched_denominators(self):
        payload = report.compile_report(*fixture())
        self.assertNotIn("RO", payload["reports"])
        pooled = payload["reports"]["pooled_8"]
        self.assertEqual(pooled["frames"], 24)
        self.assertNotIn("SK", pooled["countries"])
        self.assertEqual(pooled["all"]["p"], .5)
        self.assertAlmostEqual(pooled["all"]["r"], 2/7)
        self.assertEqual(pooled["pairs"]["r"], .5)
        self.assertEqual(pooled["rows"]["t1"]["errors"][0], ("__unmatched__", 24))
        self.assertIsNone(pooled["rows"]["t2"]["all"]["p"])
        self.assertEqual(pooled["rows"]["t2"]["all"]["r"], 0)
        self.assertEqual(pooled["rows"]["t2"]["heads"], [])
        self.assertNotIn("Hard_recog", pooled["rows"])

    def test_bad_sources_block_publication(self):
        for kind in ("taxonomy", "scope", "csv", "duplicate", "matrix", "summary"):
            t, s, c, records = fixture()
            if kind == "taxonomy":
                t["classes"][-1]["model_id"] = 0
            elif kind == "scope":
                s["results"]["pooled_8"]["countries"] = ["SK"]
            elif kind == "csv":
                records[2]["gt"] = 123
            elif kind == "duplicate":
                records[0] = deepcopy(records[1])
            elif kind == "matrix":
                c["TH"]["cells"][0][-1] = 57
            else:
                s["results"]["DE"]["matched_targets"]["p"] = 1
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                report.compile_report(t, s, c, records)

    def test_page_embeds_all_classes_and_escapes_end_tags(self):
        payload = report.compile_report(*fixture())
        payload["classes"][1]["cn_name"] = "</script>测试"
        page = report.html(payload)
        embedded = page.split('id="dataset">')[1].split("</script>")[0]
        self.assertEqual(json.loads(embedded)["classes"], payload["classes"])
        self.assertIn("RC1 历史评测", page)
        self.assertIn("SK 仅有一个批次", page)
        self.assertIn("Warning_SideWalk", page)
        self.assertNotIn("https://", page)
