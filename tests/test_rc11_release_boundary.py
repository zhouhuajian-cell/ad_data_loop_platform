"""Offline candidate-control tests with fabricated outcomes; never write live paths."""
import copy
import json
from pathlib import Path
import sys
import tempfile
from unittest import TestCase,main
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc11_priority import RULES
from rc11_common import key, digest, WEIGHTS_SHA, PANEL_SHA
from rc11_metrics import COUNTRY_SHA
from rc11_lock_candidate import rank
from rc11_challenge_score import verdict, rating, counts
from rc11_challenge_copy import check_samples, EXPECTED
from rc11_delivery import approve, PINS
import rc11_publish as release


class FreshReference(TestCase):
    def test_blind_votes(self):
        yes=rating(dict(verdict='yes',boxes=[[10,10,40,40]]))
        no=rating(dict(verdict='no',boxes=[]))
        defer=rating(dict(verdict='uncertain',boxes=[]))
        self.assertEqual(verdict([yes,no,defer]),'uncertain')
        self.assertEqual(verdict([yes,yes,no]),'yes')
        self.assertEqual(verdict([yes,yes,defer],3),'uncertain')
        z=counts([yes,yes,no],[[10,10,40,40]],2)
        self.assertEqual(z['located'],1)
        self.assertEqual(counts([yes,yes,no],[[160,160,180,180]],2)['located'],0)
        self.assertEqual(counts([yes,no,defer],[[10,10,40,40]],2),{'unsure':1})
        for box in [[0,0,0,5],[True,0,5,7],[1,1,1950,960],[0,5,18,1101]]:
            with self.assertRaises(ValueError):
                rating(dict(verdict='yes',boxes=[box]))
        with self.assertRaises(ValueError):
            rating(dict(verdict='no',boxes=[[10,20,100,200]]))

    def test_challenge_sampling(self):
        data=[dict(country=cc,time=1,index=i,margin=122.,sha=key(i),pixel=key([i])) for i,cc in enumerate(sorted(EXPECTED))]
        check_samples(data)
        for record in [dict(data[0],sha=data[-1]['sha']),dict(data[0],margin=121.),
                       dict(data[0],pixel=data[-1]['pixel'])]:
            with self.assertRaises(ValueError):
                check_samples([record]+data[1:])
        with self.assertRaises(ValueError):
            check_samples(data+[dict(data[0],sha=key(301),pixel=key([301]),time=121)])


def fake_trial(seed):
    scores={}
    for arm in 'MABCD':
        for name in RULES:
            val=.96 if name in ('large16','tiny995') else .90
            metrics=dict(p=val,r=.75)
            data=dict(image=metrics,box=metrics,n=572)
            scores[arm+'-'+name]=dict(micro=data,countries={'RO':data})
    return dict(seed=seed,source=digest(Path(__file__).resolve().parents[1]/'tools/rc11_priority.py'),
                rules={k:list(v)for k,v in RULES.items()},labels=PANEL_SHA,operating=COUNTRY_SHA,
                models={'M':WEIGHTS_SHA},panels={'native':scores,'external':copy.deepcopy(scores)})


