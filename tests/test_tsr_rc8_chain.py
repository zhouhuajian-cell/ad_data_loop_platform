"""Exercise the one-shot transfer on a test child. No production control, model or GPU."""
import json
from pathlib import Path
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))


@unittest.skipUnless(sys.platform.startswith("linux"),"requires the isolated server")
class Transfer(unittest.TestCase):
    def setUp(self):
        import tsr_rc8_handoff as transfer
        from tsr_rc3_local import local_root
        self.t=transfer
        local_root(Path(tempfile.gettempdir()))
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root=Path(work.name).resolve()
        self.q=self.root/"parent"
        self.z=self.root/"successor"
        self.j=self.root/"experiment"
        for d in (self.q,self.z,self.j):
            d.mkdir()

    def test_process_identity(self):
        ref=dict(pid=12,cmd=[sys.executable,"-Bu","tsr_rc67_chain.py","v","w",str(self.q),
                             "--unit",self.t.PARENT],start="123",boot="id",cwd=str(self.z),
                 state="S",children="",threads=1)
        status={"stage":"waiting_rc5","finished":[]}
        self.assertTrue(self.t.idle(ref,self.z,status))
        for m in (dict(threads=2),dict(children="42"),dict(state="T"),dict(cmd=["trainer"])):
            self.assertFalse(self.t.idle(dict(ref,**m),self.z,status))
        for k,v in (("pid",44),("start","124"),("cmd",["different"]),("boot","new"),("cwd","new")):
            self.assertFalse(self.t.matches(ref,dict(ref,**{k:v})))
        self.assertFalse(self.t.idle(ref,self.z,dict(status,stage="training")))
        self.assertFalse(self.t.idle(ref,self.z,dict(status,finished=["rc6"])))

    def test_refuse_active_or_reused_pid(self):
        ident=dict(pid=21,cmd=[sys.executable,"-Bu","tsr_rc67_chain.py","v","w",str(self.q),
                    "--unit",self.t.PARENT],start="1",boot="id",cwd=str(self.z))
        self.t.write(self.j/"held.json",dict(identity=ident,unit=self.t.SUCCESSOR))
        with patch.object(self.t,"process",return_value=dict(ident,start="2",state="T")), \
                patch.object(self.t.os,"kill") as kill:
            with self.assertRaises(RuntimeError):
                self.t.release(self.j)
            kill.assert_not_called()
        with patch.object(self.t,"process",return_value=dict(ident,state="S")), \
                patch.object(self.t.os,"kill") as kill:
            self.t.release(self.j)
            kill.assert_not_called()

    def test_automatic_release_after_worker_failure(self):
        # A private waiter with a simulated unit identity. No call to systemctl here.
        (self.z/"tsr_rc67_chain.py").write_text(
            "from pathlib import Path\nimport time\nPath('ready').touch()\ntime.sleep(60)\n")
        args=[sys.executable,"-Bu","tsr_rc67_chain.py","v","w",str(self.q),"--unit",self.t.PARENT]
        self.t.write(self.z/"status.json",dict(stage="waiting_rc5",finished=[]))
        child=subprocess.Popen(args,cwd=self.z)
        try:
            def unit(name,key):
                return str(child.pid) if key=="MainPID" else "active"
            def pin(path):
                return self.t.RC5_QUEUE if path.parent==self.q else self.t.SUCCESSOR_QUEUE
            for _ in range(200):
                if (self.z/"ready").exists():
                    break
                time.sleep(.01)
            self.assertTrue((self.z/"ready").exists())
            with patch.object(self.t,"unit_value",side_effect=unit),patch.object(self.t,"digest",side_effect=pin):
                orig=self.t.waiter(self.q,self.z)
                self.assertEqual(orig["pid"],child.pid)
                self.t.handoff(self.j,self.q,self.z,orig)
                self.assertTrue(self.t.held(self.j))
                self.assertRaises(ValueError,self.t.handoff,self.j,self.q,self.z,orig)
                # Execute the very same release path used by systemd's ExecStopPost.
                subprocess.run([sys.executable,"-Bu",self.t.__file__,str(self.j)],timeout=60,check=True)
                self.assertFalse(self.t.held(self.j))
                self.assertNotEqual(self.t.process(child.pid)["state"],"T")
                self.assertEqual(json.loads((self.j/"released.json").read_bytes())["pid"],child.pid)
                self.t.release(self.j)
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)

    def test_parent_and_report_binding(self):
        import tsr_rc8_chain as chain
        q=self.q
        (q/"queue.json").write_text("{}")
        (q/"train/fit/weights").mkdir(parents=True)
        (q/"external").mkdir()
        model=q/"train/fit/weights/best.pt"
        model.write_bytes(b"verified")
        (q/"train/pin.json").write_text("{}")
        pin=chain.digest(model)
        report=q/"external/report.json"
        chain.write(report,dict(test=chain.PINS["holdout-all/test.json"],version=chain.PREVIOUS,weight=pin))
        complete=dict(version=chain.PREVIOUS,stage="review_required",approved=[],validation_only=True,
                      size=chain.INPUT,weight=pin,report=chain.digest(report))
        chain.write(q/"train/trained.json",dict(version=chain.PREVIOUS,mode="fit",best=pin,validation_only=True,
                    pin=chain.digest(q/"train/pin.json"),status=dict(oom=False,batches=25,size=chain.INPUT)))
        with patch.object(chain,"RC5_QUEUE",chain.digest(q/"queue.json")):
            for m in (dict(stage="fit"),dict(stage="failed"),dict(weight="other"),dict(size=1152)):
                chain.write(q/"status.json",dict(complete,**m))
                self.assertRaises(ValueError,chain.parent_gate,q)
            chain.write(q/"status.json",complete)
            self.assertEqual(chain.parent_gate(q),pin)
            model.write_bytes(b"other")
            self.assertRaises(ValueError,chain.parent_gate,q)
            model.write_bytes(b"verified")
            report.write_text("{}")
            self.assertRaises(ValueError,chain.parent_gate,q)

    def test_no_cuda_in_cpu_stage(self):
        import tsr_rc8_chain as chain
        self.assertEqual(chain.stage_environment(False)["CUDA_VISIBLE_DEVICES"],"")
        self.assertEqual(chain.stage_environment(True)["CUDA_VISIBLE_DEVICES"],"0")


if __name__=="__main__":
    unittest.main()
