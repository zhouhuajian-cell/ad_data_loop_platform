from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from delivery_export import sign_attributes
from tsr_country import taxonomy, xml_attributes
from train_per_country_heads import map_xml_object_to_class


class QuotaExport(unittest.TestCase):
    def item(self,code):
        attrs=xml_attributes(taxonomy()[code])
        if code=="max_speed":
            attrs["fValue"]="60"
        return {"class":code,"shape":"circle","xml":attrs,"country":"BR","tsr_release":"b"*64,
                "verification":{"fine_code":code,"country":"BR","tsr_release":"b"*64,"needs_review":False}}

    def test_verified_xml_preserves_class(self):
        for code in taxonomy():
            if code=="Other":
                continue
            item=self.item(code)
            attrs=sign_attributes(item,"BR")
            self.assertEqual(map_xml_object_to_class(attrs),code)
            for k,v in item["xml"].items():
                self.assertEqual(attrs[k],v)
            if "TrafficReduceType" in attrs:
                self.assertEqual(attrs["TrafficReduceType"],attrs["trafficReduceSubType"])

    def test_forbid_inconsistent_or_missing_evidence(self):
        for mod in ({"tsr_release":"c"*64},{"country":"TH"},{"shape":""},{"verification":{}},
                    {"xml":{"firstAttribute":"OTHER"}},{"class":"Other"}):
            with self.assertRaises(ValueError):
                sign_attributes(dict(self.item("Ban_NoEntry"),**mod),"BR")
