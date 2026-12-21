import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import frame_screen as fs


class FeedbackIntegration(unittest.TestCase):
    def test_uninformative_feedback_stays_cold(self):
        from frame_feedback import feedback
        x=np.ones((8,2))
        _, cutoff=feedback(x,[0]*4+[1]*4,x,guard=True)
        self.assertEqual(cutoff,0)

    def test_isolation_and_ranking(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(fs,"ROOT",Path(tmp)):
            d=Path(tmp)/"task"
            d.mkdir()
            cfg=dict(group="alpha",mode="image",reference_sha256="abc",expand=True)
            fs.dump(d/"config.json",cfg)
            rows=[]
            images=[]
            for i in range(8):
                path=d/f"{i}.png"
                image=Image.new("RGB",(40,40),(i,0,0))
                images.append(image)
                image.save(path)
                rows.append(dict(path=str(path),sha256=fs.sha(path.read_bytes())))
            fs.dump(d/"rows.json",rows)
            fs.dump(d/"approved.json",[r["sha256"] for r in rows[:4]])
            fs.dump(d/"excluded.json",[r["sha256"] for r in rows[4:]])
            m=Mock()
            def features(batch):
                result=Mock()
                result.cpu().numpy.return_value=np.array([[1,0] if im.getpixel((0,0))[0]<4 else [0,1] for im in batch])
                return result
            m.features.side_effect=features
            for change in (dict(group="beta"),dict(reference_sha256="xyz"),dict(expand=False)):
                self.assertIsNone(fs.reviewed_features(m,dict(cfg,**change)))
            examples=fs.reviewed_features(m,cfg)
            self.assertEqual(cfg["feedback_counts"],[4,4])
            hits=[[dict(priority=True)] for _ in images]
            fs.apply_feedback(m,examples,images,hits)
            self.assertEqual([h[0]["priority"] for h in hits],[True]*4+[False]*4)
            images[1].save(rows[0]["path"])
            self.assertIsNone(fs.reviewed_features(m,cfg))
