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
