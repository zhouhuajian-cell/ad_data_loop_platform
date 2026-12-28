"""Dry handoff contracts, no process signals or live state changes."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_rc9_priority as job
import tsr_rc9_chain as rc


class Priority(unittest.TestCase):
    def exercise(self,fail=False,changed=False):
        done=[]
        with tempfile.TemporaryDirectory() as path:
            root=Path(path)
            seven,eight,nine=[root/k for k in ("seven","eight","nine")]
            for d in (seven,eight,nine):
                d.mkdir()
            job.write(seven/"status.json",dict(stage="distill"))
            job.write(eight/"status.json",dict(stage="waiting_gpu"))
            job.write(nine/"status.json",dict(stage="waiting_predecessors",finished=[]))
            job.write(nine/"queue.json",dict(scripts={}))
            (root/"epoch0.pt").touch()
            (seven/"student").mkdir()
            job.write(seven/"student/progress.json",dict(epoch=2))
            (nine/"comparison").mkdir()
            job.write(nine/"comparison/report.json",dict(version=rc.VERSION,validation_only=True,
                      approved=[],registry={"rc9":{"weight":"best"}},blockers={"RO":["weak"]}))
            def execute(name,cuda):
                done.append(name)
                if fail and name=="fit":
                    raise RuntimeError("test failure")
            def release():
                done.append("release")
            def run(args,**kw):
                done.append(args[-1])
            def digest(f):
                return "changed" if changed and f.name=="last.pt" else job.Q9
            with patch.multiple(job,Z=seven,X=eight,Y=nine,W=root,OUT=root,
                    checkpoint=lambda:dict(last=job.Q9),launch7=Mock(),identity=Mock(return_value=45),
                    release=release,execute=execute,digest=digest,active=lambda _:False), \
                    patch.multiple(rc,pins=lambda:{},prepare=Mock(),verify=Mock(),
                                   parent_gate=lambda _:"parent",completed=lambda *_:"best"), \
                    patch.object(job.os,"kill"),patch.object(job.subprocess,"run",run), \
                    patch.object(job.time,"sleep"):
                if fail or changed:
                    with self.assertRaisesRegex(RuntimeError,"test failure" if fail else "checkpoint advanced"):
                        job.main(False)
                else:
                    job.main(False)
                    self.assertEqual(job.read(nine/"status.json")["stage"],"review_required")
        return done

    def test_order(self):
        self.assertEqual(self.exercise(),[job.C,job.A,"probe","fit","raw","features",
                                          "calibrate","release","compare"])

    def test_failed_fit_releases_waiter(self):
        self.assertEqual(self.exercise(fail=True)[-2:],["fit","release"])

    def test_changed_checkpoint_preserves_trainer(self):
        self.assertNotIn(job.A,self.exercise(changed=True))
