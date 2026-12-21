"""CPU-only regression checks for review and no-copy delivery."""
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import frame_screen as screen


class SceneSourceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def add(self, name):
        p = self.root / name
        p.parent.mkdir(exist_ok=True)
        p.touch()
        return str(p)

    def test_whole_scene(self):
        self.add("a/2M.avi")
        self.add("b/2M.vin")
        other = self.add("c/12M.jpg")
        self.assertEqual(list(screen.directory_frames(self.root, {})), [other])
        two = [self.add("z/M57-2M_1.JPG"), self.add("z/M57-2M_2.png")]
        self.assertEqual(list(screen.directory_frames(self.root, {})), two)

    def test_video_order_and_frame_numbers(self):
        from unittest.mock import patch
        import itertools
        self.add("a/front.avi")
        self.assertEqual(screen.scene_files(self.root)[0][0], 2)
        self.add("b/8M.vin")
        path = self.add("2M/front.VIN")
        cfg = {}
        with patch("source_frames.reader") as reader:
            ref = reader.return_value
            ref.capture.return_value.get.return_value = 5
            ref.video_ref.side_effect = lambda p, stamp, i, name: (p, i)
            sampled = list(itertools.islice(screen.directory_frames(self.root, cfg), 0, None, 2))
            self.assertEqual(sampled, [(path, 0), (path, 2), (path, 4)])
            ref.capture.assert_called_once_with(path)
            ref.capture.return_value.release.assert_called_once()
            self.assertEqual(cfg["source_format"], "VIN")

    def test_empty(self):
        with self.assertRaises(ValueError):
            screen.scene_files(self.root)


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.rows=[]
        for i in range(2):
            path=self.folder/("source%d.jpg"%i)
            data=bytes([i,2,3])
            path.write_bytes(data)
            self.rows.append(dict(path=str(path),sha256=screen.sha(data),ext="jpg"))
        screen.dump(self.folder/"config.json",dict(policy="test"))
        screen.dump(self.folder/"rows.json",self.rows)
        screen.dump(self.folder/"approved.json",[self.rows[0]["sha256"]])

    def test_only_reviewed_sources_are_streamed(self):
        before=set(self.folder.iterdir())
        output=io.BytesIO()
        screen.stream_package(self.folder,output)
        with zipfile.ZipFile(output) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(len(archive.namelist()),2)
            rows=json.loads(archive.read("manifest.json"))["frames"]
            self.assertEqual([r["path"] for r in rows],[self.rows[0]["path"]])
            self.assertEqual(screen.sha(archive.read(rows[0]["file"])),self.rows[0]["sha256"])
        self.assertEqual(before,set(self.folder.iterdir()))

    def test_no_approval(self):
        screen.dump(self.folder/"approved.json",[])
        with self.assertRaises(ValueError):screen.stream_package(self.folder,io.BytesIO())

    def test_modified_source_invalidates_download(self):
        screen.dump(self.folder/"approved.json",[r["sha256"] for r in self.rows])
        status={}
        screen.package(self.folder,{},status)
        self.assertEqual(status["state"],"ready")
        Path(self.rows[1]["path"]).write_bytes(b"changed")
        output=io.BytesIO()
        with self.assertRaises(ValueError):screen.stream_package(self.folder,output)
        self.assertFalse(zipfile.is_zipfile(output))


if __name__=="__main__":
    unittest.main()
