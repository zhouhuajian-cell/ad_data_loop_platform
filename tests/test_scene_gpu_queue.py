import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import mining_queue as queue


class MiningQueue(unittest.TestCase):
    def test_memory_fail_closed_and_reserve(self):
        with patch.object(queue.subprocess,"check_output",side_effect=OSError()):
            self.assertIn("监测不可用",queue.memory_wait(False))
        for vote,free,wait in [(False,700,True),(False,9000,False),(True,9000,True),(True,11900,False)]:
            with patch.object(queue.subprocess,"check_output",side_effect=["12282, %s"%free,""]):
                self.assertEqual(bool(queue.memory_wait(vote)),wait)

    def test_exclusion_and_recovery(self):
        with TemporaryDirectory() as temp, patch.object(queue,"snapshot",return_value=[{"job":"a"}]), patch.object(queue,"memory_wait") as check:
            root=Path(temp)
            with queue.permit(root,"b") as lock:
                self.assertIsNone(lock)
            check.assert_not_called()
            check.return_value="等待显存"
            with queue.permit(root,"a") as lock:
                self.assertIsNone(lock)
            self.assertEqual(json.loads((root/".mining-wait").read_text())["reason"],"等待显存")
            check.return_value=""
            with queue.permit(root,"a") as first:
                self.assertIsNotNone(first)
                with queue.permit(root,"a") as second:
                    self.assertIsNone(second)
            with queue.permit(root,"a") as restarted:
                self.assertIsNotNone(restarted)
            self.assertFalse((root/".mining-wait").exists())
