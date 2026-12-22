import hashlib
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bump_stream as stream
import source_frames


class BumpStreamTest(unittest.TestCase):
    def test_prepared_windows_use_same_pixels_and_order(self):
        from modular_bump import active_windows
        from road_evidence import _ramp, _transverse

        p = "/video.mp4/.ad-ref-v1/version/5/frame.jpg"
        frame = np.random.default_rng(12).integers(
            0, 256, (360, 640, 3), dtype=np.uint8
        )
        with patch.object(source_frames, "reader") as reader:
            r = reader.return_value
            r.is_vin.return_value = False
            r._video_parts.return_value = ("/video.mp4", "version", 5)
            r._decode.return_value = frame
            im, _ = stream.read(p, None, [64, 64, 3])
        expected = [
            (box, crop.resize((64, 64), 3).tobytes())
            for box, crop in active_windows(im)
        ]
        self.assertTrue(expected)
        self.assertEqual(expected, [(box, c.tobytes()) for box, c in im._bump_windows])
        im._bump_proposal = (0, False)
        with patch("frame_road_objects.transverse", side_effect=AssertionError), patch(
            "perception_schedule.raised_crossing", side_effect=AssertionError
        ):
            self.assertEqual(_transverse(im), 0)
            self.assertFalse(_ramp(im))

    def test_direct_rgb_and_delivery_identity(self):
        p = "/video.mp4/.ad-ref-v1/version/5/frame.jpg"
        frame = np.random.default_rng(23).integers(0, 256, (80, 120, 3), dtype=np.uint8)
        with patch.object(source_frames, "reader") as reader, patch.object(
            cv2, "imencode", side_effect=AssertionError
        ):
            r = reader.return_value
            r.is_vin.return_value = False
            r._video_parts.return_value = ("/video.mp4", "version", 5)
            r._decode.return_value = frame
            im, meta = stream.read(p, None)
            np.testing.assert_array_equal(np.asarray(im), frame[:, :, ::-1])
            self.assertIsNone(meta["sha256"])
            r._decode.assert_called_once_with("/video.mp4", "version", 5)
            r._video_parts.side_effect = OSError("stale reference")
            self.assertIsNone(stream.read(p, None))
            r.is_vin.return_value = True
            self.assertEqual(stream.read(p, str), p)
        expected = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]
        self.assertEqual(
            stream.delivery_digest(im), hashlib.sha256(expected).hexdigest()
        )

    def test_batch_scope_and_dedup(self):
        a = Image.new("RGB", (10, 10))
        b = a.copy()
        b.putpixel((2, 2), (1, 0, 0))
        unique, order = stream.unique_regions([a, b, b.copy(), a.copy()])
        self.assertEqual(len(unique), 2)
        self.assertEqual(order, [0, 1, 1, 0])
        with stream.current_batch(
            [(a, dict(path="a", raw_video=True)), (b, dict(path="b", raw_video=True))]
        ):
            self.assertIs(stream.adjacent("a", "b", None), b)
        self.assertIs(stream.adjacent("a", "b", lambda ref: (None, a)), a)

    def test_opt_in_is_scoped(self):
        cfg = dict(
            mode="object",
            labels=["减速带"],
            directory="path",
            reuse_tags=False,
            fusion_preview=True,
            road_evidence=True,
            inference_service=True,
        )
        with patch.dict("os.environ", UE5_BUMP_STREAM="1"):
            stream.configure(cfg)
            self.assertEqual(cfg["bump_stream"], stream.VERSION)
            for key, value in [
                ("project", "test"),
                ("reuse_tags", True),
                ("labels", ["锥桶"]),
                ("target", "other"),
            ]:
                disabled = dict(cfg, **{key: value})
                stream.configure(disabled)
                self.assertNotIn("bump_stream", disabled)
        with patch.dict("os.environ", UE5_BUMP_STREAM="0"):
            stream.configure(cfg)
            self.assertNotIn("bump_stream", cfg)
