from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import frame_screen as fs
from screen_timing import ScanTiming


class Resume(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root/("a"*32)
        self.folder.mkdir()
        self.paths = [str(self.root/f"{i}.png") for i in range(17)]
        for i, path in enumerate(self.paths):
            Image.new("RGB",(64,64),(i,0,0)).save(path)
        self.cfg = dict(group="group", directory="x", mode="object", labels=["路桩"],
                        reuse_tags=False, stride=1, confidence=.35, limit=0, expand=False)
        self.state = dict(id=self.folder.name, created=0, state="running", scanned=0,
                          matched=0, duplicates=0, unreadable=0, config=self.cfg)
        self.engine = Mock()
        self.calls = []
        mining = Mock()
        mining._dhash64.side_effect=lambda im: im.getpixel((0,0))[0]*65537
        for p in (patch.object(fs,"ROOT",self.root),patch.object(fs,"Matcher",return_value=self.engine),
                  patch.object(fs,"inputs",side_effect=lambda cfg:iter(self.paths)),
                  patch.dict(sys.modules, {"mining_bridge":mining,"fcntl":Mock(LOCK_EX=2,LOCK_NB=4)})):
            p.start()
            self.addCleanup(p.stop)

    def scan(self, interrupt=None, empty=False):
        def match(images):
            self.calls.extend(im.getpixel((0,0))[0] for im in images)
            if interrupt:
                (self.folder/"stop").touch()
                if interrupt=="pause":
                    (self.folder/"pause").touch()
            return [[] if empty else [dict(label="路桩",score=.8,box=[1,1,21,21])] for _ in images]
        self.engine.match.side_effect=match
        fs.screen(self.folder,self.cfg,self.state)
        fs.dump(self.folder/"status.json", self.state)

    def resume(self):
        with patch.object(fs,"start") as start:
            self.state=fs.command(dict(action="resume",id=self.folder.name))
            start.assert_called_once()
        self.cfg=fs.load(self.folder/"config.json")
        self.state["state"]="running"

    def test_prefetch_not_consumed_and_decisions_survive(self):
        self.scan("pause")
        self.assertEqual(self.state["state"], "paused")
        self.assertEqual(self.state["scanned"], 6)
        first=fs.load(self.folder/"rows.json")[0]["sha256"]
        self.resume()
        self.scan("stop")
        self.assertEqual(self.state["scanned"],12)
        fs.dump(self.folder/"approved.json",[first])
        self.resume()
        self.scan()
        self.assertEqual(self.calls,list(range(17)))
        self.assertEqual(self.state["scanned"],17)
        self.assertEqual(fs.load(self.folder/"approved.json"),[first])
        self.assertEqual(self.state["candidate_counts"]["路桩"], self.state["matched"])
        self.assertFalse((self.folder/"resume.sqlite3").exists())

    def test_exception_rolls_back_uncommitted_batch(self):
        def fault(images):
            if self.calls:raise RuntimeError("worker failed")
            self.calls.extend(im.getpixel((0,0))[0] for im in images)
            return [[dict(label="路桩",score=.8,box=[1,1,21,21])] for _ in images]
        self.engine.match.side_effect=fault
        with self.assertRaisesRegex(RuntimeError,"worker failed"):
            fs.screen(self.folder,self.cfg,self.state)
        original=fs.load(self.folder/"rows.json")
        self.state.update(state="failed",scanned=10,matched=0)
        fs.dump(self.folder/"status.json",self.state)
        fs.dump(self.folder/"rows.json",[])
        self.assertTrue(fs.status(self.folder)["resumable"])
        self.resume()
        self.assertEqual(self.state["scanned"],6)
        self.assertEqual(fs.load(self.folder/"rows.json"),original)
        self.scan()
        self.assertEqual(self.calls,list(range(17)))
        self.assertEqual(self.state["scanned"],17)

    def test_abrupt_exit_rejects_changed_directories(self):
        self.scan("pause")
        self.state.update(state="running",pid=99999999)
        fs.dump(self.folder/"status.json",self.state)
        cfg=fs.load(self.folder/"config.json")
        fs.dump(self.folder/"config.json",dict(cfg,directories=["other"]))
        with self.assertRaisesRegex(ValueError,"不匹配"):
            self.resume()

    def test_empty_and_changed_input(self):
        self.scan("pause",True)
        Image.new("RGB",(70,70),(25,0,0)).save(self.paths[0])
        self.resume()
        self.scan(empty=True)
        self.assertEqual(self.calls,[*range(6),25,*range(6,17)])
        self.assertEqual(self.state["state"],"empty")

    def test_incremental_limit(self):
        self.cfg.update(incremental=True,limit=9)
        self.scan("stop")
        self.resume()
        self.scan()
        self.assertEqual(self.calls,list(range(9)))
        self.assertEqual(self.state["finish_reason"],"limit")

    def test_mismatched_release(self):
        self.scan("pause")
        self.cfg["perception_release"]["build"]="stale"
        fs.dump(self.folder/"config.json",self.cfg)
        with self.assertRaises(ValueError):
            self.resume()
        self.assertTrue((self.folder/"stop").exists())

    def test_previous_history_only(self):
        self.scan("stop")
        self.state.pop("resumable")
        with patch.object(fs,"start") as start:
            other=fs.continue_remaining(self.folder,self.state)
            start.assert_called_once()
        self.folder=self.root/other["id"]
        self.state=other
        self.cfg=other["config"]
        self.scan(empty=True)
        self.assertEqual(self.calls,list(range(17)))
        self.assertEqual(self.state["scanned"],11)

    def test_legacy_cannot_discard_release(self):
        self.scan("stop")
        self.state.pop("resumable")
        self.cfg["perception_release"]["build"]="stale"
        fs.dump(self.folder/"config.json",self.cfg)
        with self.assertRaises(ValueError), patch.object(fs,"start") as start:
            fs.continue_remaining(self.folder,self.state)
        start.assert_not_called()
        self.assertNotIn("continuation", self.state)

    def test_bump_lock(self):
        cfg = dict(labels=["减速带"], perception_release=fs.core.release_record("frame-clean"),
                   bump_router="rc3", router_sha256="weights", bump_fusion="rc1",
                   bump_stream="stream", bump_resize=[384,384,3], reuse_tags=False)
        state = dict(config=dict(cfg))
        with self.assertRaises(ValueError):
            fs.check_continuation(cfg,state)
        cfg["bump_lock"] = fs.bump_policy(cfg)
        state["config"] = dict(cfg)
        fs.check_continuation(dict(cfg,reuse_tags=True),state)
        for field in ("bump_router","router_sha256","bump_stream","bump_resize","bump_fusion"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                fs.check_continuation(dict(cfg,**{field:None}),state)

    def test_bump_runtime_policy_survives_stop_resume(self):
        self.cfg.update(labels=["减速带"], expand=True, reuse_tags=True)
        self.engine.fusion.stats={}
        def schedule(images, ranked):
            self.calls.extend(im.getpixel((0,0))[0] for im in images)
            if len(self.calls)==6:
                (self.folder/"stop").touch()
            return [[] for _ in images]
        self.engine.fusion.schedule.side_effect=schedule
        with patch("perception_engine.verify_road"), patch("perception_pipeline.service_endpoint",return_value=""):
            fs.screen(self.folder,self.cfg,self.state)
            fs.dump(self.folder/"status.json", self.state)
            lock=self.cfg["bump_lock"]
            self.assertEqual(lock["policy"],fs.ROAD_EVIDENCE_POLICY)
            self.resume()
            fs.screen(self.folder,self.cfg,self.state)
            self.assertEqual(self.cfg["bump_lock"],lock)
            self.assertEqual(self.calls,list(range(17)))

    def test_pause_not_charged_to_fps(self):
        s=dict(scanned=20,elapsed_seconds=6,scan_seconds=4)
        t=ScanTiming(10,s)
        s["scanned"]=30
        t.update(s,12)
        self.assertEqual((s["elapsed_seconds"],s["fps"],s["recent_fps"]),(8,5,5))

    def test_reference_pause_releases_lock(self):
        timer=ScanTiming(100)
        (self.folder/"pause").touch()
        def release(_):
            self.assertEqual(fs.load(self.folder/"status.json")["state"],"paused")
            (self.folder/"pause").unlink()
        with patch("time.sleep",side_effect=release), patch("time.monotonic",side_effect=[110,180]):
            fs.pause_reference(self.folder,self.state,Mock(),timer)
        self.assertEqual(self.state["state"],"running")
        self.assertEqual(timer.start,170)
        self.assertEqual(sys.modules["fcntl"].flock.call_count,2)
