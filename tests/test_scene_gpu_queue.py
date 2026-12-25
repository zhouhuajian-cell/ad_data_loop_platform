import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import mining_queue as queue


class MiningQueue(unittest.TestCase):
    def test_partial_status_and_stale_note_do_not_break_snapshot(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)/"clip_flow"
            root.mkdir()
            frame=root.parent/"frame_screen"/"pending"
            frame.mkdir(parents=True)
            for raw in [b"{",b"null",b'{"state":"queued","config":{"mode":"object"}}',b'\xff']:
                (frame/"status.json").write_bytes(raw)
                self.assertEqual(queue.snapshot(root),[])
            (root/".mining-wait").write_bytes(b"{")
            self.assertEqual(queue.wait_note(root,"a",0),{})

    def test_monitor_backoff_alert_reset(self):
        with TemporaryDirectory() as temp, patch.object(queue,"snapshot",return_value=[{"job":"a"}]), patch.object(
                queue,"memory_wait",return_value=queue.MONITOR_DOWN) as check, patch.object(queue.time,"time") as now:
            root=Path(temp)
            for tick in (0,1,2,6,14,24,29,30):
                now.return_value=100+tick
                with queue.permit(root,"a") as lease:
                    self.assertIsNone(lease)
                note=queue.wait_note(root,"a",100+tick)
                self.assertEqual(note["monitor_alert"],tick>=30)
            self.assertEqual(check.call_count,6)
            self.assertEqual(note["monitor_seconds"],30)
            self.assertEqual(queue.wait_note(root,"b",130),{})
            now.return_value=140
            check.return_value=""
            with queue.permit(root,"a") as lease:
                self.assertIsNotNone(lease)
            self.assertFalse((root/".mining-wait").exists())

    def test_memory_fail_closed_and_reserve(self):
        with patch.object(queue.subprocess,"check_output",side_effect=OSError()):
            self.assertIn("监测不可用",queue.memory_wait(False))
        for vote,free,wait in [(False,700,True),(False,9000,True),(False,11900,False),(True,9000,True),(True,11900,False)]:
            with patch.object(queue.subprocess,"check_output",side_effect=["12282, %s"%free,""]):
                self.assertEqual(bool(queue.memory_wait(vote)),wait)

    def test_live_hub_limit_and_resident_memory(self):
        for limit,vote,wait in [(.54,False,False),(.78,False,True),(.54,True,True)]:
            with patch.object(queue.subprocess,"check_output",side_effect=["12282, 4100","42, 4850"]), \
                    patch.object(queue.Path,"read_bytes",side_effect=[b"/app/perception_hub.py\0",
                        ("PERCEPTION_GPU_FRACTION="+str(limit)).encode()]):
                self.assertEqual(bool(queue.memory_wait(vote)),wait)
        with patch.object(queue.Path,"read_bytes",return_value=b"PERCEPTION_GPU_FRACTION=nan"):
            with self.assertRaises(ValueError):
                queue.hub_fraction(42)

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
