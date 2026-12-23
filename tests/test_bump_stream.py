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
    @patch.dict("os.environ", UE5_BUMP_ROUTER="/test/router.pt")
    def test_routed_windows_keep_selected_order(self):
        path = "/video.mp4/.ad-ref-v1/version/5/frame.jpg"
        im = Image.new("RGB", (320, 240))
        windows = [((i, 0, i+10, 10), Image.new("RGB", (10, 10), (i, 0, 0))) for i in range(3)]
        with patch.object(source_frames, "reader") as reader, \
             patch.object(stream, "raw_rgb", return_value=im), \
             patch.object(stream._geometry, "submit"), \
             patch("modular_bump.active_windows", return_value=windows), \
             patch("bump_router.route", return_value=windows[::2]) as route:
            reader.return_value.is_vin.return_value = False
            image, _ = stream.read(path, None, [64, 64, 3])
        route.assert_called_once_with(im, path, windows, "/test/router.pt")
        self.assertEqual([crop.getpixel((0,0))[0] for _, crop in image._bump_windows], [0, 2])

    # This case asserts the unfiltered window order on hosts with or without weights.
    @patch.dict("os.environ", UE5_BUMP_ROUTER="")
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
            reused = dict(cfg, reuse_tags=True)
            stream.configure(reused)
            self.assertEqual(reused["bump_stream"], stream.VERSION)
            for key, value in [
                ("project", "test"),
                ("labels", ["锥桶"]),
                ("target", "other"),
            ]:
                disabled = dict(cfg, **{key: value})
                stream.configure(disabled)
                self.assertNotIn("bump_stream", disabled)
        with patch.dict("os.environ", UE5_BUMP_STREAM="0"):
            stream.configure(cfg)
            self.assertNotIn("bump_stream", cfg)

    @patch("perception_pipeline.service_endpoint", return_value="/run/private.sock")
    @patch("perception_pipeline.checked_path")
    @patch("perception_pipeline.manifest",return_value={"specialists":{"router":{"sha256":"digest"}}})
    def test_bind_before_history(self, manifest, checked, endpoint):
        cfg = dict(mode="object",labels=["减速带"],directory="path",expand=True,
                   bump_stream=stream.VERSION,bump_resize=[384,384,3])
        for reuse in (True, False):
            actual = dict(cfg,reuse_tags=reuse)
            stream.bind_router(actual)
            self.assertEqual(actual["router_sha256"], "digest")
            self.assertEqual(actual["bump_router"], "bump-router-1.1-rc3")
        with self.assertRaises(ValueError):
            stream.bind_router(dict(cfg,bump_resize=None))
        checked.side_effect = RuntimeError("missing model")
        with self.assertRaises(RuntimeError):
            stream.bind_router(cfg)
