"""Lossless target transfer and tiny-sign quality gates."""
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from tools import rc12_small_sim as sim


class SimulationTests(unittest.TestCase):
    def test_train_only(self):
        r = dict(name="full_" + "a"*64, image_sha="a"*64, split="train", kind="full",
                 xml_sha="x", path="2M", country="BR")
        entries = [dict(r, split="val"), dict(r, kind="tile"), dict(r, weak=True),
                   dict(r, path="8M"), r, r]
        from io import StringIO
        with patch.object(Path, "open", return_value=StringIO("\n".join(map(json.dumps, entries)))):
            self.assertEqual(list(sim.candidates(Path.cwd())), [r])

    def test_anchor_boundaries(self):
        boxes = [[.5, .5, e/128, e/128] for e in [11, 12, 23, 24]]
        boxes.extend([[.5, .5, .1, .2], [.05, .5, .1, .1]])
        self.assertEqual([(i, e) for i, e, _ in sim.anchors(boxes, 128, 128)],
                         [(1, 12), (2, 23)])

    def test_reject_obliterated_or_flat_sign(self):
        a = np.zeros((20, 20, 3), np.uint8)
        a[:, 10:] = 195
        self.assertIsNone(sim.quality(a, 195-a))
        self.assertIsNone(sim.quality(a, a//3))
        self.assertIsNone(sim.quality(a//10, a//10))

    def test_render_preserves_all_boxes_and_digest(self):
        im = np.full((128, 128, 3), 50, np.uint8)
        cv2.circle(im, (64, 64), 8, (40, 30, 195), -1)
        cv2.rectangle(im, (58, 62), (70, 66), (225, 225, 225), -1)
        data = cv2.imencode(".jpg", im)[1].tobytes()
        label = b"1 0.5 0.5 0.125 0.125\n3 0.25 0.25 0.25 0.25\n"
        r = dict(size=[128, 128], boxes=2, country="AT", name="source",
                 label_sha=sha256(label).hexdigest(), image_sha=sha256(data).hexdigest())
        with patch.object(Path, 'read_bytes', side_effect=[label, data]):
            row, buf = sim.make(Path.cwd(), r)
        self.assertEqual(row['name'], "sim12_" + sha256(buf).hexdigest())
        self.assertNotEqual(row['image_sha'], r['image_sha'])
        self.assertEqual(row['edge'], 16)
        self.assertEqual(row['targets'], [[.5, .5, .125, .125], [.25]*4])
        self.assertEqual(cv2.imdecode(buf, cv2.IMREAD_COLOR).shape, im.shape)
        with patch.object(Path, 'read_bytes', return_value=label + b" "):
            with self.assertRaises(ValueError):
                sim.make(Path.cwd(), r)
