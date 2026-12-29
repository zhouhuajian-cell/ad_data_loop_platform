import unittest
from xml.etree.ElementTree import Element, SubElement, tostring

from tools.rc12_readability import classify, review


class ReadabilityTest(unittest.TestCase):
    def setUp(self):
        self.a = dict(firstAttribute="LIMIT", LimitType="SPEED", type="MAXSPEED",
                      LimitTypeOverseas="no", labelType="POS", isVirtualScene="false",
                      definition="obvious", fValue="50.00", isCovered="Level0",
                      edgePts00X="5", edgePts00Y="6", edgePts01X="12", edgePts01Y="18")

    def test_clear_requires_matching_number(self):
        self.assertEqual(classify(self.a, 50)[0], "clear")
        for n in (None, 60):
            self.assertEqual(classify(self.a, n)[0], "unknown")

    def test_proxy_requires_explicit_fuzzy_without_reading(self):
        fuzzy = dict(self.a, definition="fuzzy", fValue="0.00")
        self.assertEqual(classify(fuzzy, None)[0], "unreadable_proxy")
        for attrs in [dict(fuzzy, type="UNKNOWN"), dict(fuzzy, fValue="50"),
                      dict(fuzzy, LimitTypeOverseas="Zone"),
                      dict(self.a, isCovered="Level2", fValue="0")]:
            self.assertEqual(classify(attrs, None)[0], "unknown")

    def test_join_rejects_missing_and_abstains_on_ambiguous_boxes(self):
        xml = Element("Image")
        signs = SubElement(xml, "TrafficSign")
        row = dict(sha="a" * 64, code="max_speed", box=[5, 6, 12, 18], number=50)
        with self.assertRaises(ValueError):
            list(review([row], tostring(xml)))
        SubElement(signs, "Object", self.a)
        clear = next(review([row], tostring(xml)))
        self.assertFalse(clear["verified_truth"])
        self.assertEqual((clear["sha"], clear["box"]), (row["sha"], row["box"]))
        SubElement(signs, "Object", self.a)
        item = next(review([row], tostring(xml)))
        self.assertEqual(item["readability"], "unknown")
        self.assertIsNone(item["number"])
