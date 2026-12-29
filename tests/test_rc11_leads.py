import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import rc11_leads as leads


class LeadTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(leads.parse('1789456789.123'),{1789456789123})
        self.assertEqual(leads.parse('188_1789456789123_13_0'),{1789456789123})
        self.assertEqual(leads.parse('foreign'),set())
        self.assertIsNone(leads.nearest([100,104],102))
        self.assertEqual(leads.nearest([100,104],103),104)

    def test_scope_guard(self):
        t = 1789456789123
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root/'1789456789.129.jpg').touch()
            (root/'Thumbs.db').touch()
            with patch.object(leads,'verify_pair',return_value={'geometry_support':True}) as verify:
                close = leads.scan(root,{t:'a'},{t:1})
                self.assertEqual(len(close['nearby']),1)
                self.assertFalse(close['nearby'][0]['verified_truth'])
                self.assertEqual(close['exact_ms'],0)
                self.assertEqual(close['same_second'],1)
                self.assertEqual(leads.scan(root,{t:'a'},{t:2})['nearby'],[])
                self.assertEqual(leads.scan(root,{t:'a'},{t:1,t+7:1})['nearby'],[])
                (root/'prefix_1789456789.129.jpg').touch()
                self.assertEqual(leads.scan(root,{t:'a'},{t:1})['nearby'],[])
                self.assertEqual(verify.call_count,1)


if __name__=='__main__':
    unittest.main()
