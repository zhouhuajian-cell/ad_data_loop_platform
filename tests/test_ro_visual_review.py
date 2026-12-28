import hashlib
import io
import tempfile
import unittest
from pathlib import Path

from tools.ro_visual_review import classify, primary, render


class VisualReviewTest(unittest.TestCase):
    def test_selection_and_independence(self):
        row = dict(index=3, sha="abc", primary=True, box=[1, 2, 3, 4], shape="square")
        selected = primary([dict(primary=False), row])
        result, = classify(selected, "c?y")
        self.assertEqual(result["shape"], "circle")
        self.assertIsNone(result["frontal"])
        self.assertTrue(result["occlusion_suspected"])
        with self.assertRaises(ValueError):
            primary([row, row])
        with self.assertRaises(ValueError):
            classify(selected, "")

    def test_hash_and_pagination(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "image.png"
            Image.new("RGB", (12, 12), "red").save(path)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            stream = io.BytesIO()
            with self.assertRaises(ValueError):
                render([(path, "bad", [2, 2, 9, 9])], stream)
            render([(path, digest, [2, 2, 9, 9])] * 31, stream)
            stream.seek(0)
            for _ in range(2):
                length = int.from_bytes(stream.read(4), "big")
                with Image.open(io.BytesIO(stream.read(length))) as sheet:
                    self.assertEqual(sheet.getpixel((60, 60)), (255, 0, 0))
            self.assertFalse(stream.read())
