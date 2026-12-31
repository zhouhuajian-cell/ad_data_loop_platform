import sys,os,importlib.util,tempfile,shutil,json,contextlib,subprocess
from unittest.mock import patch
from pathlib import Path
from PIL import Image
sys.path.append('/opt/ue5_synth/tools')
import frame_time as timer
timer.bind_engine("/opt/ue5_synth/tools/frame_screen.py")
import frame_screen as screen
import mining_queue as mq
from contextlib import contextmanager

@contextmanager
def pretend_slot(*args):
    with tempfile.TemporaryFile() as a,tempfile.TemporaryFile() as b:
        a.fence=b
        yield a
class Exec(Exception):pass

with tempfile.TemporaryDirectory(dir='/opt/ad_mining/workspace') as d:
    root=Path(d)
    source=root/'sample'
    source.mkdir()
    for t in (0,15,1799,1800,1801,3599,3600,5400,7199,7200):
        Image.new("RGB",(48,32)).save(source/f"{1780000000+t}.000.jpg")
    screen.ROOT=root/'frame_screen'
    screen.ROOT.mkdir()
    timer_path=Path(timer.__file__).resolve()
    screen.PYTHON=str(timer_path.with_name("mining_queue.py"))
    for unit,n,expect in (('min',30,5),('h',1,3),('s',3600,3),('frame',3600,1)):
        body=dict(action='search',mode='object',directory=str(source),target='路面反光',interval=dict(unit=unit,value=n),per_second=False,stride=1)
        with patch.object(subprocess,'Popen') as launcher:
            launcher.return_value.pid=111
            state=timer.submit(screen,body)
            args=launcher.call_args.args[0]
        folder=screen.job(state["id"])
        assert args[0]==screen.PYTHON
        os.chdir(folder)
        try:
            with patch.object(mq,'permit',pretend_slot),patch.object(sys,'argv',args),patch.object(os,'execv',side_effect=Exec) as execute:
                try:mq.launch()
                except Exec:pass
                output=execute.call_args.args[1]
                assert Path(output[1])==timer_path,output
            def consume(*args):
                cfg=screen.load(folder/'config.json')
                result=list(screen.inputs(cfg))[::cfg["stride"]]
                print(n,unit,[Path(p).name for p in result])
                assert len(result)==expect
            with patch.object(screen,'inputs',screen.inputs),patch.object(screen,'ScanHistory',screen.ScanHistory),patch.object(screen,'worker',side_effect=consume):
                timer.run(*output[2:])
        finally:
            os.chdir(timer_path.parent)
print("submit -> launcher -> worker inputs OK")
