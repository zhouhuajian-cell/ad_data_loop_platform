import json
import tempfile
import unittest
from pathlib import Path

from tools.tsr_p0_report import summarize, write_html


TEMPLATE = Path(__file__).resolve().parents[1] / "dashboard/static/tsr-p0/index.html"
INFO = dict(job_id="test", country="RO", source_job="fixture", scanned=10,
            excluded=1, valid=9, detected=6, boxes=8, candidates=5,
            batch_size=2, state="running", controls=True)
STATS = dict(pending=1, running=1, done=1, failed=2)
BAD = dict(rendered=True, reason="pixel", route="exception", passed=False)
OK = dict(rendered=True, reason="", route="ok", passed=True)
RESULTS = [
    dict(frame_id="a"*64, batch_id=1, status="passed", reason="", attempts=[BAD, OK]),
    dict(frame_id="b"*64, batch_id=1, status="failed", reason="pixel", attempts=[BAD, BAD]),
    dict(frame_id="c"*64, status="failed", reason="timeout", attempts=[]),
]


class ReportTest(unittest.TestCase):
    def test_partial(self):
        r = summarize(INFO, RESULTS + RESULTS[:1], STATS)
        c = r["counts"]
        self.assertEqual(c["queued"] + c["running"] + c["done"], c["candidates"])
        self.assertEqual((c["done"], c["failed"], c["qc_passed"]), (3, 2, 1))
        self.assertEqual((c["attempts"], c["rendered"], c["recovered"],
                          c["exceptions"]), (4, 2, 1, 1))
        self.assertEqual(r["reasons"], {"pixel": 1, "timeout": 1})
        self.assertEqual([b["total"] for b in r["batches"]], [2, 2, 1, None])
        self.assertEqual([b["done"] for b in r["batches"]], [2, 0, 0, 1])
        self.assertNotIn("target", r)

    def test_complete(self):
        results = RESULTS + [
            dict(frame_id=k*64, batch_id=i, status="passed", attempts=[OK])
            for k, i in (("d", 2), ("e", 3))]
        r = summarize(dict(INFO, target=7), results,
                      dict(pending=0, running=0, done=3, failed=2))
        c = r["counts"]
        self.assertEqual(c["qc_passed"] + c["failed"], c["candidates"])
        self.assertEqual(sum(b["done"] for b in r["batches"]), c["done"])
        self.assertEqual(r["target"], 7)
        self.assertEqual(c["delivered"], 0)

    def test_readback(self):
        for flag in (False, "true", 1, True):
            r = summarize(INFO, RESULTS, STATS, dict(count=1, readback=flag))
            self.assertEqual(r["counts"]["delivered"], int(flag is True))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            summarize(INFO, RESULTS + [dict(RESULTS[0], status="failed")], STATS)
        with self.assertRaises(ValueError):
            summarize(INFO, [dict(RESULTS[0], batch_id=0)], STATS)

    def test_html(self):
        note = '</ScRiPt><script>alert("x")</script><!--\u2028中文\\'
        report = summarize(INFO, RESULTS, STATS, samples=[{"note": note}])
        report["reasons"]["__proto__"] = 1
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.html"
            write_html(report, TEMPLATE, output)
            html = output.read_text(encoding="utf-8")
            self.assertEqual(html.lower().count("</script>"), 2)
            quoted = html.split("window.TSR_REPORT=JSON.parse(", 1)[1].split(");</script>", 1)[0]
            self.assertNotIn("<", quoted)
            self.assertEqual(json.loads(json.loads(quoted)), report)
            self.assertLess(html.index("window.TSR_REPORT="), html.index("'use strict'"))
            with self.assertRaises(ValueError):
                write_html(dict(report, bad=float("nan")), TEMPLATE, output)
            self.assertEqual(output.read_text(encoding="utf-8"), html)


if __name__ == "__main__":
    unittest.main()
