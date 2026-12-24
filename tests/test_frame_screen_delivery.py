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
    def test_presampled_video_keeps_intermediate_frames(self):
        from unittest.mock import patch
        import cv2
        self.add("front.MP4")
        with patch("source_frames.reader") as reader:
            ref = reader.return_value
            ref.capture.return_value.get.side_effect = lambda k: 24 if k == cv2.CAP_PROP_FRAME_COUNT else 10
            ref.video_ref.side_effect = lambda path, stamp, i, name: i
            self.assertEqual(list(screen.directory_frames(self.root, {"per_second": False, "stride": 1})), list(range(24)))
            self.assertEqual(list(screen.directory_frames(self.root, {"per_second": True})), [0,10,20])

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

    def test_mixed_video_containers(self):
        self.add("raw/other.mp4")
        self.add("2M/front.mp4")
        avi = self.add("2M/front.AVI")
        mov = self.add("2M/side.MOV")
        mkv = self.add("2M/back.mkv")
        self.assertEqual(screen.scene_files(self.root), ((2,False), [mkv,avi,mov]))

    def test_fractional_fps_and_bad_file(self):
        from unittest.mock import patch, Mock
        import cv2
        bad=self.add("bad.mp4")
        good=self.add("good.MP4")
        broken,video=Mock(),Mock()
        broken.isOpened.return_value=False
        video.get.side_effect=lambda prop: 92 if prop==cv2.CAP_PROP_FRAME_COUNT else 30000/1001
        with patch("source_frames.reader") as reader:
            ref=reader.return_value
            ref.capture.side_effect=[broken,video]
            ref.video_ref.side_effect=lambda path,stamp,i,name: (path,i)
            cfg={"per_second":True}
            self.assertEqual(list(screen.directory_frames(self.root,cfg)),[(good,i) for i in (0,30,60,90)])
            self.assertEqual(cfg["source_format"],"MP4")
            self.assertEqual(cfg["first_unreadable_video"],bad)
            self.assertEqual(cfg["unreadable_videos"],1)
            for cap in (broken,video):
                cap.release.assert_called_once()

    def test_unindexed_stream(self):
        from unittest.mock import patch
        import cv2
        self.add("front.ts")
        with patch("source_frames.reader") as reader:
            ref=reader.return_value
            cap=ref.capture.return_value
            cap.get.side_effect=lambda prop: float("nan") if prop==cv2.CAP_PROP_FRAME_COUNT else 3
            cap.grab.side_effect=[True]*7+[False]
            ref.video_ref.side_effect=lambda path,stamp,i,name: i
            self.assertEqual(list(screen.directory_frames(self.root,{"per_second":True})),[0,3,6])
            cap.release.assert_called_once()

    def test_no_decodable_video(self):
        from unittest.mock import patch
        self.add("broken.webm")
        with patch("source_frames.reader") as reader:
            reader.return_value.capture.return_value.isOpened.return_value=False
            with self.assertRaisesRegex(ValueError,"broken.webm"):
                list(screen.directory_frames(self.root,{}))

    def test_damaged_vin_does_not_hide_later_sources(self):
        from unittest.mock import patch,Mock
        import cv2
        self.add("a/001.vin")
        self.add("b/002.vin")
        good=self.add("b/003.vin")
        cap=Mock()
        cap.get.side_effect=lambda prop:20 if prop==cv2.CAP_PROP_FRAME_COUNT else 10
        with patch("frame_screen.directory_roots",return_value=[self.root/"a",self.root/"b"]),patch("source_frames.reader") as reader:
            ref=reader.return_value
            ref.capture.side_effect=[OSError("VIN 记录长度异常 @756300"),OSError("VIN 帧尾、时间戳或通道异常 @336162611"),cap]
            ref.video_ref.side_effect=lambda path,stamp,i,name:(path,i)
            cfg={"per_second":True}
            self.assertEqual(list(screen.inputs(cfg)),[(good,0),(good,10)])
            self.assertEqual(cfg["unreadable_videos"],2)
            self.assertEqual([s["unreadable_videos"] for s in cfg["sources"]],[1,1])
            self.assertEqual(cfg["source_files"],3)
            cap.release.assert_called_once()

    def test_vin_system_failure_or_mutation_cannot_be_skipped(self):
        from unittest.mock import patch
        self.add("001.vin")
        for msg in ("VIN 解码需要安装 FFmpeg","VIN 记录长度异常 @756300","网络故障"):
            with patch("source_frames.reader") as reader:
                reader.return_value.version.side_effect=["v1","v2"]
                reader.return_value.capture.side_effect=OSError(msg)
                with self.assertRaisesRegex(OSError,msg):
                    list(screen.directory_frames(self.root,{}))

    def test_only_broken_vins_fail_explicitly(self):
        from unittest.mock import patch
        self.add("001.vin")
        with patch("source_frames.reader") as reader:
            reader.return_value.capture.side_effect=OSError("VIN 记录截断")
            with self.assertRaisesRegex(screen.UnreadableSource,"001.vin"):
                list(screen.directory_frames(self.root,{}))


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
