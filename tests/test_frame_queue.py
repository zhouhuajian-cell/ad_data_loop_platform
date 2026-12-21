import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import frame_screen as f


class QueueTest(unittest.TestCase):
    def test_prefetch(self):
        stop=Mock()
        stop.exists.return_value=False
        with patch.object(f,"_read_candidate",side_effect=lambda x: x if x!=7 else None):
            batches=list(f.prefetched(iter(range(15)),stop))
            self.assertEqual([len(b) for b in batches],[6,6,3])
            self.assertEqual(sum(batches,[]),list(range(7))+[None]+list(range(8,15)))
            stop.exists.return_value=True
            self.assertEqual(list(f.prefetched(iter(range(15)),stop)),[])

    def test_task_fields(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(f,"ROOT",Path(tmp)):
            folder=Path(tmp)/("a"*32)
            folder.mkdir()
            cfg=dict(mode="object",labels=["item"],group_name="group",directory="/test",
                     source_format="image",source_files=601,stride=3,limit=0,policy=f.POLICY)
            state=dict(id=folder.name,created=10,state="review",scanned=201,matched=6,unreadable=3,config=cfg)
            f.dump(folder/"status.json",state)
            row=f.task_rows()[0]
            self.assertEqual((row["module"],row["frames"],row["n"]),("CLEAN",201,6))
            self.assertEqual(row["screen"]["target"],"item")
            self.assertFalse(row["training_eligible"])
            state.update(state="queued",scanned=0,pid=1)
            with patch.object(f,"status",return_value=state):
                self.assertEqual(f.task_rows()[0]["frames"],201)
