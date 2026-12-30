import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from tsr_track_rank import rank_tracks


def box(x, y, size=30, score=.9, **kw):
    return dict(box=[x, y, x+size, y+size], score=score, **kw)


def frame(i, *hits, path=None):
    return dict(path=path or f"/road/seq/{i:04}.jpg", sha256=str(i),
                width=1920, height=1080, hits=list(hits))


def positions(track):
    return [(m["row_index"], m["hit_index"]) for m in track["members"]]


class TrackRankTest(unittest.TestCase):
    def test_best_and_preserve(self):
        rows = [frame(1, box(20, 90, fine_code="Other")),
                frame(2, box(24, 88, 37, fine_code="Warning_Child")),
                frame(3, box(27, 86, 39, score=.5))]
        before = copy.deepcopy(rows)
        result = rank_tracks(rows)
        self.assertEqual(result["box_count"], 3)
        self.assertEqual(result["tracks"][0]["best"], dict(row_index=1, hit_index=0))
        self.assertEqual(rows, before)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(rank_tracks(rows), result)

    def test_fast_paired_motion_and_changing_hit_order(self):
        rows = []
        for i, (x, y, size) in enumerate([(1100,450,31), (1141,440,37), (1195,428,44)]):
            hits = [box(x,y,size), box(x,y+size,size)]
            if i==1:
                hits.reverse()
            rows.append(frame(i, *hits, path=f"/r/{90+i*9}_{1700000000000+i*300}_13_0.jpg"))
        for order in (rows, rows[::-1]):
            tracks = rank_tracks(order)["tracks"]
            self.assertEqual([positions(t) for t in tracks],
                             [[(0,0),(1,1),(2,0)],[(0,1),(1,0),(2,1)]])

    def test_splits_on_ambiguity_gaps_or_conflicting_labels(self):
        for pair in [
            [frame(1, box(50,50)), frame(2, box(49,50),box(51,50))],
            [frame(1, box(50,50,fine_code="Ban_Turn")), frame(2, box(50,50,fine_code="Ban_Stop"))],
            [frame(1, box(50,50)), frame(2, box(96,50))],
            [frame(1, box(50,50)), frame(2), frame(3, box(50,50))],
            [frame(1, box(50,50)), frame(50, box(50,50))],
            [frame(1, box(50,50)), frame(2, box(50,50),path="/road/other/2.jpg")],
            [frame(1, box(50,50)), frame(1, box(50,50))],
        ]:
            with self.subTest(pair=pair):
                self.assertEqual(len(rank_tracks(pair)["tracks"]),sum(len(r["hits"]) for r in pair))

    def test_video_boundary_cropping_and_blur(self):
        rows = [frame(i, box(x,100,30,sharpness=s),path=f"/cam.mp4/.ad-ref-v1/{v}/{i}/x.jpg")
                for i,(x,s,v) in enumerate([(0,200,"a"),(3,120,"a"),(6,2,"a"),(9,150,"b")])]
        tracks = rank_tracks(rows)["tracks"]
        self.assertEqual([positions(t) for t in tracks], [[(0,0),(1,0),(2,0)],[(3,0)]])
        self.assertEqual(tracks[0]["best"]["row_index"],1)

    def test_unknown_does_not_bridge_conflicting_classes(self):
        rows = [frame(i, box(50,50,fine_code=code))
                for i,code in enumerate(("Ban_Stop","Other","Ban_Turn"))]
        self.assertEqual([positions(t) for t in rank_tracks(rows)["tracks"]],
                         [[(0,0),(1,0)],[(2,0)]])

    def test_time_and_resolution_boundaries(self):
        rows = [dict(frame(i,box(10,10)),timestamp_ns=ns)
                for i,ns in enumerate((0,100000000,900000000,1000000000))]
        rows[-1]["width"]=1280
        self.assertEqual([positions(t) for t in rank_tracks(rows)["tracks"]],
                         [[(0,0),(1,0)],[(2,0)],[(3,0)]])

    def test_empty_and_invalid(self):
        self.assertEqual(rank_tracks([])["tracks"],[])
        with self.assertRaises(ValueError):
            rank_tracks([frame(0, box(10,10,-3))])


if __name__=="__main__":
    unittest.main()
