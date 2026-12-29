import ast
import hashlib
import json
import unittest
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring

from tools import rc12_sign_data as data


ROOT = Path(__file__).resolve().parents[1]
CODES = {r["code"] for r in json.loads((ROOT / "configs/tsr/rc12_36.json").read_bytes())["classes"]
         if r["model_id"] is not None}


def sign(**kwargs):
    attrs = dict(labelType="POS", isVirtualScene="false", firstAttribute="LIMIT", LimitType="SPEED",
                 type="MAXSPEED", definition="obvious", isCovered="Level0", fValue="80.00",
                 edgePts00X="1.5", edgePts00Y="2", edgePts01X="15", edgePts01Y="17")
    return {**attrs, **kwargs}


def parsed(*objects):
    node = SubElement(Element("Image"), "LabelInfo")
    signs = SubElement(node, "TrafficSign")
    for attrs in objects:
        SubElement(signs, "Object", attrs)
    return data.parse_objects(tostring(node), (100, 50), CODES)


class SignDataTest(unittest.TestCase):
    def test_mapping_function_is_frozen(self):
        for module in ("train_per_country_heads", "rc12_sign_data"):
            source = (ROOT / "tools" / (module + ".py")).read_text(encoding="utf8")
            node = next(n for n in ast.parse(source).body
                        if getattr(n, "name", "") == "map_xml_object_to_class")
            definition = ast.get_source_segment(source, node)
            self.assertEqual(hashlib.sha256(definition.encode()).hexdigest(), data.MAPPER_HASH)

    def test_triangle_uses_all_vertices(self):
        triangle=sign(shape="TRIANGLE",edgePts00X="25",edgePts00Y="5",
                      edgePts01X="44",edgePts01Y="31",edgePts02X="6",edgePts02Y="32")
        self.assertEqual(parsed(triangle)[0][0][0],(6,5,44,32))
        self.assertEqual(parsed(dict(triangle,edgePts00Y="34",edgePts01Y="5"))[0][0][0],(6,5,44,34))
        for value in ["nan","-1","bad","101"]:
            self.assertEqual(parsed(dict(triangle,edgePts02X=value))[0],[])
        del triangle["edgePts02Y"]
        self.assertEqual(parsed(triangle)[0],[])

    def test_pixel_box_and_code(self):
        self.assertEqual(parsed(sign())[0], [((1.5, 2., 15., 17.), "max_speed", 80)])
        self.assertEqual(parsed(sign(type="RELEASE"))[0][0][1:], ("non_speed", 80))
        for fields, expected in [
                (dict(firstAttribute="WARNING", LimitType="WARNING_SIDEWALK"), "Warning_SideWalk"),
                (dict(firstAttribute="BAN", LimitType="Ban_NOENTRY"), "Ban_NoEntry"),
                (dict(firstAttribute="INDICATE"), "Other"),
                (dict(type="MINSPEED"), "Other"),
                (dict(LimitTypeOverseas="TrafficReduce", trafficReduceSubType="ResidentialArea"),
                 "E_SIGN_RESIDENTIAL_ZONE_START")]:
            self.assertEqual(parsed(sign(**fields))[0][0][1:], (expected, None))

    def test_no_number_fabrication(self):
        for fields in [dict(fValue="0"), dict(fValue="80.5"), dict(fValue="NaN"),
                       dict(isCovered="Level1"), dict(type="UNKNOWN"), dict(definition="fuzzy")]:
            self.assertEqual(parsed(sign(**fields))[0][0][1:], ("max_speed", None))

    def test_exclude_invalid_uncertain_and_virtual(self):
        rows, counts = parsed(sign(), sign(), sign(labelType="QPOS"), sign(isVirtualScene="true"),
                              sign(edgePts00X="nan"), sign(edgePts01X="101"), sign(edgePts01Y="1"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(counts, dict(duplicate=1, not_pos=1, virtual_or_unspecified=1, invalid_box=3))

    def test_only_selected_splits_and_no_leakage(self):
        train = dict(path="a/1.jpg", sha="1" * 64, xml_sha="2" * 64, status="train", country="BR")
        val = dict(train, path="b/2.jpg", sha="3" * 64, status="val")
        self.assertEqual(data.select(map(json.dumps, [train, val, dict(status="held")])), [train, val])
        for fields in [dict(path="a/2.jpg"), dict(sha=train["sha"]), dict(path="../1.jpg")]:
            with self.assertRaises(ValueError):
                data.select(map(json.dumps, [train, {**val, **fields}]))
