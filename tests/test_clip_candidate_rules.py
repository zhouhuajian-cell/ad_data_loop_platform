import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from clip_candidate_rules import candidates, static_candidates


def make_context(n=5, weather=None):
    return {'geometry': {'observations': [dict(frame=i, sky=.2, sky_blue=.2, gray_sky=.4)
                                           for i in range(n)]},
            'candidate': {'weather': weather or []}}


def test_candidate_has_frame_evidence_and_requires_daylight():
    output=candidates({'time':['白天']}, make_context())
    assert output['weather'][0]['frames']==[0,1,2,3,4]
    assert not candidates({'time':['夜晚']},make_context())
    assert not candidates({'time':['白天']},make_context(3))
    assert not candidates({'time':['白天']},make_context(weather=['雨天']))


def test_repeated_frame_is_not_independent_evidence():
    ctx=make_context()
    for obs in ctx['geometry']['observations']:obs['frame']=0
    assert not candidates({'time':['白天']},ctx)


def test_static_requires_distinct_spatially_consistent_frames():
    def box(frame,coords): return {'frame_index':frame,'box_norm':coords}
    marker={'observations':[{'label':'锥桶','boxes':[box(1,[.1,.1,.2,.2]),box(4,[.11,.1,.21,.2])]},
                            {'label':'路桩','boxes':[box(1,[.1,.1,.2,.2]),box(4,[.7,.7,.8,.8])]},
                            {'label':'施工机械','boxes':[box(1,[.1,.1,.2,.2]),box(1,[.1,.1,.2,.2])]}]}
    items=static_candidates(marker)
    assert [x['state'] for x in items]==['candidate','single_frame','single_frame']
    assert items[0]['frames']==[1,4]
