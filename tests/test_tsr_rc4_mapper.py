"""Official class round trips and historic XML dialects. No remote training data."""
from pathlib import Path
import random
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from train_per_country_heads import collect_crops_from_batches, map_xml_object_to_class
from tsr_country import taxonomy, xml_attributes


class OfficialMapper(unittest.TestCase):
    def test_all_35_codes_round_trip(self):
        classes = taxonomy()
        self.assertEqual(len(classes), 35)
        for code, entry in classes.items():
            with self.subTest(code=code):
                attrs = xml_attributes(entry)
                self.assertEqual(map_xml_object_to_class(attrs), code)
                self.assertEqual(list(attrs.values()), [s.strip() for s in entry["xml_tag"].split("|")])
                if attrs["firstAttribute"] == "BAN":
                    for alias in ("PROHIBIT", "PROHIBITION"):
                        self.assertEqual(map_xml_object_to_class(dict(attrs, firstAttribute=alias)), code)

    def test_historical_and_official_reduce_fields(self):
        attrs = dict(firstAttribute="LIMIT", LimitType="SPEED", type="RELEASE",
                     LimitTypeOverseas="TrafficReduce")
        for field in ("trafficReduceSubType", "TrafficReduceSubType", "TrafficReduceType",
                      "trafficReduceType", "LimitTypeOverseasTrafficReduce",
                      "limitTypeOverseasTrafficReduce", "secondAttribute", "subType"):
            with self.subTest(field=field):
                self.assertEqual(map_xml_object_to_class(dict(attrs, **{field:"NonMotorizedArea"})),
                                 "E_SIGN_BICYCLE_STREET_END")
        same = dict(attrs, trafficReduceSubType="NonMotorizedArea", TrafficReduceType="non_motorized_area",
                    secondAttribute="SPEED")
        self.assertEqual(map_xml_object_to_class(same), "E_SIGN_BICYCLE_STREET_END")
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            map_xml_object_to_class(dict(same, TrafficReduceType="PedestrianOrChild"))

    def test_real_positives_only_and_conflicts_propagate(self):
        # Temporary fixture resides in the local checkout. The collector checks
        # for matching filenames and reads only XML during this stage.
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            directory = Path(folder)
            root = ET.Element("Image")
            signs = ET.SubElement(ET.SubElement(root, "LabelInfo"), "TrafficSign")
            attrs = dict(shape="CIRCLE", firstAttribute="PROHIBIT", LimitType="Ban_NOENTRY",
                         edgePts00X="0", edgePts00Y="0", edgePts01X="45", edgePts01Y="45")
            for flag, virtual in (("POS","false"), ("QPOS","false"), ("NEG","false"), ("POS","TRUE")):
                ET.SubElement(signs, "Object", **attrs, labelType=flag, isVirtualScene=virtual)
            xml = directory/"sample.xml"
            xml.with_suffix(".jpg").touch()
            doc = ET.ElementTree(root)
            doc.write(xml)
            samples = collect_crops_from_batches([directory], rng=random.Random(0))
            self.assertEqual({k:len(v) for k,v in samples.items()}, {"Ban_NoEntry":1})
            ET.SubElement(signs, "Object", labelType="POS", firstAttribute="LIMIT", LimitType="SPEED",
                          type="MAXSPEED", LimitTypeOverseas="TrafficReduce",
                          trafficReduceSubType="ResidentialArea", TrafficReduceType="OTHER")
            doc.write(xml)
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                collect_crops_from_batches([directory], rng=random.Random(0))