class Selection(TestCase):
    def test_stability_and_unsupported_inputs(self):
        series=[fake_trial(s) for s in (20261229,20261230)]
        effect={a+'-M':{k:dict(pp=.2,lo=-.1) for k in ('image_p','image_r')} for a in 'ABCD'}
        meta=dict(seeds=[s['seed'] for s in series],models=[s['models'] for s in series],
                  panels={'native':{'micro':{'effects':effect}}})
        chosen=rank(series,meta)
        self.assertEqual(chosen['raw_eligible'],['M'])
        self.assertEqual((chosen['arm'],chosen['rule']),('M','large16'))
        self.assertFalse(chosen['challenge_used'])
        with self.assertRaises(ValueError):
            rank(series[::-1],dict(meta,seeds=meta['seeds'][::-1]))
        effect['A-M']['image_p']['lo']=.05
        self.assertIn('A',rank(series,meta)['raw_eligible'])
        series[0]['panels']['native']['M-large16']['micro']['image']['p']=float('nan')
        with self.assertRaises(ValueError):
            rank(series,meta)

    def test_no_implicit_promotion(self):
        proposal=dict(arm='M',seed=20261229,rule='large16',challenge_used=False,gate_sha='g',
                      weights={'M':WEIGHTS_SHA},eligible_ranking=[dict(rule='large16',arm='M')])
        raw={'n':163,'empty':100,'positive':63,'unsure':29,'hit':dict(p=.87,r=.79)}
        trial=copy.deepcopy(raw)
        trial['hit']['p']=.91
        results=dict(rule='large16',arm='M',approved_truth=False,ratings=PINS['ratings'],
                 assessments={'2':{'RC10M':{'all':raw},'raw':{'all':raw},'priority':{'all':trial}}})
        replay=dict(scope='isolated-cache-only',basis=release.inventory.VERSION,provisional='large16',
                    totals=dict(n=572,hits=241,priority=200,reserve=41,eligible=1))
        scores=fake_trial(20261229)
        scores['source']='g'
        for name,fp in [('M-preserve',21),('M-large16',8)]:
            scores['panels']['native'][name]['micro']['image']['fp']=fp
        proof=approve(proposal,results,scores,replay)
        self.assertTrue(proof['full_preserved'])
        self.assertFalse(proof['training_approval'])
        trial['hit']['p']=.86
        with self.assertRaises(ValueError):
            approve(proposal,results,scores,replay)


class PublishBoundary(TestCase):
    def test_concurrent_edit_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            new=root/'stage'
            new.write_bytes(b'candidate')
            old=root/'active'
            old.write_bytes(b'unexpected')
            with self.assertRaises(ValueError):
                release.atomic_copy(new,old,digest(new),'0'*64)
            with self.assertRaises(ValueError):
                release.atomic_copy(new,old,digest(new),None)
            self.assertEqual(old.read_bytes(),b'unexpected')

    def test_linux_atomic_rollback(self):
        for extra in (False,True):
            with self.subTest(ro_warning=extra):
                release.select_paths(extra)
                try:
                    self.exercise_linux_rollback()
                finally:
                    release.select_paths(False)

    def exercise_linux_rollback(self):
        if sys.platform!='linux':
            self.skipTest('atomic file publication uses Linux primitives')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            live=root/'live'
            for name in release.ORDER:
                (live/name).parent.mkdir(exist_ok=True,parents=True)
                if name in release.REPLACE:
                    (live/name).write_text('previous')
                staged=root/'stage'/name
                staged.parent.mkdir(exist_ok=True,parents=True)
                staged.write_text('candidate')
            (root/'stage'/release.PROFILE).write_text(json.dumps({'rule':'fixture'}))
            spec=dict(before={name:digest(live/name) for name in release.REPLACE},
                      after={name:digest(root/'stage'/name) for name in release.ORDER})
            unchanged=dict(valid_jobs=2093,cache_files=24836)
            with patch.object(release,'APP',live),patch.object(release,'verify_manifest',return_value=spec), \
                 patch.object(release,'idle'),patch.object(release,'http'),patch.object(release,'check_inventory',return_value=unchanged):
                with patch.object(release,'inspect_gate',side_effect=RuntimeError('simulated HTTP failure')):
                    with self.assertRaises(RuntimeError):
                        release.publish(root,'draft')
                self.assertFalse((live/release.PROFILE).exists())
                for name in release.REPLACE:
                    self.assertEqual((live/name).read_text(),'previous')
                self.assertEqual(release.publish(root,'draft')['action'],'applied')
                for name in release.REPLACE:
                    self.assertEqual((live/name).read_text(),'candidate')
                self.assertEqual(release.rollback(root,'draft')['action'],'rollback')
                self.assertFalse((live/release.PROFILE).exists())
                self.assertEqual((live/release.ENTRY).read_text(),'previous')


if __name__=='__main__':
    main()
