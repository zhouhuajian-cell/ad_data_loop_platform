import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))

import numpy as np
import clip_evidence
import clip_static_obstacle_worker as static


class Values:
    def __init__(self, values): self.values = values
    def cpu(self): return self
    def tolist(self): return self.values


def test_evidence_frames_exclude_below_threshold(monkeypatch):
    monkeypatch.setattr(clip_evidence, 'read_matching_frame', lambda _: np.zeros((100,100,3), dtype=np.uint8))
    scores = [0.05, 0.20, 0.14, 0.30]
    class Model:
        def predict(self, images, **kwargs):
            for score in scores:
                yield SimpleNamespace(boxes=SimpleNamespace(
                    xyxy=Values([[10, 10, 30, 30]]), conf=Values([score]), cls=Values([0])))
    observations, raw_count, _ = static.predict_clip(Model(), {0:'traffic cone'},
                                                      [{'index': i} for i in range(4)])
    assert raw_count == 4
    assert len(observations) == 1
    item = observations[0]
    assert item['evidence_frames'] == [2, 4]
    assert item['actual_frame_indices'] == [1, 3]
    assert item['detections'] == 2 and item['raw_detections'] == 4
    assert [box['frame_index'] for box in item['boxes']] == [3, 1]
    assert item['per_frame_max']['1'] == 0.05
