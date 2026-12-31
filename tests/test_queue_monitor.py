import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import mining_queue as q


class Monitor(unittest.TestCase):
    main = b"/bin/python\0-Bu\0/app/perception_hub.py\0/app/registry.json\0"
    child = b"/bin/python\0-Bu\0/app/perception_hub.py\0--vote\0/tools\0fd\0"

    def probe(self, rows="41, 306\n42, 8038", free=3578, vote=True, parent=41, other=None):
        files={"/proc/41/cmdline":self.main,"/proc/42/cmdline":self.child,
               "/proc/41/environ":b"PERCEPTION_GPU_FRACTION=0.78\0",
               "/proc/42/status":("Name:\tpython\nPPid:\t%d\n"%parent).encode()}
        files.update(other or {})
        def read(p):
            if str(p) not in files:
                raise FileNotFoundError(str(p))
            return files[str(p)]
        with patch.object(q.subprocess,"check_output",side_effect=["12282, %d"%free,rows]), \
             patch.object(q.Path,"read_bytes",read):
            return q.memory_wait(vote)

    def test_single_hub_and_vote_in_any_order(self):
        self.assertEqual(self.probe(),"")
        self.assertEqual(self.probe("42, 8038\n41, 306",vote=False),"")

    def test_budget_and_floor(self):
        threshold=int(12282*.78)+1536-306-8038
        self.assertEqual(self.probe(free=threshold),"")
        self.assertIn("等待显存",self.probe(free=threshold-1))
        self.assertIn("等待显存",self.probe("41, 306\n42, 9900",free=2047))

    def test_wrong_parent_path_and_second_hub(self):
        self.assertEqual(self.probe(parent=9),q.MONITOR_DOWN)
        for other in (self.main,self.child.replace(b"/app/",b"/different/")):
            self.assertEqual(self.probe(other={"/proc/42/cmdline":other}),q.MONITOR_DOWN)
        self.assertEqual(self.probe("42, 8038"),q.MONITOR_DOWN)
        self.assertEqual(self.probe(other={"/proc/42/status":b"PPid: error"}),q.MONITOR_DOWN)

    def test_foreign_memory_not_subtracted(self):
        self.assertIn("等待显存",self.probe("41, 306\n51, 8038",other={"/proc/51/cmdline":b"/bin/python\0/train.py\0"}))

    def test_invalid_telemetry(self):
        for rows in ("41, N/A","41, 306\n41, 306","41, -8"):
            self.assertEqual(self.probe(rows),q.MONITOR_DOWN)
        self.assertEqual(self.probe(free=15000),q.MONITOR_DOWN)
        with patch.object(q.subprocess,"check_output",side_effect=subprocess.TimeoutExpired("gpu",3)):
            self.assertEqual(q.memory_wait(True),q.MONITOR_DOWN)
