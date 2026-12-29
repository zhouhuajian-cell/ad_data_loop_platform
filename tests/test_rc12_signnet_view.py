"""Synthetic fixtures only. No private inputs are needed."""
from copy import deepcopy
import json
import shutil
import subprocess
import unittest

from tools import rc12_signnet_view as view


def example():
    codes = ["Other", "max_speed"] + [f"test_{i}" for i in range(2, 35)] + ["Hard_recog"]
    catalog = [dict(code=k, source_id=i, cn_name="测试类别" + str(i),
                    type={"Other": "other", "Hard_recog": "hard_recog"}.get(k, "business"),
                    model_id=i if i < 35 else None) for i, k in enumerate(codes)]
    train = {k: 30 for k in codes if k != "test_4"}
    rows = {k: dict(tp=0, fp=0, fn=0, confusions={}) for k in codes}
    rows["max_speed"].update(tp=3, fp=1, fn=2, confusions={"Other": 1, "missed": 1})
    rows["Other"].update(tp=5, fp=1, fn=1)
    rows["Hard_recog"].update(tp=2, fp=0, fn=0)
    rows["test_2"].update(fp=1, fn=1, confusions={"max_speed": 1})
    rows["test_4"].update(fn=1)
    e2e = dict(classes=rows, frames=5, gt=7, tp=3, fp=2, fn=4, number_n=4, number_ok=2)
    crop = deepcopy(e2e)
    crop["classes"]["max_speed"].update(tp=4, fn=1, confusions={"Other": 1})
    crop.update(tp=4, fn=3, number_ok=3)
    return dict(taxonomy=catalog, train_counts=train,
                panels=dict(crop=dict(all=crop, AT=crop), end_to_end=dict(all=e2e, AT=e2e)))


def raw(data):
    return json.dumps(data).encode()


class ViewTests(unittest.TestCase):
    def test_panels_retain_distinct_denominators(self):
        data = view.prepare(raw(example()))
        e = data["panels"]["end_to_end"]["all"]
        self.assertEqual((e["gt"], e["p"], e["r"], e["number_rate"]), (7, .6, 3/7, .5))
        self.assertEqual((e["labeled"], e["hit"]), (3, 1))
        self.assertEqual(e["rows"]["Hard_recog"]["r"], 1)
        self.assertEqual(e["rows"]["test_2"]["r"], 0)
        self.assertIsNone(e["rows"]["test_4"]["r"])
        self.assertIsNone(e["rows"]["test_3"]["p"])
        self.assertEqual(data["panels"]["crop"]["AT"]["number_rate"], .75)

    def test_missing_number_not_zero(self):
        x = example()
        x["panels"]["crop"]["all"].update(number_n=0, number_ok=0)
        self.assertIsNone(view.prepare(raw(x))["panels"]["crop"]["all"]["number_rate"])

    def test_invalid_counts_or_taxonomy(self):
        for field, value in (("gt", 17), ("tp", 4), ("fp", -1), ("fn", True), ("number_n", 7), ("number_ok", 4)):
            x = example()
            x["panels"]["end_to_end"]["all"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                view.prepare(raw(x))
        x = example()
        x["taxonomy"].pop()
        with self.assertRaises(ValueError):
            view.prepare(raw(x))
        with self.assertRaises(ValueError):
            view.prepare(b'{"rows":[],"rows":[]}')

    def test_safe_offline_page(self):
        x = example()
        x["taxonomy"][0]["cn_name"] = "</script>测试"
        html = view.render(raw(x))
        payload = html.split('type="application/json">')[1].split("</script>")[0]
        self.assertEqual(json.loads(payload)["catalog"]["Other"]["cn_name"], "</script>测试")
        self.assertIn("IoU ≥ 0.5", html)
        self.assertNotIn("https://", html)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_browser_logic(self):
        html = view.render(raw(example()))
        payload = html.split('type="application/json">')[1].split("</script>")[0]
        code = html.split("<script>")[1].split("</script>")[0]
        before = """
const assert=require('node:assert/strict');
const fields={payload:{textContent:PAYLOAD},search:{value:''}};
const document={getElementById(k){return fields[k]??={dataset:{},setAttribute(){},querySelectorAll(){return []}}}};
""".replace("PAYLOAD", json.dumps(payload))
        after = """
const rowCount=()=>fields.rows.innerHTML.split('<tr>').length-1;
assert.equal(rowCount(),36);
fields.rows.onclick({target:{dataset:{code:'max_speed'}}});
assert.ok(fields.rows.innerHTML.includes("未匹配"));
assert.ok(fields.number.innerHTML.includes('50.0%'));
fields.crop.onclick();
assert.ok(fields.number.innerHTML.includes('75.0%'));
fields.country.value='AT';fields.country.onchange();
assert.equal(rowCount(),36);
fields.filter.value='missed';fields.filter.onchange();
assert.equal(rowCount(),1);
fields.filter.value='all';fields.search.value='max_speed';fields.search.oninput();
assert.equal(rowCount(),1);
fields.rows.onclick({target:{dataset:{code:'max_speed'}}});
assert.ok(fields.rows.innerHTML.includes('class="detail"'));
"""
        result = subprocess.run(["node", "-"], input=(before + code + after).encode(),
                                capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
