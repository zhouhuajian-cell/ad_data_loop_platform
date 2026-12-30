import fcntl, os, sys, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import mining_queue as mq
import scene_jobs as sj

class TwoSlots(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.rows=[dict(job=k,state='queued') for k in ('A','scene:B','C')]
        for name,value in [('snapshot',self.rows),('memory_wait','')]:
            p=patch.object(mq,name,return_value=value)
            setattr(self,name,p.start())
            self.addCleanup(p.stop)
    def test_slots(self):
        with mq.permit(self.root,'A') as a:
            self.assertIsNotNone(a)
            self.rows[0]['state']='running'
            with mq.permit(self.root,'C') as c:self.assertIsNone(c)
            self.memory_wait.return_value='等待显存'
            with mq.permit(self.root,'scene:B') as b:self.assertIsNone(b)
            self.memory_wait.return_value=''
            with mq.permit(self.root,'scene:B') as b:
                self.assertIsNotNone(b)
                self.assertEqual(mq.active_keys(self.root),{'A','scene:B'})
                with mq.permit(self.root,'C') as c:self.assertIsNone(c)
            self.rows.pop(1)
            with mq.permit(self.root,'C') as c:self.assertIsNotNone(c)
    def test_old_exclusive(self):
        with (self.root/'.mining.lock').open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            with mq.permit(self.root,'A') as a:self.assertIsNone(a)
    def test_exec_lease(self):
        with mq.permit(self.root,'A') as a:
            fds=(a.fileno(),a.fence.fileno())
            proc=subprocess.Popen([sys.executable,'-c','import sys;sys.stdin.read()'],stdin=subprocess.PIPE,pass_fds=fds)
        try:
            self.assertEqual(mq.active_keys(self.root),{'A'})
            with mq.permit(self.root,'A') as again:self.assertIsNone(again)
        finally:
            proc.communicate(timeout=5)
        self.assertFalse(mq.active_keys(self.root))
    def test_preserve_running_scene(self):
        self.rows=self.rows[1:]
        self.snapshot.return_value=self.rows
        with mq.permit(self.root,'scene:B') as slot, sj.transaction(self.root) as db:
            self.assertIsNotNone(slot)
            for job in 'BX':
                db.execute("INSERT INTO jobs(id,spec,state,created,updated,total) VALUES(?,'{}','running',0,0,0)",(job,))
            with patch.object(sj.subprocess,'Popen'):
                sj.wake(self.root,db)
            self.assertEqual(sj.lookup(db,'B')['state'],'running')
            self.assertEqual(sj.lookup(db,'X')['state'],'queued')

if __name__=='__main__':unittest.main()

