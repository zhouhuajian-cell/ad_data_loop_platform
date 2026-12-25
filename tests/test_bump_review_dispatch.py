from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"dashboard"))
import bump_review_dispatch as dispatch


class ReviewDispatch(unittest.TestCase):
    def test_road_route_does_not_migrate_existing_tasks(self):
        import tempfile,json
        with tempfile.TemporaryDirectory() as root:
            pin=Path(root)/"road_review_pin.json"
            pin.write_text(json.dumps(dict(build="rc3")))
            pin.with_name("release_versions.json").write_text(json.dumps(dict(road_mining_runtime=dict(build="rc3"))))
            with patch.object(dispatch,"ROAD",pin):
                for labels in [["锥桶"],["路桩"],["减速带"],["锥桶","减速带","路桩"]]:
                    cfg=dict(mode="object",action="search",labels=labels,expand=True)
                    self.assertEqual(dispatch.road_profile(cfg,self.screen)["build"],"rc3")
                    for build in ("old","rc3"):
                        self.screen.load.return_value=dict(cfg,perception_release=dict(build=build))
                        self.assertEqual(bool(dispatch.road_profile(dict(action="resume",id="id"),self.screen)),build=="rc3")
                self.assertIsNone(dispatch.road_profile(dict(cfg,mode="image"),self.screen))
                self.assertIsNone(dispatch.road_profile(dict(cfg,labels=["水马"]),self.screen))
    def setUp(self):
        self.screen = Mock(spec=["job","load","command"])
        self.screen.job.return_value = Path("/review")
        self.body = dict(mode="object", labels=["减速带"],action="search")

    def test_reuse_never_selects_legacy_worker(self):
        for reuse in [True,False]:
            self.assertTrue(dispatch.applies(dict(self.body,reuse_tags=reuse),self.screen))
        self.assertTrue(dispatch.applies(dict(self.body,labels=[],target="减速带"),self.screen))
        self.assertFalse(dispatch.applies(dict(self.body,labels=["水马"]),self.screen))
        self.assertFalse(dispatch.applies(dict(self.body,mode="image"),self.screen))

    def test_saved_config_decides_both_resume_paths(self):
        self.screen.load.return_value=self.body
        for action in ("resume","continue_remaining"):
            self.assertTrue(dispatch.applies(dict(action=action,id="id",labels=[]),self.screen))
        for action in ("stop","pause","export","learn_frame","approve_page"):
            self.assertFalse(dispatch.applies(dict(self.body,action=action),self.screen))

    def test_missing_profile_cannot_launch_old_worker(self):
        handler=Mock(headers={})
        handler._body.return_value=self.body
        with patch.object(dispatch,"PROFILE") as profile:
            profile.is_file.return_value=False
            dispatch.endpoint(handler,self.screen)
        self.screen.command.assert_not_called()
        self.assertEqual(handler._send.call_args.args[0],400)

    def test_unavailable_service_cannot_fall_back(self):
        handler=Mock(headers={})
        handler._body.return_value=self.body
        with patch.object(dispatch,"PROFILE") as profile, patch.object(
                dispatch,"launch",side_effect=RuntimeError("unavailable")):
            profile.read_bytes.return_value=b"{}"
            dispatch.endpoint(handler,self.screen)
        self.screen.command.assert_not_called()
        self.assertEqual(handler._send.call_args.args[0],400)
