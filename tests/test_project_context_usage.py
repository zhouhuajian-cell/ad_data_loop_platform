import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import project_context_usage as usage


def event(n, window=1000, ordinal=True):
    data={'timestamp':'2026-12-29T09:29:00Z'}
    if ordinal:
        data['ordinal']=84
    data.update(type='event_msg',payload=dict(type='token_count',info={
        'model_context_window':window, 'last_token_usage':{'total_tokens':n},
        'total_token_usage':{'total_tokens':10000000}}))
    return json.dumps(data).encode()


class UsageTests(unittest.TestCase):
    def test_strictly_above(self):
        self.assertFalse(usage.from_event(event(900))['handoff_due'])
        self.assertTrue(usage.from_event(event(901,ordinal=False))['handoff_due'])
        self.assertTrue(usage.from_event(event(900001,1000000))['handoff_due'])
        self.assertFalse(usage.from_event(event(40))['handoff_due'])

    def test_unknown_is_not_zero(self):
        for b in (b'{}',b'not json',event(0),event(True),event(900,0),event(900)[:-5]):
            self.assertIsNone(usage.from_event(b))
        with patch.dict(os.environ,{'CODEX_THREAD_ID':''}):
            self.assertIsNone(usage.read()['handoff_due'])

    def test_read_last_valid_counter_only(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'test.jsonl'
            p.write_bytes(event(94)+b'\n'+event(934)+b'\n'+b'x'*200000+b'\n'+event(1)[:50])
            self.assertEqual(usage.latest(p)['used'],934)
            p.write_bytes(event(120)+b'\n'+event(920))
            self.assertEqual(usage.latest(p)['used'],920)

    def test_only_current_session(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            self.assertIsNone(usage.locate(root,'../../'))
            thread='01900000-0000-7000-8000-000000000001'
            from datetime import datetime,timezone
            day=datetime.fromtimestamp(int('019000000000',16)/1000,timezone.utc)
            folder=root/day.strftime('%Y/%m/%d')
            folder.mkdir(parents=True)
            (folder/'rollout-xyz-another.jsonl').write_bytes(event(999))
            self.assertIsNone(usage.locate(root,thread))
            file=folder/('rollout-sample-'+thread+'.jsonl')
            file.write_bytes(event(102))
            self.assertEqual(usage.latest(usage.locate(root,thread))['used'],102)


if __name__=='__main__':
    unittest.main()
