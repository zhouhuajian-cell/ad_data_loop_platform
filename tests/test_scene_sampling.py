"""Sample the original timeline, preserving indices and immutable old plans."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from scene_assets import sampling_spec, selected_frames
from scene_source import sample_images
import scene_jobs


class Sampling(unittest.TestCase):
    def test_fractional_fps_no_accumulated_drift(self):
        fps=30000/1001
        times=[i/fps for i in range(9001)]
        ids=selected_frames(times,None)
        self.assertEqual(len(ids),301)
        for t,i in enumerate(ids):
            self.assertLessEqual(abs(times[i]-t),1/fps)
            self.assertGreaterEqual(times[i]+1e-6,t)

    def test_irregular_timestamps_and_custom_steps(self):
        times=[700.,700.09,700.25,700.60,701.20,705.]
        self.assertEqual(selected_frames(times,dict(unit="seconds",value=.5)),[0,3,4,5])
        self.assertEqual(selected_frames(times,dict(unit="frames",value=2)),[0,2,4])
        self.assertEqual(selected_frames(times,dict(unit="seconds",value=.01)),list(range(6)))
        with self.assertRaises(ValueError):
            selected_frames([1,1],None)

    def test_invalid_settings(self):
        for unit,value in (("frames",True),("frames",0),("frames",1.5),("frames",1001),
                           ("seconds",0),("seconds",float("nan")),("seconds",61),("unknown",1)):
            with self.assertRaises(ValueError):
                sampling_spec(dict(unit=unit,value=value))

    def test_chunk_edges_do_not_restart_sampling(self):
        def item(a,b):
            return dict(clip_id="x",start_timestamp=a/10,end_timestamp=(b-1)/10,
                        source_frame_indices=list(range(a,b)),frame_paths=list(map(str,range(a,b))),
                        frame_timestamps=[i/10 for i in range(a,b)])
        result=list(sample_images([item(0,35),item(35,70)],sampling_spec(None),selected_frames))
        self.assertEqual(result[0]["source_frame_indices"],list(range(0,70,10)))

    def test_goal_never_overrides_sampling(self):
        with TemporaryDirectory() as tmp,patch("scene_source.normalize",return_value=Path(tmp)):
            with scene_jobs.transaction(tmp) as db:
                for spec in (None,dict(unit="seconds",value=.25),dict(unit="frames",value=1)):
                    key=scene_jobs.create(db,tmp,dict(query="给我找500个减速带场景",path="test",sampling=spec))
                    job=scene_jobs.summary(scene_jobs.lookup(db,key))
                    self.assertEqual(job["goal"],500)
                    self.assertEqual(job["sampling"],sampling_spec(spec))
                    self.assertEqual(job["dense"],spec==dict(unit="frames",value=1))
